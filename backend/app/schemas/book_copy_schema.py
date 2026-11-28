"""Marshmallow schemas for BookCopy."""
from marshmallow import Schema, fields, validate, EXCLUDE


COPY_STATUSES = ['available', 'on_loan', 'retired', 'lost', 'repair']


class BookCopySchema(Schema):
    class Meta:
        unknown = EXCLUDE

    copy_id = fields.Int(dump_only=True)
    book_id = fields.Int(dump_only=True)
    barcode = fields.Str(dump_only=True)
    status = fields.Str(dump_only=True)
    is_synthetic = fields.Bool(dump_only=True)
    acquired_at = fields.DateTime(dump_only=True, allow_none=True)
    retired_at = fields.DateTime(dump_only=True, allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    book_title = fields.Str(dump_only=True)


class BookCopyCreateSchema(Schema):
    """Add one or more copies to an existing book."""
    class Meta:
        unknown = EXCLUDE

    barcode = fields.Str(allow_none=True, load_default=None,
                         validate=validate.Length(min=1, max=30))
    # quantity: how many copies to create (defaults to 1)
    quantity = fields.Int(load_default=1, validate=validate.Range(min=1, max=100))


class BookCopyUpdateSchema(Schema):
    """Update status of an individual copy."""
    class Meta:
        unknown = EXCLUDE

    status = fields.Str(required=True,
                        validate=validate.OneOf(COPY_STATUSES))
    barcode = fields.Str(validate=validate.Length(min=1, max=30))
