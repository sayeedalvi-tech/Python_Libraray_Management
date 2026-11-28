"""Marshmallow schemas for Fines and Fine Payments."""
from marshmallow import Schema, fields, validate, EXCLUDE
from .validation import validate_positive_amount


class FineCreateSchema(Schema):
    """Schema for manual fine creation."""
    class Meta:
        unknown = EXCLUDE

    loan_id = fields.Int(required=True)
    member_id = fields.Int(allow_none=True, load_default=None)
    fine_amount = fields.Decimal(required=True, places=2, as_string=True,
                                 validate=validate_positive_amount)
    issue_date = fields.Date(allow_none=True, load_default=None)


class FineUpdateSchema(Schema):
    """Schema for fine adjustment."""
    class Meta:
        unknown = EXCLUDE

    fine_amount = fields.Decimal(allow_none=True, places=2, as_string=True,
                                 validate=validate_positive_amount)
    status = fields.Str(allow_none=True,
                        validate=validate.OneOf(['Pending', 'Partially Paid', 'Paid', 'Waived']))


class FineWaiveSchema(Schema):
    """Schema for waiving a fine."""
    class Meta:
        unknown = EXCLUDE

    reason = fields.Str(load_default='Waived by staff',
                        validate=validate.Length(max=255))


class FinePaymentCreateSchema(Schema):
    """Schema for recording a payment against a fine."""
    class Meta:
        unknown = EXCLUDE

    amount_paid = fields.Decimal(required=True, places=2, as_string=True,
                                 validate=validate_positive_amount)
    payment_method = fields.Str(required=True,
                                validate=validate.OneOf(['Cash', 'Credit Card', 'Debit Card', 'Online']))
    payment_date = fields.Date(allow_none=True, load_default=None)


class PaymentVoidSchema(Schema):
    """Schema for voiding a payment."""
    class Meta:
        unknown = EXCLUDE

    reason = fields.Str(required=True, validate=validate.Length(min=3, max=255))


class FinePaymentSchema(Schema):
    """Full representation of a FinePayment."""
    class Meta:
        unknown = EXCLUDE

    payment_id = fields.Int(dump_only=True)
    fine_id = fields.Int(dump_only=True)
    payment_date = fields.Date(dump_only=True)
    amount_paid = fields.Decimal(dump_only=True, as_string=True)
    payment_method = fields.Str(dump_only=True)
    is_voided = fields.Bool(dump_only=True)
    voided_at = fields.DateTime(dump_only=True)
    voided_by_emp_id = fields.Str(dump_only=True)
    void_reason = fields.Str(dump_only=True)
    collected_by_emp_id = fields.Str(dump_only=True)
    created_at = fields.DateTime(dump_only=True)


class FineSearchSchema(Schema):
    """Query-string filters for fines."""
    class Meta:
        unknown = EXCLUDE

    member_id = fields.Int(load_default=None)
    loan_id = fields.Int(load_default=None)
    status = fields.Str(load_default=None,
                        validate=validate.OneOf(['Pending', 'Partially Paid', 'Paid', 'Waived']))


class FineSchema(Schema):
    """Full representation of a Fine."""
    class Meta:
        unknown = EXCLUDE

    fine_id = fields.Int(dump_only=True)
    loan_id = fields.Int(dump_only=True)
    member_id = fields.Int(dump_only=True)
    fine_amount = fields.Decimal(dump_only=True, as_string=True)
    status = fields.Str(dump_only=True)
    issue_date = fields.Date(dump_only=True)
    amount_paid = fields.Decimal(dump_only=True, as_string=True)
    outstanding_amount = fields.Decimal(dump_only=True, as_string=True)
    is_fully_paid = fields.Bool(dump_only=True)
