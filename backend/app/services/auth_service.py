"""
Authentication service.

Business rules:
  - Only Active employees can log in.
  - Employees with placeholder / forced-reset passwords must change them first.
  - Token revocation uses an in-process blocklist (sufficient for single-instance
    deployment; swap for Redis in production).
  - Password hashes use bcrypt — never exposed through any API path.
"""
from __future__ import annotations
import bcrypt
from app.models.employee import Employee

# ── In-process token blocklist ────────────────────────────────────────────
# Maps jti → revoked_at (UTC ISO string)
_token_blocklist: dict[str, str] = {}


def verify_password(plain: str, hashed: str) -> bool:
    """Constant-time bcrypt comparison. Returns True if plain matches hash."""
    try:
        return bcrypt.checkpw(plain.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        return False


def hash_password(plain: str) -> str:
    """Hash a plaintext password with bcrypt (12 rounds)."""
    return bcrypt.hashpw(plain.encode('utf-8'), bcrypt.gensalt(rounds=12)).decode('utf-8')


def authenticate(username: str, password: str) -> Employee | None:
    """
    Validate credentials and return the Employee if successful.

    Returns None on bad credentials. Raises PermissionError when the
    account exists and credentials are valid but login is blocked
    (inactive status or must_change_password flag).
    """
    emp = Employee.query.filter_by(username=username).first()
    if emp is None:
        return None
    if not verify_password(password, emp.password_hash):
        return None
    # Credentials are correct — now check account state
    if emp.status != 'Active':
        raise PermissionError('Account is not active.')
    if emp.must_change_password:
        raise PermissionError('Password reset required before login.')
    return emp


def revoke_token(jti: str) -> None:
    """Add a JWT ID to the blocklist."""
    from datetime import datetime
    _token_blocklist[jti] = datetime.utcnow().isoformat()


def is_token_revoked(jti: str) -> bool:
    """Return True if the token has been revoked."""
    return jti in _token_blocklist


def build_jwt_identity(emp: Employee) -> str:
    """JWT subject: emp_id string. Role/username go in additional claims."""
    return emp.emp_id


def build_jwt_claims(emp: Employee) -> dict:
    """Additional claims used for role authorization."""
    return {
        'role': emp.role,
        'username': emp.username,
    }
