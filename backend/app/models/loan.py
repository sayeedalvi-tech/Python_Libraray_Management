"""
Loan model — book borrowing transactions.

Key design notes:
  - copy_id is NULLABLE for historical Source-A loans where individual
    copy records cannot be reliably mapped (Q2 decision).
  - All new operational loans MUST supply a copy_id.
  - loan_date is the actual column name from the CSV (not issue_date).
  - Never hard-delete loans; use void/reversal status instead.
"""
from app.extensions import db


class Loan(db.Model):
    """A single borrowing transaction for one book copy by one member."""
    __tablename__ = 'loans'

    loan_id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # Physical copy — nullable for historical imports only
    copy_id = db.Column(
        db.Integer,
        db.ForeignKey('book_copies.copy_id', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    # Book-level FK (denormalized for query convenience and historical imports)
    book_id = db.Column(
        db.Integer,
        db.ForeignKey('books.book_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    member_id = db.Column(
        db.Integer,
        db.ForeignKey('members.member_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    # Employee who issued the loan — nullable for Source-A loans
    issued_by_emp_id = db.Column(
        db.String(10),
        db.ForeignKey('employees.emp_id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    loan_date = db.Column(db.Date, nullable=False, index=True)
    due_date = db.Column(db.Date, nullable=False, index=True)
    return_date = db.Column(db.Date, nullable=True)

    status = db.Column(
        db.Enum('Active', 'Returned', 'Overdue', 'Voided',
                name='loan_status'),
        nullable=False,
        default='Active',
        server_default='Active',
        index=True,
    )

    # Source-B provenance identifiers
    legacy_issued_id = db.Column(db.String(20), nullable=True)
    source = db.Column(
        db.Enum('A', 'B', 'synthetic', name='loan_source'),
        nullable=False,
        default='synthetic',
    )

    # ── Relationships ─────────────────────────────────────────
    copy = db.relationship('BookCopy', back_populates='loans')
    book = db.relationship('Book', back_populates='loans')
    member = db.relationship('Member', back_populates='loans')
    issued_by = db.relationship('Employee', back_populates='loans_issued')
    fines = db.relationship('Fine', back_populates='loan', lazy='dynamic')

    # ── Composite indexes ─────────────────────────────────────
    __table_args__ = (
        db.Index('ix_loans_member_status', 'member_id', 'status'),
        db.Index('ix_loans_book_status', 'book_id', 'status'),
    )

    # ── Business helpers ─────────────────────────────────────
    @property
    def is_overdue(self) -> bool:
        """True if the loan is still open and past its due date."""
        from datetime import date
        if self.status in ('Returned', 'Voided'):
            return False
        return date.today() > self.due_date

    @property
    def days_overdue(self) -> int:
        """Number of days past due (0 if not overdue)."""
        from datetime import date
        if not self.is_overdue:
            return 0
        return (date.today() - self.due_date).days

    def __repr__(self) -> str:
        return (f'<Loan {self.loan_id}: book={self.book_id} '
                f'member={self.member_id} [{self.status}]>')
