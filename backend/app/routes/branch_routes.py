"""
Branch routes — /api/v1/branches/

GET    /         list (any auth)
POST   /         create (admin)
GET    /<id>     get by id (any auth)
PATCH  /<id>     update (admin)
DELETE /<id>     delete if empty (admin)
"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.services import branch_service
from app.schemas import BranchCreateSchema, BranchUpdateSchema
from app.utils.responses import success, created, not_found, conflict, unprocessable
from app.utils.decorators import admin_required, any_role_required

branch_bp = Blueprint('branches', __name__, url_prefix='/api/v1/branches')


@branch_bp.route('', methods=['GET'])
@any_role_required
def list_branches():
    return success(branch_service.list_branches())


@branch_bp.route('', methods=['POST'])
@admin_required
def create_branch():
    schema = BranchCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        b = branch_service.create_branch(data, actor)
    except ValueError as e:
        return conflict(str(e))
    return created(branch_service.serialize(b), message='Branch created')


@branch_bp.route('/<branch_id>', methods=['GET'])
@any_role_required
def get_branch(branch_id):
    b = branch_service.get_branch(branch_id)
    if not b:
        return not_found('Branch')
    return success(branch_service.serialize(b))


@branch_bp.route('/<branch_id>', methods=['PATCH'])
@admin_required
def update_branch(branch_id):
    b = branch_service.get_branch(branch_id)
    if not b:
        return not_found('Branch')
    schema = BranchUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        b = branch_service.update_branch(b, data, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(branch_service.serialize(b), message='Branch updated')


@branch_bp.route('/<branch_id>', methods=['DELETE'])
@admin_required
def delete_branch(branch_id):
    b = branch_service.get_branch(branch_id)
    if not b:
        return not_found('Branch')
    actor = get_jwt_identity()
    try:
        branch_service.delete_branch(b, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(message='Branch deleted')
