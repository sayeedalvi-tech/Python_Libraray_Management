"""
Marshmallow schemas for Employee.

CRITICAL: `password_hash` is NEVER dumped. Input password is
hash-only-on-load, and never round-tripped.
"""
from marshmallow import Schema, fields, validate, EXCLUDE, post_load
from .validation import validate_not_blank, validate_email


ROLES = ['admin', 'librarian']
POSITIONS = ['Clerk', 'Assistant', 'Librarian', 'Manager', 'Administrator']


class EmployeeSchema(Schema):
    """Public representation — password_hash intentionally absent."""
    class Meta:
        unknown = EXCLUDE

    emp_id = fields.Str(dump_only=True)
    emp_name = fields.Str(dump_only=True)
    position = fields.Str(dump_only=True)
    role = fields.Str(dump_only=True)
    salary = fields.Decimal(dump_only=True, as_string=True)
    branch_id = fields.Str(dump_only=True)
    username = fields.Str(dump_only=True)
    email = fields.Str(dump_only=True)
    status = fields.Str(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    must_change_password = fields.Bool(dump_only=True)


class EmployeeCreateSchema(Schema):
    """Admin-only employee creation."""
    class Meta:
        unknown = EXCLUDE

    emp_name = fields.Str(required=True,
                          validate=[validate.Length(min=1, max=100),
                                    validate_not_blank])
    position = fields.Str(required=True,
                          validate=validate.OneOf(POSITIONS))
    role = fields.Str(load_default='librarian',
                      validate=validate.OneOf(ROLES))
    salary = fields.Decimal(allow_none=True, load_default=None, places=2)
    branch_id = fields.Str(required=True,
                           validate=validate.Length(min=1, max=10))
    username = fields.Str(required=True,
                          validate=[validate.Length(min=3, max=50),
                                    validate.Regexp(r'^[a-z0-9_.]+$',
                                        error='Username must be lowercase alphanumeric with . or _')])
    email = fields.Str(required=True,
                       validate=[validate.Length(max=120), validate_email])
    password = fields.Str(required=True,
                          validate=validate.Length(min=10, max=200),
                          load_only=True)


class EmployeeUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    emp_name = fields.Str(validate=[validate.Length(min=1, max=100),
                                     validate_not_blank])
    position = fields.Str(validate=validate.OneOf(POSITIONS))
    salary = fields.Decimal(allow_none=True, places=2)
    branch_id = fields.Str(validate=validate.Length(min=1, max=10))
    email = fields.Str(allow_none=True,
                       validate=[validate.Length(max=120), validate_email])
    status = fields.Str(validate=validate.OneOf(['Active', 'Inactive', 'Suspended']))
    # Role change is handled by a dedicated admin-only endpoint


class PasswordChangeSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    current_password = fields.Str(required=True, load_only=True)
    new_password = fields.Str(required=True, load_only=True,
                               validate=validate.Length(min=10, max=200))


class RoleUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    role = fields.Str(required=True, validate=validate.OneOf(ROLES))
