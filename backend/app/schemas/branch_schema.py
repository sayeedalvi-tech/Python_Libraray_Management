"""Marshmallow schemas for Branch."""
from marshmallow import Schema, fields, validate, EXCLUDE
from .validation import validate_not_blank


class BranchSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    branch_id = fields.Str(dump_only=True)
    manager_id = fields.Str(allow_none=True, load_default=None,
                             validate=validate.Length(max=10))
    branch_address = fields.Str(required=True,
                                 validate=[validate.Length(min=1, max=200),
                                           validate_not_blank])
    contact_no = fields.Str(required=True,
                             validate=[validate.Length(min=1, max=20),
                                       validate_not_blank])
    # read-only nested info returned on GET
    manager_name = fields.Str(dump_only=True)
    employee_count = fields.Int(dump_only=True)


class BranchCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    branch_id = fields.Str(required=True, validate=validate.Length(min=1, max=10))
    manager_id = fields.Str(allow_none=True, load_default=None)
    branch_address = fields.Str(required=True,
                                 validate=[validate.Length(min=1, max=200),
                                           validate_not_blank])
    contact_no = fields.Str(required=True,
                             validate=[validate.Length(min=1, max=20),
                                       validate_not_blank])


class BranchUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    manager_id = fields.Str(allow_none=True)
    branch_address = fields.Str(validate=[validate.Length(min=1, max=200),
                                          validate_not_blank])
    contact_no = fields.Str(validate=[validate.Length(min=1, max=20),
                                      validate_not_blank])
