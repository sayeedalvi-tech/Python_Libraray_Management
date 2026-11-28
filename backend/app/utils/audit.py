"""
Audit log helper — single point of entry for writing audit records.

Always call within an active transaction. The caller is responsible for
committing — this function only adds the AuditLog to the session.
"""
from __future__ import annotations
import json
from datetime import datetime
from flask import request
from app.extensions import db
from app.models.audit_log import AuditLog


def log_action(
    action: str,
    entity_type: str,
    entity_id: str | int | None,
    emp_id: str | None = None,
    details: dict | None = None,
) -> AuditLog:
    """
    Create an AuditLog entry and add it to the current session.

    Args:
        action:      Action verb (e.g. 'CREATE_BOOK', 'UPDATE_MEMBER').
        entity_type: Affected entity type ('Book', 'Member', etc.).
        entity_id:   PK of the affected record (coerced to string).
        emp_id:      Acting employee ID (None for system actions).
        details:     Optional dict of extra context (serialized to JSON).
    """
    ip = None
    try:
        ip = request.remote_addr
    except RuntimeError:
        pass  # outside request context (e.g. background job)

    entry = AuditLog(
        emp_id=emp_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        timestamp=datetime.utcnow(),
        ip_address=ip,
        details=json.dumps(details) if details else None,
    )
    db.session.add(entry)
    return entry
