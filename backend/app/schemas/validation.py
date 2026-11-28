"""
Reusable custom Marshmallow validators / fields.
"""
from marshmallow import ValidationError


def validate_iso_date(value: str) -> None:
    """Ensure a string parses as ISO date (YYYY-MM-DD)."""
    from datetime import date
    try:
        date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValidationError(f"'{value}' is not a valid ISO date (YYYY-MM-DD).")


def validate_not_blank(value: str) -> None:
    if value is None or not str(value).strip():
        raise ValidationError("Field must not be blank.")


def validate_email(value: str) -> None:
    import re
    if value and not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', value):
        raise ValidationError(f"'{value}' is not a valid email address.")


def validate_phone(value: str) -> None:
    """Phone: digits, spaces, +, -, parentheses; 7-20 chars."""
    import re
    if value and not re.match(r'^[0-9+()\-\s]{7,20}$', value):
        raise ValidationError(f"'{value}' is not a valid phone number.")


def validate_isbn(value: str) -> None:
    """
    Validate ISBN format.
    Accepts ISBN-10, ISBN-13 (with or without hyphens/spaces),
    AND custom project-format ISBNs like '978-CRUD-0001'.
    """
    if not value or not str(value).strip():
        raise ValidationError("ISBN must not be empty.")
    # Strip hyphens and spaces for digit-only check
    cleaned = value.replace('-', '').replace(' ', '')
    # Accept standard ISBN-10 (9 digits + check digit) or ISBN-13 (13 digits)
    import re
    if re.match(r'^[0-9]{9}[0-9Xx]$', cleaned):
        return  # valid ISBN-10
    if re.match(r'^[0-9]{13}$', cleaned):
        return  # valid ISBN-13
    # Accept project format: 978-XXXX... (custom project formats start with 978-)
    if re.match(r'^978-[A-Za-z0-9\-]{3,16}$', value.strip()):
        return
    raise ValidationError(
        f"'{value}' is not a valid ISBN. "
        "Use ISBN-10, ISBN-13, or a custom identifier starting with 978-."
    )


def validate_year(value) -> None:
    """Publication year: plausible range."""
    from datetime import date
    if value is None:
        return
    try:
        year = int(value)
    except (ValueError, TypeError):
        raise ValidationError("publication_year must be an integer.")
    if not (1400 <= year <= date.today().year + 1):
        raise ValidationError(
            f"publication_year {year} outside plausible range "
            f"(1400-{date.today().year + 1}).")


def validate_positive_int(value) -> None:
    if value is None:
        return
    try:
        v = int(value)
    except (ValueError, TypeError):
        raise ValidationError("Value must be an integer.")
    if v < 0:
        raise ValidationError("Value must be >= 0.")


def validate_positive_amount(value) -> None:
    if value is None:
        return
    try:
        v = float(value)
    except (ValueError, TypeError):
        raise ValidationError("Value must be a number.")
    if v < 0:
        raise ValidationError("Monetary value must be >= 0.")
