"""
Employee routes — /api/v1/employees/

GET    /                   list (admin + librarian)
POST   /                   create (admin only)
GET    /<id>               get by id (admin + librarian)
PATCH  /<id>               update (admin only)
PUT    /<id>/role          change role (admin only)
POST   /<id>/deactivate    deactivate (admin only)
DELETE /<id>               hard delete (admin only, no loan history)
PATCH  /me/password        change own password (any auth)
"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from marshmallow import ValidationError

from app.services import employee_service
from app.schemas import (EmployeeCreateSchema, EmployeeUpdateSchema,
                          PasswordChangeSchema, RoleUpdateSchema)
from app.utils.responses import (success, created, not_found, conflict,
                                  unprocessable, forbidden)
from app.utils.decorators import admin_required, any_role_required

employees_bp = Blueprint('employees', __name__, url_prefix='/api/v1/employees')


@employees_bp.route('', methods=['GET'])
@admin_required
def list_employees():
    search = request.args.get('q')
    status = request.args.get('status')
    return success(employee_service.list_employees(search, status))


@employees_bp.route('', methods=['POST'])
@admin_required
def create_employee():
    schema = EmployeeCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        emp = employee_service.create_employee(data, actor)
    except ValueError as e:
        return conflict(str(e))
    return created(employee_service.serialize(emp), message='Employee created')


@employees_bp.route('/<emp_id>', methods=['GET'])
@admin_required
def get_employee(emp_id):
    emp = employee_service.get_employee(emp_id)
    if not emp:
        return not_found('Employee')
    return success(employee_service.serialize(emp))


@employees_bp.route('/<emp_id>', methods=['PATCH'])
@admin_required
def update_employee(emp_id):
    emp = employee_service.get_employee(emp_id)
    if not emp:
        return not_found('Employee')
    schema = EmployeeUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    if not data:
        return unprocessable('No updatable fields provided')
    actor = get_jwt_identity()
    try:
        emp = employee_service.update_employee(emp, data, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(employee_service.serialize(emp), message='Employee updated')


@employees_bp.route('/<emp_id>/role', methods=['PUT'])
@admin_required
def change_role(emp_id):
    emp = employee_service.get_employee(emp_id)
    if not emp:
        return not_found('Employee')
    schema = RoleUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        emp = employee_service.change_role(emp, data['role'], actor)
    except ValueError as e:
        return conflict(str(e))
    return success(employee_service.serialize(emp), message='Role updated')


@employees_bp.route('/<emp_id>/deactivate', methods=['POST'])
@admin_required
def deactivate_employee(emp_id):
    emp = employee_service.get_employee(emp_id)
    if not emp:
        return not_found('Employee')
    actor = get_jwt_identity()
    emp = employee_service.deactivate_employee(emp, actor)
    return success(employee_service.serialize(emp), message='Employee deactivated')


@employees_bp.route('/<emp_id>', methods=['DELETE'])
@admin_required
def delete_employee(emp_id):
    emp = employee_service.get_employee(emp_id)
    if not emp:
        return not_found('Employee')
    actor = get_jwt_identity()
    try:
        employee_service.delete_employee(emp, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(message='Employee deleted')


@employees_bp.route('/me/password', methods=['PATCH'])
@any_role_required
def change_password():
    verify_jwt_in_request()
    schema = PasswordChangeSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    emp = employee_service.get_employee(actor)
    if not emp:
        return not_found('Employee')
    try:
        employee_service.change_password(emp, data['current_password'],
                                          data['new_password'])
    except ValueError as e:
        return conflict(str(e))
    return success(message='Password changed')
