"""Marshmallow schemas for Book."""
from marshmallow import Schema, fields, validate, EXCLUDE
from .validation import validate_isbn, validate_year, validate_not_blank, \
    validate_positive_amount


class BookSchema(Schema):
    """Full representation — GET responses."""
    class Meta:
        unknown = EXCLUDE

    book_id = fields.Int(dump_only=True)
    isbn = fields.Str(dump_only=True)
    title = fields.Str(dump_only=True)
    author = fields.Str(dump_only=True)
    publisher = fields.Str(dump_only=True)
    publication_year = fields.Int(dump_only=True)
    category_id = fields.Int(dump_only=True)
    total_copies = fields.Int(dump_only=True)
    available_copies = fields.Int(dump_only=True)
    location_rack = fields.Str(dump_only=True)
    rental_price = fields.Decimal(dump_only=True, as_string=True)
    source = fields.Str(dump_only=True)
    category_name = fields.Str(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class BookCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    isbn = fields.Str(required=True, validate=validate_isbn)
    title = fields.Str(required=True,
                       validate=[validate.Length(min=1, max=200),
                                 validate_not_blank])
    author = fields.Str(required=True,
                         validate=[validate.Length(min=1, max=100),
                                   validate_not_blank])
    publisher = fields.Str(allow_none=True, load_default=None,
                            validate=validate.Length(max=100))
    publication_year = fields.Int(allow_none=True, load_default=None,
                                   validate=validate_year)
    category_id = fields.Int(required=True)
    location_rack = fields.Str(allow_none=True, load_default=None,
                                validate=validate.Length(max=20))
    rental_price = fields.Decimal(allow_none=True, load_default=None,
                                   places=2,
                                   validate=validate_positive_amount)
    total_copies = fields.Int(load_default=1, validate=validate.Range(min=1, max=1000))
    # Initial copy barcodes auto-generated if not supplied


class BookUpdateSchema(Schema):
    """PATCH — every field optional; ISBN itself is immutable after creation."""
    class Meta:
        unknown = EXCLUDE

    title = fields.Str(validate=[validate.Length(min=1, max=200),
                                 validate_not_blank])
    author = fields.Str(validate=[validate.Length(min=1, max=100),
                                 validate_not_blank])
    publisher = fields.Str(allow_none=True)
    publication_year = fields.Int(allow_none=True, validate=validate_year)
    category_id = fields.Int()
    location_rack = fields.Str(allow_none=True, validate=validate.Length(max=20))
    rental_price = fields.Decimal(allow_none=True, places=2,
                                   validate=validate_positive_amount)


class BookSearchSchema(Schema):
    """Query-string filters."""
    class Meta:
        unknown = EXCLUDE

    q = fields.Str(load_default=None)               # free text on title/author
    category_id = fields.Int(load_default=None)
    author = fields.Str(load_default=None)
    available_only = fields.Bool(load_default=False)
    source = fields.Str(load_default=None,
                        validate=validate.OneOf(['A', 'B', 'synthetic']))
