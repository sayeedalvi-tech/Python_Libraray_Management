"""AuditLog model — immutable record of significant system actions."""
from datetime import datetime
from app.extensions import db


class AuditLog(db.Model):
    """
    Immutable audit trail.

    Rows are INSERT-only — never UPDATE or DELETE audit records.
    action examples: ISSUE_LOAN, RETURN_BOOK, PAY_FINE, LOGIN,
                     CREATE_EMPLOYEE, UPDATE_MEMBER, EXPIRE_MEMBERSHIP, ...
    entity_type examples: Loan, Member, Book, Employee, Auth, Fine
    """
    __tablename__ = 'audit_logs'

    log_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    emp_id = db.Column(
        db.String(10),
        db.ForeignKey('employees.emp_id', ondelete='SET NULL'),
        nullable=True,    # allow NULL for system-generated entries
        index=True,       # MySQL requires an index for FK columns
    )
    action = db.Column(db.String(50), nullable=False, index=True)
    entity_type = db.Column(db.String(50), nullable=False, index=True)
    # entity_id stores the numeric/string PK of the affected record
    entity_id = db.Column(db.String(50), nullable=True)
    timestamp = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, index=True
    )
    ip_address = db.Column(db.String(45), nullable=True)   # supports IPv6
    # Optional structured extra data (JSON string)
    details = db.Column(db.Text, nullable=True)

    # ── Relationships ─────────────────────────────────────────
    employee = db.relationship('Employee', back_populates='audit_logs')

    # ── Composite index ───────────────────────────────────────
    # Only composite indexes go in __table_args__ — single-column
    # indexes are declared with index=True on the column above.
    __table_args__ = (
        db.Index('ix_audit_logs_entity', 'entity_type', 'entity_id'),
    )

    def __repr__(self) -> str:
        return (f'<AuditLog {self.log_id}: {self.action} '
                f'{self.entity_type}/{self.entity_id} @ {self.timestamp}>')
