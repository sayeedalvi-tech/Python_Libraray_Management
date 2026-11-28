"""
Book routes — /api/v1/books/

GET    /                    paginated list + search/filter (any auth)
POST   /                    create (any auth — librarians add books)
GET    /<id>                get by id
GET    /<id>/copies          list copies for a book
PATCH  /<id>                update
DELETE /<id>                delete if no loan history (admin)
POST   /<id>/copies         add copies
"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.services import book_service
from app.schemas import (BookCreateSchema, BookUpdateSchema, BookSearchSchema,
                          BookCopyCreateSchema, BookCopyUpdateSchema)
from app.utils.responses import (success, created, not_found, conflict,
                                  unprocessable, paginated)
from app.utils.pagination import get_pagination_params, paginate_query
from app.utils.decorators import admin_required, any_role_required

books_bp = Blueprint('books', __name__, url_prefix='/api/v1/books')


@books_bp.route('', methods=['GET'])
@any_role_required
def list_books():
    page, per_page = get_pagination_params()
    schema = BookSearchSchema()
    try:
        filters = schema.load(request.args.to_dict(flat=True))
    except ValidationError as e:
        return unprocessable(str(e.messages))
    q = book_service.list_books(filters, page, per_page)
    result = paginate_query(q, page, per_page)
    items = [book_service.serialize_book(b) for b in result['items']]
    return paginated(items, result['pagination'])


@books_bp.route('', methods=['POST'])
@any_role_required
def create_book():
    schema = BookCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        book = book_service.create_book(data, actor)
    except ValueError as e:
        return conflict(str(e))
    return created(book_service.serialize_book(book), message='Book created')


@books_bp.route('/<int:book_id>', methods=['GET'])
@any_role_required
def get_book(book_id):
    book = book_service.get_book(book_id)
    if not book:
        return not_found('Book')
    return success(book_service.serialize_book(book))


@books_bp.route('/<int:book_id>', methods=['PATCH'])
@any_role_required
def update_book(book_id):
    book = book_service.get_book(book_id)
    if not book:
        return not_found('Book')
    schema = BookUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    if not data:
        return unprocessable('No updatable fields provided')
    actor = get_jwt_identity()
    try:
        book = book_service.update_book(book, data, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(book_service.serialize_book(book), message='Book updated')


@books_bp.route('/<int:book_id>', methods=['DELETE'])
@admin_required
def delete_book(book_id):
    book = book_service.get_book(book_id)
    if not book:
        return not_found('Book')
    actor = get_jwt_identity()
    try:
        book_service.delete_book(book, actor)
    except ValueError as e:
        return conflict(str(e))
    return success(message='Book deleted')


# ── Copies subresource ─────────────────────────────────────────

@books_bp.route('/<int:book_id>/copies', methods=['GET'])
@any_role_required
def list_copies(book_id):
    book = book_service.get_book(book_id)
    if not book:
        return not_found('Book')
    return success(book_service.list_copies(book_id))


@books_bp.route('/<int:book_id>/copies', methods=['POST'])
@any_role_required
def add_copies(book_id):
    book = book_service.get_book(book_id)
    if not book:
        return not_found('Book')
    schema = BookCopyCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        copies = book_service.add_copies(book, data.get('quantity', 1),
                                         data.get('barcode'), actor)
    except ValueError as e:
        return conflict(str(e))
    return created([book_service.serialize_copy(c) for c in copies],
                   message=f"{len(copies)} copy/copies added")


# ── Individual copy management (top-level) ─────────────────────

copies_bp = Blueprint('copies', __name__, url_prefix='/api/v1/copies')


@copies_bp.route('/<int:copy_id>', methods=['GET'])
@any_role_required
def get_copy(copy_id):
    copy = book_service.get_copy(copy_id)
    if not copy:
        return not_found('Book copy')
    return success(book_service.serialize_copy(copy))


@copies_bp.route('/<int:copy_id>', methods=['PATCH'])
@any_role_required
def update_copy(copy_id):
    copy = book_service.get_copy(copy_id)
    if not copy:
        return not_found('Book copy')
    schema = BookCopyUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))
    actor = get_jwt_identity()
    try:
        copy = book_service.update_copy_status(copy, data['status'], actor)
    except ValueError as e:
        return conflict(str(e))
    return success(book_service.serialize_copy(copy), message='Copy updated')
