"""
Category routes — /api/v1/categories/

GET    /             list (any authenticated)
POST   /             create (admin only)
GET    /<id>         get by id
PATCH  /<id>         update (admin only)
DELETE /<id>         delete if unused (admin only)
"""
from flask import Blueprint, request
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from marshmallow import ValidationError

from app.services import category_service
from app.schemas import CategorySchema, CategoryUpdateSchema
from app.utils.responses import success, created, not_found, conflict, unprocessable
from app.utils.decorators import admin_required, any_role_required

cat_bp = Blueprint('categories', __name__, url_prefix='/api/v1/categories')


@cat_bp.route('', methods=['GET'])
@any_role_required
def list_categories():
    q = request.args.get('q')
    return success(category_service.list_categories(search=q))


@cat_bp.route('', methods=['POST'])
@admin_required
def create_category():
    schema = CategorySchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        cat = category_service.create_category(data, actor)
    except ValueError as e:
        return conflict(str(e))
    return created(category_service.serialize(cat), message='Category created')


@cat_bp.route('/<int:category_id>', methods=['GET'])
@any_role_required
def get_category(category_id):
    cat = category_service.get_category(category_id)
    if not cat:
        return not_found('Category')
    return success(category_service.serialize(cat))


@cat_bp.route('/<int:category_id>', methods=['PATCH'])
@admin_required
def update_category(category_id):
    cat = category_service.get_category(category_id)
    if not cat:
        return not_found('Category')
    schema = CategoryUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    if not data:
        return unprocessable('No updatable fields provided')
    actor = get_jwt_identity()
    try:
        cat = category_service.update_category(cat, data, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(category_service.serialize(cat), message='Category updated')


@cat_bp.route('/<int:category_id>', methods=['DELETE'])
@admin_required
def delete_category(category_id):
    cat = category_service.get_category(category_id)
    if not cat:
        return not_found('Category')
    actor = get_jwt_identity()
    try:
        category_service.delete_category(cat, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(message='Category deleted')
