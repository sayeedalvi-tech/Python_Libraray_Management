"""
Circulation / Loan Service — borrowing and returning workflows.

Business rules (Phase 4):
  - Issue books using available individual book copies (tracked by copy_id).
  - Validate member status: must be Active and not expired.
  - Validate copy availability: must be 'available'.
  - Default loan duration is 14 days (configurable via DEFAULT_LOAN_DAYS).
  - Concurrency safety: row-level locking on BookCopy and Loan (SELECT FOR UPDATE).
  - Return functionality calculates overdue days and assesses fines ONLY if
    FINE_PER_DAY is configured.
  - Prevent duplicate returns and voided loan returns.
  - All operations wrapped in database transactions with comprehensive audit logging.
"""
from __future__ import annotations
from datetime import date, timedelta
from decimal import Decimal
from flask import current_app

from app.extensions import db
from app.models.loan import Loan
from app.models.book_copy import BookCopy
from app.models.book import Book
from app.models.member import Member
from app.models.fine import Fine
from app.utils.audit import log_action


def serialize_loan(loan: Loan) -> dict:
    """Serialize a Loan model into a JSON-compatible dictionary."""
    return {
        'loan_id': loan.loan_id,
        'copy_id': loan.copy_id,
        'book_id': loan.book_id,
        'member_id': loan.member_id,
        'issued_by_emp_id': loan.issued_by_emp_id,
        'loan_date': loan.loan_date.isoformat() if loan.loan_date else None,
        'due_date': loan.due_date.isoformat() if loan.due_date else None,
        'return_date': loan.return_date.isoformat() if loan.return_date else None,
        'status': loan.status,
        'legacy_issued_id': loan.legacy_issued_id,
        'source': loan.source,
        'is_overdue': loan.is_overdue,
        'days_overdue': loan.days_overdue,
        'book_title': loan.book.title if loan.book else None,
        'member_name': loan.member.full_name if loan.member else None,
        'copy_barcode': loan.copy.barcode if loan.copy else None,
    }


def get_loan(loan_id: int) -> Loan | None:
    """Retrieve a loan by primary key."""
    return db.session.get(Loan, loan_id)


def list_loans(filters: dict, page: int, per_page: int):
    """Return a filtered SQLAlchemy query for loans."""
    q = Loan.query

    if filters.get('member_id'):
        q = q.filter(Loan.member_id == filters['member_id'])
    if filters.get('book_id'):
        q = q.filter(Loan.book_id == filters['book_id'])
    if filters.get('copy_id'):
        q = q.filter(Loan.copy_id == filters['copy_id'])
    if filters.get('status'):
        q = q.filter(Loan.status == filters['status'])
    if filters.get('overdue_only'):
        today = date.today()
        q = q.filter(
            Loan.status.in_(['Active', 'Overdue']),
            Loan.due_date < today
        )

    return q.order_by(Loan.loan_date.desc(), Loan.loan_id.desc())


def issue_book(data: dict, actor_id: str) -> Loan:
    """
    Issue an individual book copy to a member.

    Validates:
      - Member exists and is eligible to borrow (Active status, unexpired).
      - Copy exists and is in 'available' status.
      - Uses SELECT ... FOR UPDATE to prevent race conditions on copy checkout.

    Updates:
      - Copy status -> 'on_loan'
      - Book availability count
      - Loan record created
      - Audit log recorded
    """
    copy_id = data['copy_id']
    member_id = data['member_id']
    loan_date = data.get('loan_date') or date.today()

    # 1. Validate Member
    member = db.session.get(Member, member_id)
    if not member:
        raise KeyError(f"Member with ID {member_id} not found.")

    if member.status != 'Active':
        raise ValueError(
            f"Member {member_id} status is '{member.status}'. Only Active members can borrow books."
        )

    if member.expiration_date and date.today() > member.expiration_date:
        raise ValueError(
            f"Member {member_id} membership expired on {member.expiration_date}."
        )

    # 2. Lock and Validate Book Copy (concurrency prevention)
    copy = BookCopy.query.filter_by(copy_id=copy_id).with_for_update().first()
    if not copy:
        raise KeyError(f"Book copy with ID {copy_id} not found.")

    if copy.status != 'available':
        raise ValueError(
            f"Book copy {copy_id} (barcode {copy.barcode}) is currently '{copy.status}', not available."
        )

    # 3. Calculate Due Date
    if data.get('due_date'):
        due_date = data['due_date']
    elif data.get('loan_days'):
        due_date = loan_date + timedelta(days=data['loan_days'])
    else:
        duration = current_app.config.get('DEFAULT_LOAN_DAYS', 14)
        due_date = loan_date + timedelta(days=duration)

    if due_date <= loan_date:
        raise ValueError("Due date must be after loan date.")

    # 4. Perform atomic updates
    try:
        copy.status = 'on_loan'

        loan = Loan(
            copy_id=copy.copy_id,
            book_id=copy.book_id,
            member_id=member.member_id,
            issued_by_emp_id=actor_id,
            loan_date=loan_date,
            due_date=due_date,
            status='Active',
            source='synthetic',
        )
        db.session.add(loan)
        db.session.flush()

        # Recalculate book-level copies
        if copy.book:
            copy.book.recalculate_availability()

        log_action(
            action='ISSUE_LOAN',
            entity_type='Loan',
            entity_id=loan.loan_id,
            emp_id=actor_id,
            details={
                'copy_id': copy.copy_id,
                'barcode': copy.barcode,
                'book_id': copy.book_id,
                'member_id': member.member_id,
                'loan_date': loan_date.isoformat(),
                'due_date': due_date.isoformat(),
            }
        )
        db.session.commit()
        return loan
    except Exception:
        db.session.rollback()
        raise


def return_book(loan_id: int, actor_id: str, return_date: date | None = None) -> tuple[Loan, Fine | None]:
    """
    Return a borrowed book copy.

    Validates:
      - Loan exists.
      - Loan is not already Returned or Voided (prevents duplicate returns).

    Updates:
      - Loan return_date and status ('Returned').
      - Copy status -> 'available'.
      - Book availability count.
      - If overdue and FINE_PER_DAY is configured, creates a Fine record.
      - Audit logs for return (and fine assessment if applicable).
    """
    loan = Loan.query.filter_by(loan_id=loan_id).with_for_update().first()
    if not loan:
        raise KeyError(f"Loan with ID {loan_id} not found.")

    if loan.status == 'Returned':
        raise ValueError(
            f"Loan {loan_id} has already been returned on {loan.return_date}."
        )
    if loan.status == 'Voided':
        raise ValueError(f"Loan {loan_id} has been voided and cannot be returned.")

    ret_date = return_date or date.today()
    if ret_date < loan.loan_date:
        raise ValueError("Return date cannot be earlier than loan date.")

    try:
        loan.return_date = ret_date
        loan.status = 'Returned'

        # Release copy
        if loan.copy_id:
            copy = BookCopy.query.filter_by(copy_id=loan.copy_id).with_for_update().first()
            if copy:
                copy.status = 'available'
        if loan.book:
            loan.book.recalculate_availability()

        # Calculate overdue and fine
        overdue_days = (ret_date - loan.due_date).days if ret_date > loan.due_date else 0
        fine_record = None

        fine_per_day = current_app.config.get('FINE_PER_DAY')
        # Requirement 6: Calculate fines using configurable FINE_PER_DAY.
        # Do not invent a default rate or assess fines when it is unset.
        if overdue_days > 0 and fine_per_day is not None:
            rate = Decimal(str(fine_per_day))
            if rate > 0:
                fine_amount = Decimal(str(overdue_days)) * rate
                fine_record = Fine(
                    loan_id=loan.loan_id,
                    member_id=loan.member_id,
                    fine_amount=fine_amount,
                    status='Pending',
                    issue_date=ret_date,
                )
                db.session.add(fine_record)
                db.session.flush()

                log_action(
                    action='ASSESS_FINE',
                    entity_type='Fine',
                    entity_id=fine_record.fine_id,
                    emp_id=actor_id,
                    details={
                        'loan_id': loan.loan_id,
                        'member_id': loan.member_id,
                        'overdue_days': overdue_days,
                        'rate_per_day': float(rate),
                        'fine_amount': float(fine_amount),
                    }
                )

        log_action(
            action='RETURN_BOOK',
            entity_type='Loan',
            entity_id=loan.loan_id,
            emp_id=actor_id,
            details={
                'return_date': ret_date.isoformat(),
                'overdue_days': overdue_days,
                'fine_assessed': fine_record.fine_id if fine_record else None,
            }
        )

        db.session.commit()
        return loan, fine_record
    except Exception:
        db.session.rollback()
        raise
