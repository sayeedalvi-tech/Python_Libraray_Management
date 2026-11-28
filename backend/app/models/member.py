"""Member model — library patron accounts."""
from datetime import date, datetime
from app.extensions import db


class Member(db.Model):
    """A library member / patron."""
    __tablename__ = 'members'

    member_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(120), nullable=True, unique=True, index=True)
    phone = db.Column(db.String(20), nullable=True)
    address = db.Column(db.String(200), nullable=True)
    membership_type = db.Column(
        db.Enum('Student', 'Standard', 'Senior', 'Premium',
                name='membership_type'),
        nullable=True,
    )
    join_date = db.Column(db.Date, nullable=True)
    expiration_date = db.Column(db.Date, nullable=True)
    status = db.Column(
        db.Enum('Active', 'Expired', 'Suspended', name='member_status'),
        nullable=False,
        default='Active',
        server_default='Active',
        index=True,
    )
    # Source-B provenance identifier (e.g. 'C101') — only set for B members
    legacy_member_id = db.Column(db.String(20), nullable=True, unique=True,
                                 index=True)
    source = db.Column(
        db.Enum('A', 'B', 'synthetic', name='member_source'),
        nullable=False,
        default='synthetic',
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, onupdate=datetime.utcnow)

    # ── Relationships ─────────────────────────────────────────
    loans = db.relationship('Loan', back_populates='member', lazy='dynamic')
    fines = db.relationship('Fine', back_populates='member', lazy='dynamic')

    # ── Eligibility helpers ───────────────────────────────────
    @property
    def full_name(self) -> str:
        parts = [self.first_name]
        if self.last_name:
            parts.append(self.last_name)
        return ' '.join(parts)

    @property
    def is_eligible_to_borrow(self) -> bool:
        """
        True if the member can be issued a loan.
        Inactive (Expired/Suspended) members are blocked.
        Expiration date check: if set, today must be on or before it.
        """
        if self.status != 'Active':
            return False
        if self.expiration_date and date.today() > self.expiration_date:
            return False
        return True

    def __repr__(self) -> str:
        return f'<Member {self.member_id}: {self.full_name} [{self.status}]>'
