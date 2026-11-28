"""Marshmallow schemas for Category."""
from marshmallow import Schema, fields, validate, EXCLUDE
from .validation import validate_not_blank


class CategorySchema(Schema):
    """Full representation — used for GET responses."""
    class Meta:
        unknown = EXCLUDE

    category_id = fields.Int(dump_only=True)
    name = fields.Str(required=True,
                      validate=[validate.Length(min=1, max=100), validate_not_blank])
    description = fields.Str(allow_none=True, load_default=None,
                              validate=validate.Length(max=500))
    section_code = fields.Str(required=True,
                               validate=[validate.Length(min=1, max=10),
                                         validate_not_blank])


class CategoryUpdateSchema(Schema):
    """PATCH — all fields optional."""
    class Meta:
        unknown = EXCLUDE

    name = fields.Str(validate=[validate.Length(min=1, max=100), validate_not_blank])
    description = fields.Str(allow_none=True, validate=validate.Length(max=500))
    section_code = fields.Str(validate=[validate.Length(min=1, max=10),
                                         validate_not_blank])
