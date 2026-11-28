"""
Application factory for the Library Circulation & Analytics Tracker.

Usage:
    from app import create_app
    app = create_app()          # uses FLASK_ENV from environment
    app = create_app('testing') # explicit override
"""
from flask import Flask
from .config import get_config
from .extensions import db, migrate, jwt


def create_app(config_name: str | None = None) -> Flask:
    """
    Create and configure the Flask application.

    Args:
        config_name: Optional config class name override
                     ('development', 'testing', 'production').
                     Defaults to FLASK_ENV environment variable.

    Returns:
        A fully configured Flask application instance.
    """
    app = Flask(__name__)

    # ── Load configuration ────────────────────────────────────
    if config_name:
        from .config.settings import _CONFIG_MAP
        cfg = _CONFIG_MAP.get(config_name, get_config())
    else:
        cfg = get_config()
    app.config.from_object(cfg)

    # ── Bind extensions ───────────────────────────────────────
    db.init_app(app)
    migrate.init_app(app, db, directory='migrations')
    jwt.init_app(app)

    # ── Import models so Flask-Migrate / Alembic can discover them ───────
    with app.app_context():
        from app import models  # noqa: F401 — registers all table metadata

    # ── Register blueprints ───────────────────────────────────
    _register_blueprints(app)

    # ── Register error handlers ───────────────────────────────
    _register_error_handlers(app)

    # ── Register JWT callbacks ────────────────────────────────
    _register_jwt_callbacks(app)

    # ── Health check ─────────────────────────────────────────
    @app.get('/health')
    def health():
        return {'status': 'ok', 'service': 'library-api'}

    return app


def _register_blueprints(app: Flask) -> None:
    """Register all API blueprints under /api/v1/."""
    from app.routes.auth_routes import auth_bp
    from app.routes.category_routes import cat_bp
    from app.routes.branch_routes import branch_bp
    from app.routes.book_routes import books_bp, copies_bp
    from app.routes.member_routes import members_bp
    from app.routes.employee_routes import employees_bp
    from app.routes.loan_routes import loans_bp
    from app.routes.fine_routes import fines_bp
    from app.routes.analytics_routes import analytics_bp
    from app.routes.audit_routes import audit_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(cat_bp)
    app.register_blueprint(branch_bp)
    app.register_blueprint(books_bp)
    app.register_blueprint(copies_bp)
    app.register_blueprint(members_bp)
    app.register_blueprint(employees_bp)
    app.register_blueprint(loans_bp)
    app.register_blueprint(fines_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(audit_bp)


def _register_error_handlers(app: Flask) -> None:
    """Centralized exception handling — consistent JSON error envelope."""
    from werkzeug.exceptions import HTTPException
    from sqlalchemy.exc import IntegrityError
    from marshmallow import ValidationError as MarshmallowValidationError

    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        return {
            'success': False,
            'error': e.description,
            'code': e.name.lower().replace(' ', '_'),
        }, e.code

    @app.errorhandler(MarshmallowValidationError)
    def handle_validation_error(e):
        from app.utils.responses import unprocessable
        return unprocessable(str(e.messages))

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(e):
        from app.utils.responses import conflict
        import logging
        logging.getLogger(__name__).error(f'IntegrityError: {e}')
        # Pull the MySQL message
        orig = getattr(e, 'orig', None)
        if orig and hasattr(orig, 'args') and len(orig.args) >= 2:
            msg = orig.args[1]
        elif orig and hasattr(orig, 'args'):
            msg = str(orig.args[0])
        else:
            msg = str(e)
        return conflict(msg)

    @app.errorhandler(Exception)
    def handle_generic_error(e):
        from flask import current_app
        current_app.logger.error(f'Unhandled error: {e}', exc_info=True)
        return {
            'success': False,
            'error': 'Internal server error',
            'code': 'internal_error',
        }, 500


def _register_jwt_callbacks(app: Flask) -> None:
    """
    Register JWT error/token callbacks.
    Ensures consistent JSON error responses for auth failures.
    """
    from flask_jwt_extended import JWTManager
    from flask import jsonify

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        from app.services import auth_service
        return auth_service.is_token_revoked(jwt_payload['jti'])

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({'error': 'Token has expired', 'code': 'token_expired'}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({'error': 'Invalid token', 'code': 'invalid_token'}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify({'error': 'Authorization token required',
                        'code': 'authorization_required'}), 401

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify({'error': 'Token has been revoked',
                        'code': 'token_revoked'}), 401
