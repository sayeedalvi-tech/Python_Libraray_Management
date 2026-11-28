"""Marshmallow schemas for Member."""
from marshmallow import Schema, fields, validate, EXCLUDE
from .validation import validate_not_blank, validate_email, validate_phone


MEMBERSHIP_TYPES = ['Student', 'Standard', 'Senior', 'Premium']
MEMBER_STATUSES = ['Active', 'Expired', 'Suspended']


class MemberSchema(Schema):
    """Full representation — GET responses."""
    class Meta:
        unknown = EXCLUDE

    member_id = fields.Int(dump_only=True)
    first_name = fields.Str(dump_only=True)
    last_name = fields.Str(dump_only=True)
    full_name = fields.Str(dump_only=True)
    email = fields.Str(dump_only=True)
    phone = fields.Str(dump_only=True)
    address = fields.Str(dump_only=True)
    membership_type = fields.Str(dump_only=True)
    join_date = fields.Date(dump_only=True)
    expiration_date = fields.Date(dump_only=True)
    status = fields.Str(dump_only=True)
    legacy_member_id = fields.Str(dump_only=True)
    source = fields.Str(dump_only=True)
    is_eligible_to_borrow = fields.Bool(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class MemberCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    first_name = fields.Str(required=True,
                             validate=[validate.Length(min=1, max=50),
                                       validate_not_blank])
    last_name = fields.Str(allow_none=True, load_default=None,
                           validate=validate.Length(max=50))
    email = fields.Str(allow_none=True, load_default=None,
                       validate=[validate.Length(max=120), validate_email])
    phone = fields.Str(allow_none=True, load_default=None,
                       validate=validate_phone)
    address = fields.Str(allow_none=True, load_default=None,
                          validate=validate.Length(max=200))
    membership_type = fields.Str(allow_none=True, load_default=None,
                                  validate=validate.OneOf(MEMBERSHIP_TYPES))
    join_date = fields.Date(allow_none=True, load_default=None)
    expiration_date = fields.Date(allow_none=True, load_default=None)
    status = fields.Str(load_default='Active',
                        validate=validate.OneOf(MEMBER_STATUSES))


class MemberUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    first_name = fields.Str(validate=[validate.Length(min=1, max=50),
                                      validate_not_blank])
    last_name = fields.Str(allow_none=True)
    email = fields.Str(allow_none=True,
                       validate=[validate.Length(max=120), validate_email])
    phone = fields.Str(allow_none=True, validate=validate_phone)
    address = fields.Str(allow_none=True, validate=validate.Length(max=200))
    membership_type = fields.Str(allow_none=True,
                                  validate=validate.OneOf(MEMBERSHIP_TYPES))
    join_date = fields.Date(allow_none=True)
    expiration_date = fields.Date(allow_none=True)
    status = fields.Str(validate=validate.OneOf(MEMBER_STATUSES))


class MemberSearchSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    q = fields.Str(load_default=None)       # free text on name/email
    status = fields.Str(load_default=None,
                        validate=validate.OneOf(MEMBER_STATUSES))
    membership_type = fields.Str(load_default=None,
                                  validate=validate.OneOf(MEMBERSHIP_TYPES))
    source = fields.Str(load_default=None)
