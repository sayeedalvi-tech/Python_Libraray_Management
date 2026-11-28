"""
Fine & Financial Service — overdue penalties, adjustments, and payment processing.

Business rules (Phase 4):
  - Fines assessed dynamically based on overdue days and FINE_PER_DAY.
  - amount_paid computed dynamically from SUM(fine_payments.amount_paid) excluding voided.
  - outstanding_amount computed dynamically (fine_amount - amount_paid).
  - Overpayment prevention: payment amount must not exceed current outstanding balance.
  - Fine adjustment: cannot reduce fine_amount below already paid amount.
  - Fine voiding / waiving: mark status as 'Waived'.
  - Void payment: marks is_voided=True and re-syncs fine status.
  - Transactions & concurrency safety: SELECT FOR UPDATE on Fine and FinePayment.
  - Comprehensive audit logging for all mutations.
"""
from __future__ import annotations
from datetime import datetime, date
from decimal import Decimal
from app.extensions import db
from app.models.fine import Fine
from app.models.fine_payment import FinePayment
from app.models.loan import Loan
from app.models.member import Member
from app.utils.audit import log_action


def serialize_fine(fine: Fine) -> dict:
    """Serialize a Fine model into a JSON-compatible dictionary."""
    return {
        'fine_id': fine.fine_id,
        'loan_id': fine.loan_id,
        'member_id': fine.member_id,
        'fine_amount': str(fine.fine_amount),
        'status': fine.status,
        'issue_date': fine.issue_date.isoformat() if fine.issue_date else None,
        'amount_paid': f"{fine.amount_paid:.2f}",
        'outstanding_amount': f"{fine.outstanding_amount:.2f}",
        'is_fully_paid': fine.is_fully_paid,
        'member_name': fine.member.full_name if fine.member else None,
    }


def serialize_payment(p: FinePayment) -> dict:
    """Serialize a FinePayment model into a JSON-compatible dictionary."""
    return {
        'payment_id': p.payment_id,
        'fine_id': p.fine_id,
        'payment_date': p.payment_date.isoformat() if p.payment_date else None,
        'amount_paid': str(p.amount_paid),
        'payment_method': p.payment_method,
        'is_voided': p.is_voided,
        'voided_at': p.voided_at.isoformat() if p.voided_at else None,
        'voided_by_emp_id': p.voided_by_emp_id,
        'void_reason': p.void_reason,
        'collected_by_emp_id': p.collected_by_emp_id,
        'created_at': p.created_at.isoformat() if p.created_at else None,
    }


def get_fine(fine_id: int) -> Fine | None:
    """Retrieve fine by primary key."""
    return db.session.get(Fine, fine_id)


def list_fines(filters: dict, page: int, per_page: int):
    """Return filtered query for fines."""
    q = Fine.query

    if filters.get('member_id'):
        q = q.filter(Fine.member_id == filters['member_id'])
    if filters.get('loan_id'):
        q = q.filter(Fine.loan_id == filters['loan_id'])
    if filters.get('status'):
        q = q.filter(Fine.status == filters['status'])

    return q.order_by(Fine.issue_date.desc(), Fine.fine_id.desc())


def create_fine(data: dict, actor_id: str) -> Fine:
    """
    Manually assess or create a fine.
    """
    loan_id = data['loan_id']
    loan = db.session.get(Loan, loan_id)
    if not loan:
        raise KeyError(f"Loan {loan_id} not found.")

    member_id = data.get('member_id') or loan.member_id
    fine_amount = Decimal(str(data['fine_amount']))
    if fine_amount <= 0:
        raise ValueError("Fine amount must be greater than zero.")

    issue_date = data.get('issue_date') or date.today()

    try:
        fine = Fine(
            loan_id=loan.loan_id,
            member_id=member_id,
            fine_amount=fine_amount,
            status='Pending',
            issue_date=issue_date,
        )
        db.session.add(fine)
        db.session.flush()

        log_action(
            action='CREATE_FINE',
            entity_type='Fine',
            entity_id=fine.fine_id,
            emp_id=actor_id,
            details={
                'loan_id': loan.loan_id,
                'member_id': member_id,
                'fine_amount': float(fine_amount),
            }
        )
        db.session.commit()
        return fine
    except Exception:
        db.session.rollback()
        raise


def update_fine(fine_id: int, data: dict, actor_id: str) -> Fine:
    """
    Adjust fine amount or status.
    Cannot adjust fine_amount below what has already been paid.
    """
    fine = Fine.query.filter_by(fine_id=fine_id).with_for_update().first()
    if not fine:
        raise KeyError(f"Fine {fine_id} not found.")

    try:
        changes = {}
        if 'fine_amount' in data and data['fine_amount'] is not None:
            new_amount = Decimal(str(data['fine_amount']))
            already_paid = Decimal(str(fine.amount_paid))
            if new_amount < already_paid:
                raise ValueError(
                    f"Adjusted fine amount ({new_amount}) cannot be less than already paid amount ({already_paid})."
                )
            changes['fine_amount'] = (float(fine.fine_amount), float(new_amount))
            fine.fine_amount = new_amount
            fine.sync_status()

        if 'status' in data and data['status']:
            old_status = fine.status
            new_status = data['status']
            changes['status'] = (old_status, new_status)
            fine.status = new_status

        log_action(
            action='UPDATE_FINE',
            entity_type='Fine',
            entity_id=fine.fine_id,
            emp_id=actor_id,
            details=changes
        )
        db.session.commit()
        return fine
    except Exception:
        db.session.rollback()
        raise


def waive_fine(fine_id: int, actor_id: str, reason: str = 'Waived by staff') -> Fine:
    """
    Waive/void an unpaid or partially paid fine.
    """
    fine = Fine.query.filter_by(fine_id=fine_id).with_for_update().first()
    if not fine:
        raise KeyError(f"Fine {fine_id} not found.")

    if fine.status == 'Paid':
        raise ValueError("Cannot waive a fine that has already been fully paid.")
    if fine.status == 'Waived':
        raise ValueError("Fine is already waived.")

    try:
        old_status = fine.status
        fine.status = 'Waived'

        log_action(
            action='WAIVE_FINE',
            entity_type='Fine',
            entity_id=fine.fine_id,
            emp_id=actor_id,
            details={
                'previous_status': old_status,
                'reason': reason,
                'outstanding_waived': float(fine.outstanding_amount),
            }
        )
        db.session.commit()
        return fine
    except Exception:
        db.session.rollback()
        raise


def record_payment(fine_id: int, data: dict, actor_id: str) -> FinePayment:
    """
    Record a full or partial payment against a fine.

    Validates:
      - Fine exists and is open ('Pending' or 'Partially Paid').
      - Payment amount > 0.
      - Payment amount does not exceed outstanding balance (prevents overpayment).

    Updates:
      - Records FinePayment row.
      - Updates fine status (to 'Partially Paid' or 'Paid').
      - Writes audit log.
    """
    fine = Fine.query.filter_by(fine_id=fine_id).with_for_update().first()
    if not fine:
        raise KeyError(f"Fine {fine_id} not found.")

    if fine.status == 'Paid':
        raise ValueError(f"Fine {fine_id} is already fully paid.")
    if fine.status == 'Waived':
        raise ValueError(f"Fine {fine_id} has been waived. No payments accepted.")

    payment_amount = Decimal(str(data['amount_paid']))
    if payment_amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")

    outstanding = Decimal(f"{fine.outstanding_amount:.2f}")
    if payment_amount > outstanding:
        raise ValueError(
            f"Payment amount ({payment_amount}) exceeds outstanding balance of ({outstanding}). Overpayment rejected."
        )

    payment_date = data.get('payment_date') or date.today()
    payment_method = data['payment_method']

    try:
        payment = FinePayment(
            fine_id=fine.fine_id,
            payment_date=payment_date,
            amount_paid=payment_amount,
            payment_method=payment_method,
            collected_by_emp_id=actor_id,
            is_voided=False,
        )
        db.session.add(payment)
        db.session.flush()

        # Update status
        fine.sync_status()

        log_action(
            action='PAY_FINE',
            entity_type='Fine',
            entity_id=fine.fine_id,
            emp_id=actor_id,
            details={
                'payment_id': payment.payment_id,
                'amount_paid': float(payment_amount),
                'payment_method': payment_method,
                'new_fine_status': fine.status,
                'remaining_outstanding': float(fine.outstanding_amount),
            }
        )
        db.session.commit()
        return payment
    except Exception:
        db.session.rollback()
        raise


def void_payment(payment_id: int, actor_id: str, reason: str) -> FinePayment:
    """
    Void a previously recorded payment and re-sync fine status.
    """
    payment = FinePayment.query.filter_by(payment_id=payment_id).with_for_update().first()
    if not payment:
        raise KeyError(f"Payment {payment_id} not found.")

    if payment.is_voided:
        raise ValueError(f"Payment {payment_id} is already voided.")

    try:
        payment.is_voided = True
        payment.voided_at = datetime.utcnow()
        payment.voided_by_emp_id = actor_id
        payment.void_reason = reason

        fine = Fine.query.filter_by(fine_id=payment.fine_id).with_for_update().first()
        if fine:
            fine.sync_status()

        log_action(
            action='VOID_PAYMENT',
            entity_type='FinePayment',
            entity_id=payment.payment_id,
            emp_id=actor_id,
            details={
                'fine_id': payment.fine_id,
                'amount_voided': float(payment.amount_paid),
                'reason': reason,
                'new_fine_status': fine.status if fine else None,
            }
        )
        db.session.commit()
        return payment
    except Exception:
        db.session.rollback()
        raise


def list_payments(fine_id: int | None = None) -> list[FinePayment]:
    """Retrieve payments, optionally filtered by fine_id."""
    q = FinePayment.query
    if fine_id:
        q = q.filter_by(fine_id=fine_id)
    return q.order_by(FinePayment.payment_date.desc(), FinePayment.payment_id.desc()).all()
