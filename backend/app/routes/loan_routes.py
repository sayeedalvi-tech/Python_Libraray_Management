"""
Circulation / Loan routes — /api/v1/loans/

POST   /issue                 Issue a book copy to a member
POST   /                      Alias to /issue
POST   /<id>/return           Return a borrowed book copy
GET    /                      Paginated list of loans + filtering
GET    /<id>                  Get loan details by ID
"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.services import loan_service, fine_service
from app.schemas import LoanSchema, LoanIssueSchema, LoanReturnSchema, LoanSearchSchema
from app.utils.responses import (success, created, not_found, conflict,
                                  unprocessable, paginated)
from app.utils.pagination import get_pagination_params, paginate_query
from app.utils.decorators import any_role_required

loans_bp = Blueprint('loans', __name__, url_prefix='/api/v1/loans')


@loans_bp.route('', methods=['GET'])
@any_role_required
def list_loans():
    """List loans with optional filters and pagination."""
    page, per_page = get_pagination_params()
    schema = LoanSearchSchema()
    try:
        filters = schema.load(request.args.to_dict(flat=True))
    except ValidationError as e:
        return unprocessable(str(e.messages))

    q = loan_service.list_loans(filters, page, per_page)
    result = paginate_query(q, page, per_page)
    items = [loan_service.serialize_loan(l) for l in result['items']]
    return paginated(items, result['pagination'])


@loans_bp.route('/<int:loan_id>', methods=['GET'])
@any_role_required
def get_loan(loan_id):
    """Retrieve details of a single loan."""
    loan = loan_service.get_loan(loan_id)
    if not loan:
        return not_found('Loan')
    return success(loan_service.serialize_loan(loan))


@loans_bp.route('/issue', methods=['POST'])
@loans_bp.route('', methods=['POST'])
@any_role_required
def issue_book():
    """Issue a book copy to an active member."""
    schema = LoanIssueSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    actor = get_jwt_identity()
    try:
        loan = loan_service.issue_book(data, actor)
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    return created(loan_service.serialize_loan(loan), message='Book copy issued successfully')


@loans_bp.route('/<int:loan_id>/return', methods=['POST'])
@any_role_required
def return_book(loan_id):
    """Return a borrowed book copy and assess any overdue fines."""
    schema = LoanReturnSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return unprocessable(str(e.messages))

    actor = get_jwt_identity()
    return_date = data.get('return_date')

    try:
        loan, fine = loan_service.return_book(loan_id, actor, return_date)
    except KeyError as e:
        return not_found(str(e))
    except ValueError as e:
        return conflict(str(e))

    res_data = {
        'loan': loan_service.serialize_loan(loan),
        'fine': fine_service.serialize_fine(fine) if fine else None,
    }
    return success(res_data, message='Book copy returned successfully')
