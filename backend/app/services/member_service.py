"""
Member service — CRUD business logic.

Safety rules:
  - Duplicate email rejected (nullable-safe: NULL is not duplicate).
  - Members with active loans cannot be deactivated to Suspended/Expired
    without explicit force flag.
  - Members with unpaid fines cannot be hard-deleted.
  - Members with any loan history cannot be hard-deleted.
"""
from __future__ import annotations
from datetime import datetime
from app.extensions import db
from app.models.member import Member
from app.utils.audit import log_action


def serialize(m: Member) -> dict:
    return {
        'member_id': m.member_id,
        'first_name': m.first_name,
        'last_name': m.last_name,
        'full_name': m.full_name,
        'email': m.email,
        'phone': m.phone,
        'address': m.address,
        'membership_type': m.membership_type,
        'join_date': m.join_date.isoformat() if m.join_date else None,
        'expiration_date': (m.expiration_date.isoformat()
                            if m.expiration_date else None),
        'status': m.status,
        'legacy_member_id': m.legacy_member_id,
        'source': m.source,
        'is_eligible_to_borrow': m.is_eligible_to_borrow,
        'created_at': m.created_at.isoformat() if m.created_at else None,
        'updated_at': m.updated_at.isoformat() if m.updated_at else None,
    }


def list_members(filters: dict, page: int, per_page: int):
    """Return filtered, paginated SQLAlchemy query (not yet executed)."""
    q = Member.query
    if filters.get('q'):
        term = f"%{filters['q']}%"
        q = q.filter(
            db.or_(
                Member.first_name.ilike(term),
                Member.last_name.ilike(term),
                Member.email.ilike(term),
            )
        )
    if filters.get('status'):
        q = q.filter(Member.status == filters['status'])
    if filters.get('membership_type'):
        q = q.filter(Member.membership_type == filters['membership_type'])
    if filters.get('source'):
        q = q.filter(Member.source == filters['source'])
    return q.order_by(Member.first_name, Member.last_name)


def get_member(member_id: int) -> Member | None:
    return db.session.get(Member, member_id)


def create_member(data: dict, actor_id: str) -> Member:
    """Create a new member. Raises ValueError on duplicate email."""
    email = data.get('email')
    if email:
        email = email.strip().lower()
        if Member.query.filter_by(email=email).first():
            raise ValueError(f"Email '{email}' already registered.")

    m = Member(
        first_name=data['first_name'].strip(),
        last_name=(data['last_name'].strip() if data.get('last_name') else None),
        email=email,
        phone=data.get('phone'),
        address=data.get('address'),
        membership_type=data.get('membership_type'),
        join_date=data.get('join_date'),
        expiration_date=data.get('expiration_date'),
        status=data.get('status', 'Active'),
        source='synthetic',
        created_at=datetime.utcnow(),
    )
    db.session.add(m)
    db.session.flush()
    log_action('CREATE_MEMBER', 'Member', m.member_id, actor_id,
               {'name': m.full_name})
    db.session.commit()
    return m


def update_member(m: Member, data: dict, actor_id: str) -> Member:
    """Update mutable fields. Raises ValueError on email conflict."""
    if 'email' in data and data['email'] != m.email:
        new_email = data['email'].strip().lower() if data['email'] else None
        if new_email and Member.query.filter(
                Member.email == new_email,
                Member.member_id != m.member_id).first():
            raise ValueError(f"Email '{new_email}' already registered.")
        m.email = new_email

    for field in ('first_name', 'last_name', 'phone', 'address',
                  'membership_type', 'join_date', 'expiration_date', 'status'):
        if field in data:
            val = data[field]
            if isinstance(val, str) and field in ('first_name', 'last_name'):
                val = val.strip() if val else None
            setattr(m, field, val)
    m.updated_at = datetime.utcnow()
    log_action('UPDATE_MEMBER', 'Member', m.member_id, actor_id,
               {'fields': list(data.keys())})
    db.session.commit()
    return m


def deactivate_member(m: Member, actor_id: str,
                       new_status: str = 'Suspended') -> Member:
    """
    Set member status to Suspended or Expired.
    Blocked if member has active loans.
    """
    from app.models.loan import Loan
    from sqlalchemy import select, func
    # Direct SQL count — bypasses SA identity map cache entirely
    active_loans = db.session.execute(
        select(func.count()).select_from(Loan).where(
            Loan.member_id == m.member_id,
            Loan.status.in_(['Active', 'Overdue'])
        )
    ).scalar()
    if active_loans > 0:
        raise ValueError(
            f"Member {m.member_id} has {active_loans} active/overdue loan(s). "
            f"Return all books before deactivating.")
    old = m.status
    m.status = new_status
    m.updated_at = datetime.utcnow()
    log_action('UPDATE_MEMBER', 'Member', m.member_id, actor_id,
               {'status_change': f'{old} → {new_status}'})
    db.session.commit()
    return m


def reactivate_member(m: Member, actor_id: str) -> Member:
    """Set member status back to Active."""
    m.status = 'Active'
    m.updated_at = datetime.utcnow()
    log_action('UPDATE_MEMBER', 'Member', m.member_id, actor_id,
               {'status_change': 'reactivated → Active'})
    db.session.commit()
    return m


def delete_member(m: Member, actor_id: str) -> None:
    """Hard delete only if member has no loan or fine history."""
    from app.models.loan import Loan
    from app.models.fine import Fine
    from sqlalchemy import select, func
    loan_count = db.session.execute(
        select(func.count()).select_from(Loan).where(Loan.member_id == m.member_id)
    ).scalar()
    if loan_count > 0:
        raise ValueError(
            f"Cannot delete member {m.member_id}: "
            f"{loan_count} loan record(s) exist.")
    fine_count = db.session.execute(
        select(func.count()).select_from(Fine).where(Fine.member_id == m.member_id)
    ).scalar()
    if fine_count > 0:
        raise ValueError(
            f"Cannot delete member {m.member_id}: "
            f"{fine_count} fine record(s) exist.")
    log_action('DELETE_MEMBER', 'Member', m.member_id, actor_id,
               {'name': m.full_name})
    db.session.delete(m)
    db.session.commit()
