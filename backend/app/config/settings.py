"""
Application configuration.

All secrets and environment-specific values are read from environment
variables (populated by python-dotenv from .env).  Nothing is hardcoded.
"""
import os
from datetime import timedelta
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Load .env from the backend directory
_basedir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
load_dotenv(os.path.join(_basedir, '.env'))


def _require(key: str) -> str:
    """Return env var or raise at startup — fail fast on missing config."""
    value = os.environ.get(key)
    if not value:
        raise RuntimeError(
            f"Required environment variable '{key}' is not set. "
            f"Check your .env file."
        )
    return value


class BaseConfig:
    """Shared configuration for all environments."""

    # ── Flask ─────────────────────────────────────────────────
    SECRET_KEY: str = _require('SECRET_KEY')
    TESTING: bool = False

    # ── SQLAlchemy ────────────────────────────────────────────
    _host = os.environ.get('DB_HOST', 'localhost')
    _port = os.environ.get('DB_PORT', '3306')
    _name = os.environ.get('DB_NAME', 'library_analytics_db')
    _user = os.environ.get('DB_USER', 'root')
    _pass = _require('DB_PASSWORD')

    # URL-encode the password so special chars like '@' don't break the URI
    SQLALCHEMY_DATABASE_URI: str = (
        f"mysql+pymysql://{_user}:{quote_plus(_pass)}@{_host}:{_port}/{_name}"
        "?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: dict = {
        "pool_pre_ping": True,
        "pool_recycle": 3600,
    }

    # ── JWT ───────────────────────────────────────────────────
    JWT_SECRET_KEY: str = _require('JWT_SECRET_KEY')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.environ.get('JWT_ACCESS_TOKEN_EXPIRES_MINUTES', '60'))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.environ.get('JWT_REFRESH_TOKEN_EXPIRES_DAYS', '30'))
    )
    JWT_TOKEN_LOCATION: list = ['headers']
    JWT_HEADER_NAME: str = 'Authorization'
    JWT_HEADER_TYPE: str = 'Bearer'

    # ── Library business rules ────────────────────────────────
    DEFAULT_LOAN_DAYS: int = int(os.environ.get('DEFAULT_LOAN_DAYS', '14'))

    # Fine rate — deliberately NOT defaulted.
    # An empty or missing FINE_PER_DAY means fines cannot be assessed until
    # an Administrator configures the rate via the admin API.
    FINE_PER_DAY: float | None = (
        float(os.environ.get('FINE_PER_DAY'))
        if os.environ.get('FINE_PER_DAY', '').strip()
        else None
    )

    # ── Pagination ────────────────────────────────────────────
    DEFAULT_PAGE_SIZE: int = int(os.environ.get('DEFAULT_PAGE_SIZE', '20'))
    MAX_PAGE_SIZE: int = int(os.environ.get('MAX_PAGE_SIZE', '100'))


class DevelopmentConfig(BaseConfig):
    """Development environment — verbose SQL logging."""
    DEBUG: bool = True
    SQLALCHEMY_ECHO: bool = False   # set True to debug SQL


class TestingConfig(BaseConfig):
    """Testing environment — uses a separate test database, no connection pooling."""
    TESTING: bool = True
    DEBUG: bool = True
    _test_name = os.environ.get('TEST_DB_NAME', 'library_analytics_test')
    _host = os.environ.get('DB_HOST', 'localhost')
    _port = os.environ.get('DB_PORT', '3306')
    _user = os.environ.get('DB_USER', 'root')
    _pass = os.environ.get('DB_PASSWORD', '')
    SQLALCHEMY_DATABASE_URI: str = (
        f"mysql+pymysql://{_user}:{quote_plus(_pass)}@{_host}:{_port}/{_test_name}"
        "?charset=utf8mb4"
    )
    # NullPool: every connection is closed immediately after use.
    # This prevents MySQL "DROP DATABASE: db in use" hangs in tests.
    SQLALCHEMY_ENGINE_OPTIONS: dict = {
        'poolclass': __import__('sqlalchemy.pool', fromlist=['NullPool']).NullPool,
        'isolation_level': 'READ COMMITTED',
    }
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)


class ProductionConfig(BaseConfig):
    """Production environment."""
    DEBUG: bool = False
    SQLALCHEMY_ECHO: bool = False


_CONFIG_MAP = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
}


def get_config() -> type:
    """Return the config class for the current FLASK_ENV."""
    env = os.environ.get('FLASK_ENV', 'development').lower()
    return _CONFIG_MAP.get(env, DevelopmentConfig)
