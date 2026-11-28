"""
Audit Log routes — /api/v1/audit/

GET / — List and filter audit logs with pagination
"""
from flask import Blueprint, request
from app.models.audit_log import AuditLog
from app.utils.responses import paginated
from app.utils.pagination import get_pagination_params, paginate_query
from app.utils.decorators import any_role_required

audit_bp = Blueprint('audit', __name__, url_prefix='/api/v1/audit')


@audit_bp.route('', methods=['GET'])
@any_role_required
def list_audit_logs():
    """List audit logs with search, action, entity_type, emp_id filter and pagination."""
    page, per_page = get_pagination_params()
    query = AuditLog.query.order_by(AuditLog.timestamp.desc(), AuditLog.log_id.desc())

    action = request.args.get('action')
    if action:
        query = query.filter(AuditLog.action == action)

    entity_type = request.args.get('entity_type')
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)

    emp_id = request.args.get('emp_id')
    if emp_id:
        query = query.filter(AuditLog.emp_id == emp_id)

    q = request.args.get('q')
    if q:
        search = f"%{q}%"
        query = query.filter(
            (AuditLog.action.ilike(search)) |
            (AuditLog.entity_type.ilike(search)) |
            (AuditLog.entity_id.ilike(search)) |
            (AuditLog.details.ilike(search))
        )

    result = paginate_query(query, page, per_page)
    items = [{
        'log_id': log.log_id,
        'emp_id': log.emp_id,
        'action': log.action,
        'entity_type': log.entity_type,
        'entity_id': log.entity_id,
        'timestamp': log.timestamp.isoformat() if log.timestamp else None,
        'ip_address': log.ip_address,
        'details': log.details,
    } for log in result['items']]

    return paginated(items, result['pagination'])
