"""
Isolated conftest for Phase 3 API tests.

NullPool in TestingConfig ensures connections are never held between requests,
so DROP DATABASE never blocks on open connections.
"""
import os
import sys
import pytest
import pymysql

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..')))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))

HOST    = os.environ.get('DB_HOST', 'localhost')
PORT    = int(os.environ.get('DB_PORT', '3306'))
USER    = os.environ.get('DB_USER', 'root')
PASS    = os.environ.get('DB_PASSWORD', '')
TEST_DB = 'library_analytics_test'


@pytest.fixture(scope='session')
def app():
    """Flask test app with NullPool (no connection retention)."""
    from app import create_app
    return create_app('testing')


@pytest.fixture(scope='session', autouse=True)
def fresh_test_db(app):
    """
    Drop and recreate the test DB, then create all tables.
    NullPool means SA releases every connection immediately, so
    DROP DATABASE never blocks.
    """
    # Dispose any engine pool connections inside an app context
    from app.extensions import db as _db
    with app.app_context():
        _db.engine.dispose()

    # Now recreate the database using a plain pymysql connection
    admin = pymysql.connect(host=HOST, port=PORT, user=USER, password=PASS)
    cur = admin.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB}`")
    cur.execute(f"CREATE DATABASE `{TEST_DB}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    admin.commit()
    admin.close()

    # Create all tables
    with app.app_context():
        _db.create_all()

    yield


@pytest.fixture(scope='session')
def client(app, fresh_test_db):
    return app.test_client()
