"""
Branch model — library branches.

Handles the circular relationship with Employee (branch.manager_id →
employees.emp_id, employee.branch_id → branches.branch_id) via a
nullable manager_id FK and use_alter=True to avoid the chicken-and-egg
problem during CREATE TABLE.
"""
from app.extensions import db


class Branch(db.Model):
    """A physical library branch location."""
    __tablename__ = 'branches'

    branch_id = db.Column(db.String(10), primary_key=True)   # e.g. 'B001'
    manager_id = db.Column(
        db.String(10),
        db.ForeignKey('employees.emp_id', ondelete='SET NULL', use_alter=True),
        nullable=True,
        index=True,
    )
    branch_address = db.Column(db.String(200), nullable=False)
    contact_no = db.Column(db.String(20), nullable=False)

    # ── Relationships ─────────────────────────────────────────
    manager = db.relationship(
        'Employee',
        primaryjoin='Branch.manager_id == Employee.emp_id',
        remote_side='Employee.emp_id',         # resolves circularity
        back_populates='managed_branches',
        uselist=False,
        foreign_keys=[manager_id],
    )
    employees = db.relationship(
        'Employee',
        primaryjoin='Branch.branch_id == Employee.branch_id',
        back_populates='branch',
        lazy='dynamic',
        foreign_keys='Employee.branch_id',
    )

    def __repr__(self) -> str:
        return f'<Branch {self.branch_id} (mgr: {self.manager_id})>'
