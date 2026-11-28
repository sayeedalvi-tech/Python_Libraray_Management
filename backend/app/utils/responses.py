"""
Consistent JSON response envelope helpers.

Every API response uses one of:
  success(data, message, status_code)   → {"success": true,  "data": ..., "message": ...}
  error(message, code, status_code)     → {"success": false, "error": ..., "code": ...}
  paginated(items, pagination_meta)     → {"success": true,  "data": [...], "pagination": ...}
"""
from flask import jsonify


def success(data=None, message: str = "OK", status_code: int = 200):
    """Return a successful JSON response."""
    body = {"success": True, "message": message}
    if data is not None:
        body["data"] = data
    return jsonify(body), status_code


def created(data=None, message: str = "Created"):
    """201 Created convenience wrapper."""
    return success(data=data, message=message, status_code=201)


def no_content():
    """204 No Content (e.g. delete with nothing to return)."""
    return "", 204


def error(message: str, code: str = "error", status_code: int = 400):
    """Return an error JSON response."""
    body = {"success": False, "error": message, "code": code}
    return jsonify(body), status_code


def not_found(resource: str = "Resource"):
    return error(f"{resource} not found", code="not_found", status_code=404)


def forbidden(message: str = "Insufficient permissions"):
    return error(message, code="forbidden", status_code=403)


def conflict(message: str):
    return error(message, code="conflict", status_code=409)


def unprocessable(message: str):
    return error(message, code="validation_error", status_code=422)


def paginated(items, pagination: dict, message: str = "OK"):
    """Return a paginated list response."""
    body = {
        "success": True,
        "message": message,
        "data": items,
        "pagination": pagination,
    }
    return jsonify(body), 200
