"""
Pagination helper.

Usage:
    page, per_page = get_pagination_params(request)
    query = Book.query.filter(...)
    result = paginate_query(query, page, per_page)
    return paginated(result['items'], result['pagination'])
"""
from flask import request, current_app


def get_pagination_params(req=None):
    """Extract and clamp page/per_page from request query string."""
    req = req or request
    try:
        page = max(1, int(req.args.get('page', 1)))
    except (ValueError, TypeError):
        page = 1
    try:
        per_page = int(req.args.get('per_page',
                                    current_app.config.get('DEFAULT_PAGE_SIZE', 20)))
        per_page = max(1, min(per_page,
                              current_app.config.get('MAX_PAGE_SIZE', 100)))
    except (ValueError, TypeError):
        per_page = current_app.config.get('DEFAULT_PAGE_SIZE', 20)
    return page, per_page


def paginate_query(query, page: int, per_page: int) -> dict:
    """
    Execute a paginated SQLAlchemy query.

    Returns a dict with:
      items       — serialized list (caller passes already-serialized dicts)
      pagination  — {page, per_page, total, pages, has_next, has_prev}
    """
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        'items': pagination.items,
        'pagination': {
            'page': pagination.page,
            'per_page': pagination.per_page,
            'total': pagination.total,
            'pages': pagination.pages,
            'has_next': pagination.has_next,
            'has_prev': pagination.has_prev,
        }
    }
