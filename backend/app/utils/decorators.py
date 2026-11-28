"""
Authorization decorators.

Enforce role checks server-side, never by hiding frontend buttons.
"""
from functools import wraps
from flask import request
from app.extensions import db
from app.models.employee import Employee
from app.utils.responses import forbidden, unprocessable, error

def _current_employee():
    """Load the Employee for the JWT identity, or None."""
    from flask_jwt_extended import get_jwt_identity
    try:
        emp_id = get_jwt_identity()
    except Exception:
        return None
    if not emp_id:
        return None
    return db.session.get(Employee, emp_id)


def _current_role():
    """Return the role claim from the current JWT."""
    try:
        from flask_jwt_extended import get_jwt
        claims = get_jwt()
        return claims.get('role')
    except Exception:
        return None


def roles_required(*roles):
    """
    Restrict an endpoint to the listed roles.

    Usage:
        @roles_required('admin')
        @roles_required('admin', 'librarian')
    """
    def wrapper(fn):
        @wraps(fn)
        def decorated(*args, **kwargs):
            from flask_jwt_extended import verify_jwt_in_request, get_jwt
            verify_jwt_in_request()
            claims = get_jwt()
            if claims.get('role') not in roles:
                return forbidden(
                    f"Requires role: {' or '.join(roles)}")
            return fn(*args, **kwargs)
        return decorated
    return wrapper


def admin_required(fn):
    """Shorthand for @roles_required('admin')."""
    return roles_required('admin')(fn)


def any_role_required(fn):
    """Any authenticated (admin or librarian)."""
    return roles_required('admin', 'librarian')(fn)
