"""Marshmallow schemas for Circulation / Loans."""
from marshmallow import Schema, fields, validate, EXCLUDE
from .validation import validate_iso_date, validate_positive_int


class LoanIssueSchema(Schema):
    """Schema for issuing a book copy to a member."""
    class Meta:
        unknown = EXCLUDE

    copy_id = fields.Int(required=True)
    member_id = fields.Int(required=True)
    loan_days = fields.Int(allow_none=True, load_default=None,
                           validate=validate.Range(min=1, max=365))
    due_date = fields.Date(allow_none=True, load_default=None)


class LoanReturnSchema(Schema):
    """Schema for returning a borrowed book copy."""
    class Meta:
        unknown = EXCLUDE

    return_date = fields.Date(allow_none=True, load_default=None)


class LoanSearchSchema(Schema):
    """Query-string filters for loans."""
    class Meta:
        unknown = EXCLUDE

    member_id = fields.Int(load_default=None)
    book_id = fields.Int(load_default=None)
    copy_id = fields.Int(load_default=None)
    status = fields.Str(load_default=None,
                        validate=validate.OneOf(['Active', 'Returned', 'Overdue', 'Voided']))
    overdue_only = fields.Bool(load_default=False)


class LoanSchema(Schema):
    """Full representation — GET responses."""
    class Meta:
        unknown = EXCLUDE

    loan_id = fields.Int(dump_only=True)
    copy_id = fields.Int(dump_only=True)
    book_id = fields.Int(dump_only=True)
    member_id = fields.Int(dump_only=True)
    issued_by_emp_id = fields.Str(dump_only=True)
    loan_date = fields.Date(dump_only=True)
    due_date = fields.Date(dump_only=True)
    return_date = fields.Date(dump_only=True)
    status = fields.Str(dump_only=True)
    legacy_issued_id = fields.Str(dump_only=True)
    source = fields.Str(dump_only=True)
    is_overdue = fields.Bool(dump_only=True)
    days_overdue = fields.Int(dump_only=True)
    book_title = fields.Str(dump_only=True)
    member_name = fields.Str(dump_only=True)
    copy_barcode = fields.Str(dump_only=True)
