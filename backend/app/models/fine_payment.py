"""
FinePayment model — payments made against fines.

Rules:
  - A payment must never exceed the fine's outstanding balance
    (unless an explicit overpayment policy is later approved).
  - Never hard-delete payments; use void/reversal where appropriate.
"""
from datetime import datetime, date
from app.extensions import db


class FinePayment(db.Model):
    """A payment against a fine. Immutable financial history."""
    __tablename__ = 'fine_payments'

    payment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    fine_id = db.Column(
        db.Integer,
        db.ForeignKey('fines.fine_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    payment_date = db.Column(db.Date, nullable=False, index=True)
    amount_paid = db.Column(db.Numeric(10, 2), nullable=False)
    payment_method = db.Column(
        db.Enum('Cash', 'Credit Card', 'Debit Card', 'Online',
                name='payment_method'),
        nullable=False,
    )

    # ── Audit / void support (never hard-delete) ──────────────
    is_voided = db.Column(db.Boolean, nullable=False, default=False,
                          server_default='0', index=True)
    voided_at = db.Column(db.DateTime, nullable=True)
    voided_by_emp_id = db.Column(
        db.String(10),
        db.ForeignKey('employees.emp_id', ondelete='SET NULL'),
        nullable=True,
    )
    void_reason = db.Column(db.String(255), nullable=True)
    # Which employee recorded the payment (nullable for historical imports)
    collected_by_emp_id = db.Column(
        db.String(10),
        db.ForeignKey('employees.emp_id', ondelete='SET NULL'),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # ── Relationships ─────────────────────────────────────────
    fine = db.relationship('Fine', back_populates='payments')
    collected_by = db.relationship(
        'Employee',
        foreign_keys=[collected_by_emp_id],
        back_populates='fine_payments_collected',
    )
    voided_by = db.relationship(
        'Employee', foreign_keys=[voided_by_emp_id]
    )

    # ── Helpers ───────────────────────────────────────────────
    @property
    def effective_amount(self) -> float:
        """Payment amount, zeroed if this payment has been voided."""
        return 0.0 if self.is_voided else float(self.amount_paid)

    def __repr__(self) -> str:
        state = 'VOIDED' if self.is_voided else 'OK'
        return (f'<FinePayment {self.payment_id}: fine={self.fine_id} '
                f'amount={self.amount_paid} [{state}]>')
