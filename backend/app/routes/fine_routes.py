"""
Fine & Financial routes — /api/v1/fines/

GET    /                      Paginated list of fines + filtering
GET    /<id>                  Get fine details by ID
POST   /                      Manually assess a fine
PATCH  /<id>                  Adjust a fine
POST   /<id>/waive            Waive/void an unpaid fine
POST   /<id>/payments         Record full or partial payment
GET    /<id>/payments         List payments recorded against a fine
POST   /payments/<id>/void    Void a previously recorded payment (Admin only)
GET    /config                View current circulation & fine configuration
PATCH  /config                Update FINE_PER_DAY (Admin only)
"""
from flask import Blueprint, request, current_app
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.services import fine_service
from app.schemas import (FineSchema, FineCreateSchema, FineUpdateSchema,
                          FineWaiveSchema, FinePaymentCreateSchema,
                          PaymentVoidSchema, FinePaymentSchema, FineSearchSchema)
from app.utils.responses import (success, created, not_found, conflict,
                                  unprocessable, paginated)
from app.utils.pagination import get_pagination_params, paginate_query
from app.utils.decorators import any_role_required, admin_required

fines_bp = Blueprint('fines', __name__, url_prefix='/api/v1/fines')


@fines_bp.route('', methods=['GET'])
@any_role_required
def list_fines():
    """List fines with filters and pagination."""
    page, per_page = get_pagination_params()
    schema = FineSearchSchema()
    try:
        filters = schema.load(request.args.to_dict(flat=True))
    except ValidationError as e:
        return unprocessable(str(e.messages))

    q = fine_service.list_fines(filters, page, per_page)
    result = paginate_query(q, page, per_page)
    items = [fine_service.serialize_fine(f) for f in result['items']]
    return paginated(items, result['pagination'])


@fines_bp.route('/<int:fine_id>', methods=['GET'])
@any_role_required
def get_fine(fine_id):
    """Retrieve details for a single fine."""
    fine = fine_service.get_fine(fine_id)
    if not fine:
        return not_found('Fine')
    data = fine_service.serialize_fine(fine)
    payments = fine_service.list_payments(fine_id)
    data['payments'] = [fine_service.serialize_payment(p) for p in payments]
    return success(data)


@fines_bp.route('', methods=['POST'])
@any_role_required
def create_fine():
    """Manually assess a fine."""
    schema = FineCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    actor = get_jwt_identity()
    try:
        fine = fine_service.create_fine(data, actor)
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    return created(fine_service.serialize_fine(fine), message='Fine assessed successfully')


@fines_bp.route('/<int:fine_id>', methods=['PATCH'])
@any_role_required
def update_fine(fine_id):
    """Adjust fine amount or status."""
    schema = FineUpdateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    if not data:
        return unprocessable('No updatable fields provided')

    actor = get_jwt_identity()
    try:
        fine = fine_service.update_fine(fine_id, data, actor)
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    return success(fine_service.serialize_fine(fine), message='Fine adjusted successfully')


@fines_bp.route('/<int:fine_id>/waive', methods=['POST'])
@any_role_required
def waive_fine(fine_id):
    """Waive an unpaid or partially paid fine."""
    schema = FineWaiveSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    actor = get_jwt_identity()
    reason = data.get('reason', 'Waived by staff')

    try:
        fine = fine_service.waive_fine(fine_id, actor, reason)
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    return success(fine_service.serialize_fine(fine), message='Fine waived successfully')


@fines_bp.route('/<int:fine_id>/payments', methods=['POST'])
@any_role_required
def pay_fine(fine_id):
    """Record a full or partial payment against a fine."""
    schema = FinePaymentCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    actor = get_jwt_identity()
    try:
        payment = fine_service.record_payment(fine_id, data, actor)
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    return created(fine_service.serialize_payment(payment), message='Payment recorded successfully')


@fines_bp.route('/<int:fine_id>/payments', methods=['GET'])
@any_role_required
def list_fine_payments(fine_id):
    """List all payment records for a fine."""
    fine = fine_service.get_fine(fine_id)
    if not fine:
        return not_found('Fine')
    payments = fine_service.list_payments(fine_id)
    return success([fine_service.serialize_payment(p) for p in payments])


@fines_bp.route('/payments/<int:payment_id>/void', methods=['POST'])
@admin_required
def void_payment(payment_id):
    """Void a previously recorded payment (Admin only)."""
    schema = PaymentVoidSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    actor = get_jwt_identity()
    try:
        payment = fine_service.void_payment(payment_id, actor, data['reason'])
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    return success(fine_service.serialize_payment(payment), message='Payment voided successfully')


@fines_bp.route('/config', methods=['GET'])
@any_role_required
def get_fine_config():
    """Get the current fine rate and default loan duration."""
    return success({
        'fine_per_day': current_app.config.get('FINE_PER_DAY'),
        'default_loan_days': current_app.config.get('DEFAULT_LOAN_DAYS', 14),
    })


@fines_bp.route('/config', methods=['PATCH'])
@admin_required
def update_fine_config():
    """Update FINE_PER_DAY (Admin only)."""
    body = request.get_json(silent=True) or {}
    if 'fine_per_day' not in body:
        return unprocessable("Field 'fine_per_day' is required.")

    rate = body['fine_per_day']
    if rate is not None:
        try:
            rate = float(rate)
            if rate < 0:
                raise ValueError()
        except (ValueError, TypeError):
            return unprocessable("'fine_per_day' must be a non-negative number or null.")

    current_app.config['FINE_PER_DAY'] = rate
    return success({
        'fine_per_day': current_app.config.get('FINE_PER_DAY'),
        'default_loan_days': current_app.config.get('DEFAULT_LOAN_DAYS', 14),
    }, message='Fine configuration updated')
