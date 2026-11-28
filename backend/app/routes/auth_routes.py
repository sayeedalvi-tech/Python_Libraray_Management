"""
Authentication routes.

/api/v1/auth/login        POST    username+password → access token
/api/v1/auth/logout       POST    revoke current token
/api/v1/auth/me           GET     current identity
/api/v1/auth/refresh      POST    refresh access token
"""
from flask import Blueprint, request
from flask_jwt_extended import (create_access_token, create_refresh_token,
                                get_jwt_identity, get_jwt, verify_jwt_in_request,
                                set_refresh_cookies)
from marshmallow import ValidationError

from app.extensions import db
from app.services import auth_service
from app.utils.responses import success, error, unprocessable, forbidden
from app.utils.audit import log_action

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')

import os
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev')
REFRESH_TOKEN_SECRET = SECRET_KEY + '_refresh'


@auth_bp.route('/login', methods=['POST'])
def login():
    """Authenticate and issue access + refresh tokens."""
    from app.schemas import LoginSchema
    schema = LoginSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    username = data.get('username', '').strip().lower()
    password = data.get('password') or ''

    try:
        emp = auth_service.authenticate(username, password)
    except PermissionError as e:
        return error(str(e), code='account_blocked', status_code=403)

    if emp is None:
        # Invalid credentials — do not reveal which part failed
        return error('Invalid username or password',
                     code='invalid_credentials', status_code=401)

    identity = auth_service.build_jwt_identity(emp)
    claims = auth_service.build_jwt_claims(emp)
    access_token = create_access_token(
        identity=identity, additional_claims=claims)
    refresh_token = create_refresh_token(identity=identity,
                                          additional_claims=claims)

    # Audit LOGIN
    log_action('LOGIN', 'Auth', emp.emp_id, emp.emp_id,
               {'username': username})
    db.session.commit()

    return success({
        'access_token': access_token,
        'refresh_token': refresh_token,
        'employee': {
            'emp_id': emp.emp_id,
            'username': emp.username,
            'role': emp.role,
            'emp_name': emp.emp_name,
        }
    }, message='Login successful')


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Revoke the current access token (blocklist)."""
    verify_jwt_in_request()
    jti = get_jwt()['jti']
    auth_service.revoke_token(jti)
    return success(message='Logged out — token revoked')


@auth_bp.route('/me', methods=['GET'])
def me():
    """Return the current employee's public profile."""
    verify_jwt_in_request()
    from app.utils.decorators import _current_employee
    emp = _current_employee()
    if not emp:
        return error('Employee not found', code='not_found', status_code=404)
    from app.services.employee_service import serialize
    return success(serialize(emp))


@auth_bp.route('/refresh', methods=['POST'])
def refresh():
    """Issue a new access token using a refresh token."""
    from flask_jwt_extended import verify_refresh_jwt_in_request
    verify_refresh_jwt_in_request()
    identity = get_jwt_identity()
    from app.models.employee import Employee
    emp = db.session.get(Employee, identity)
    if not emp or not emp.is_active:
        return error('Employee not found or inactive',
                     code='not_found', status_code=404)
    claims = auth_service.build_jwt_claims(emp)
    access_token = create_access_token(identity=identity,
                                       additional_claims=claims)
    return success({'access_token': access_token}, message='Token refreshed')
