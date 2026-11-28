"""
Root test conftest.

Provides the shared `app` fixture used by Phase 2 schema tests.
Phase 3 API tests use their own conftest in tests/phase3/.

IMPORTANT: This fixture does NOT auto-create or connect to the test DB.
           Each phase's local conftest handles DB lifecycle.
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


@pytest.fixture(scope='session')
def app():
    """
    Flask app for Phase 2 schema tests (connects to library_analytics_test).
    Phase 3 overrides this in its own conftest.
    """
    from app import create_app
    application = create_app('testing')
    yield application
    # Gracefully dispose engine on session teardown to avoid lost-connection errors
    try:
        from app.extensions import db
        db.session.remove()
        db.engine.dispose()
    except Exception:
        pass


@pytest.fixture
def client(app):
    return app.test_client()
