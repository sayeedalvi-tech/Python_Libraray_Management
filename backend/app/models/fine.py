"""
Fine model — overdue penalties.

Phase 2 decision Q3:
  - No denormalized amount_paid column.
  - amount_paid is computed dynamically:
      SUM(fine_payments.amount_paid) WHERE fine_id = this fine
  - outstanding_amount = fine_amount - amount_paid
  - fine status must remain consistent with payment history.
  - Never hard-delete fines or payments.
"""
from app.extensions import db


class Fine(db.Model):
    """An overdue fine levied against a loan."""
    __tablename__ = 'fines'

    fine_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    loan_id = db.Column(
        db.Integer,
        db.ForeignKey('loans.loan_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    member_id = db.Column(
        db.Integer,
        db.ForeignKey('members.member_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    fine_amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(
        db.Enum('Pending', 'Partially Paid', 'Paid', 'Waived',
                name='fine_status'),
        nullable=False,
        default='Pending',
        server_default='Pending',
        index=True,
    )
    # Date the fine was issued / created
    issue_date = db.Column(db.Date, nullable=False, index=True)

    # ── Relationships ─────────────────────────────────────────
    loan = db.relationship('Loan', back_populates='fines')
    member = db.relationship('Member', back_populates='fines')
    payments = db.relationship(
        'FinePayment', back_populates='fine',
        lazy='dynamic',
        order_by='FinePayment.payment_date',
    )

    # ── Composite index ───────────────────────────────────────
    __table_args__ = (
        db.Index('ix_fines_member_status', 'member_id', 'status'),
    )

    # ── Dynamic payment aggregation (Q3) ─────────────────────
    @property
    def amount_paid(self) -> float:
        """
        Total paid to date — computed from fine_payments (excluding voided payments).
        Uses a SQL SUM so it stays consistent with payment record changes.
        """
        from sqlalchemy import func
        from app.models.fine_payment import FinePayment
        result = (
            db.session.query(func.sum(FinePayment.amount_paid))
            .filter(
                FinePayment.fine_id == self.fine_id,
                FinePayment.is_voided.is_(False)
            )
            .scalar()
        )
        return float(result or 0)

    @property
    def outstanding_amount(self) -> float:
        """Amount still owed = fine_amount - total_paid."""
        return max(0.0, float(self.fine_amount) - self.amount_paid)

    @property
    def is_fully_paid(self) -> bool:
        return self.outstanding_amount <= 0

    def sync_status(self) -> None:
        """
        Recompute and persist the status field based on payment history.
        Call this inside a transaction after recording any payment.
        """
        if self.status == 'Waived':
            return
        paid = self.amount_paid
        total = float(self.fine_amount)
        if paid <= 0:
            self.status = 'Pending'
        elif paid >= total:
            self.status = 'Paid'
        else:
            self.status = 'Partially Paid'

    def __repr__(self) -> str:
        return (f'<Fine {self.fine_id}: loan={self.loan_id} '
                f'amount={self.fine_amount} [{self.status}]>')
