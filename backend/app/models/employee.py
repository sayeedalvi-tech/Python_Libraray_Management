"""
Employee model — staff accounts with role-based authorization.

Role (Phase 2 decision Q1):
  - Separate `role` ENUM column: 'admin' | 'librarian'
  - `position` (job designation) kept unchanged — separate concept
  - Existing employees default to 'librarian'
  - Initial admin created via a secure bootstrap script
  - Only authorized admins can promote to admin role
"""
from datetime import datetime
from app.extensions import db


class Employee(db.Model):
    """A library staff member with a login account."""
    __tablename__ = 'employees'

    emp_id = db.Column(db.String(10), primary_key=True)       # e.g. 'E101'
    emp_name = db.Column(db.String(100), nullable=False)
    position = db.Column(db.String(50), nullable=False)        # job designation
    role = db.Column(
        db.Enum('admin', 'librarian', name='employee_role'),
        nullable=False,
        default='librarian',
        server_default='librarian',
    )
    salary = db.Column(db.Numeric(10, 2), nullable=True)
    branch_id = db.Column(
        db.String(10),
        db.ForeignKey('branches.branch_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    username = db.Column(db.String(50), nullable=False, unique=True, index=True)
    email = db.Column(db.String(120), nullable=False, unique=True, index=True)
    # bcrypt hash — NEVER expose via API responses
    password_hash = db.Column(db.String(128), nullable=False)
    status = db.Column(
        db.Enum('Active', 'Inactive', 'Suspended', name='employee_status'),
        nullable=False,
        default='Active',
        server_default='Active',
    )
    # True when the stored hash is a placeholder from dataset import —
    # login is blocked until the employee sets a real password.
    must_change_password = db.Column(
        db.Boolean, nullable=False, default=False, server_default='0'
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # ── Relationships ─────────────────────────────────────────
    branch = db.relationship(
        'Branch',
        primaryjoin='Employee.branch_id == Branch.branch_id',
        back_populates='employees',
        uselist=False,
        foreign_keys=[branch_id],
    )
    managed_branches = db.relationship(
        'Branch',
        primaryjoin='Branch.manager_id == Employee.emp_id',
        back_populates='manager',
        foreign_keys='Branch.manager_id',
        lazy='dynamic',
    )
    loans_issued = db.relationship('Loan', back_populates='issued_by', lazy='dynamic')
    audit_logs = db.relationship('AuditLog', back_populates='employee', lazy='dynamic')
    fine_payments_collected = db.relationship(
        'FinePayment',
        back_populates='collected_by',
        foreign_keys='FinePayment.collected_by_emp_id',
        lazy='dynamic',
    )

    # ── Authorization helpers ─────────────────────────────────
    @property
    def is_admin(self) -> bool:
        """True if this employee holds the admin role."""
        return self.role == 'admin'

    @property
    def is_active(self) -> bool:
        """True if the account is usable for login."""
        return self.status == 'Active' and not self.must_change_password

    def __repr__(self) -> str:
        return f'<Employee {self.emp_id}: {self.username} ({self.role})>'
