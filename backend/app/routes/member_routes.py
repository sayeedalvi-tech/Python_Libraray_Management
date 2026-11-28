"""
Member routes — /api/v1/members/

GET    /                   paginated list + search/filter
POST   /                   create
GET    /<id>               get by id
PATCH  /<id>               update
POST   /<id>/deactivate    suspend/expire
POST   /<id>/reactivate    re-activate
DELETE /<id>               hard delete (no history)
"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.services import member_service
from app.schemas import MemberCreateSchema, MemberUpdateSchema, MemberSearchSchema
from app.utils.responses import (success, created, not_found, conflict,
                                  unprocessable, paginated)
from app.utils.pagination import get_pagination_params, paginate_query
from app.utils.decorators import admin_required, any_role_required

members_bp = Blueprint('members', __name__, url_prefix='/api/v1/members')


@members_bp.route('', methods=['GET'])
@any_role_required
def list_members():
    page, per_page = get_pagination_params()
    schema = MemberSearchSchema()
    try:
        filters = schema.load(request.args.to_dict(flat=True))
    except ValidationError as e:
        return unprocessable(str(e.messages))
    q = member_service.list_members(filters, page, per_page)
    result = paginate_query(q, page, per_page)
    items = [member_service.serialize(m) for m in result['items']]
    return paginated(items, result['pagination'])


@members_bp.route('', methods=['POST'])
@any_role_required
def create_member():
    schema = MemberCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        m = member_service.create_member(data, actor)
    except ValueError as e:
        return conflict(str(e))
    return created(member_service.serialize(m), message='Member created')


@members_bp.route('/<int:member_id>', methods=['GET'])
@any_role_required
def get_member(member_id):
    m = member_service.get_member(member_id)
    if not m:
        return not_found('Member')
    return success(member_service.serialize(m))


@members_bp.route('/<int:member_id>', methods=['PATCH'])
@any_role_required
def update_member(member_id):
    m = member_service.get_member(member_id)
    if not m:
        return not_found('Member')
    schema = MemberUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    if not data:
        return unprocessable('No updatable fields provided')
    actor = get_jwt_identity()
    try:
        m = member_service.update_member(m, data, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(member_service.serialize(m), message='Member updated')


@members_bp.route('/<int:member_id>/deactivate', methods=['POST'])
@any_role_required
def deactivate_member(member_id):
    m = member_service.get_member(member_id)
    if not m:
        return not_found('Member')
    body = request.get_json(silent=True) or {}
    new_status = body.get('status', 'Suspended')
    if new_status not in ('Suspended', 'Expired'):
        return unprocessable("status must be 'Suspended' or 'Expired'")
    actor = get_jwt_identity()
    try:
        m = member_service.deactivate_member(m, actor, new_status)
    except ValueError as e:
        return conflict(str(e))
    return success(member_service.serialize(m), message='Member deactivated')


@members_bp.route('/<int:member_id>/reactivate', methods=['POST'])
@any_role_required
def reactivate_member(member_id):
    m = member_service.get_member(member_id)
    if not m:
        return not_found('Member')
    actor = get_jwt_identity()
    m = member_service.reactivate_member(m, actor)
    return success(member_service.serialize(m), message='Member reactivated')


@members_bp.route('/<int:member_id>', methods=['DELETE'])
@admin_required
def delete_member(member_id):
    m = member_service.get_member(member_id)
    if not m:
        return not_found('Member')
    actor = get_jwt_identity()
    try:
        member_service.delete_member(m, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(message='Member deleted')
