"""
BookCopy model — individual physical copies.

Phase 2 decision Q2:
  - Individual copy records generated during dataset import
  - One row per physical copy (N = total_copies)
  - Unique generated barcodes
  - Historical loans keep a nullable copy_id (do not invent
    historical copy-to-loan relationships)
  - All NEW operational loans must reference a specific available copy
  - Consistency maintained between book_copies, loans and aggregate counts
"""
from datetime import datetime
from app.extensions import db


class BookCopy(db.Model):
    """A single physical copy of a book, tracked by barcode."""
    __tablename__ = 'book_copies'

    copy_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    book_id = db.Column(
        db.Integer,
        db.ForeignKey('books.book_id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    barcode = db.Column(db.String(30), nullable=False, unique=True, index=True)
    status = db.Column(
        db.Enum('available', 'on_loan', 'retired', 'lost', 'repair',
                name='copy_status'),
        nullable=False,
        default='available',
        server_default='available',
        index=True,
    )
    # Provenance: True if the copy row was generated during the
    # Phase 2 dataset import (not a historical physical copy record).
    is_synthetic = db.Column(db.Boolean, nullable=False, default=False,
                             server_default='0')
    acquired_at = db.Column(db.DateTime, nullable=True)
    retired_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, onupdate=datetime.utcnow)

    # ── Relationships ─────────────────────────────────────────
    book = db.relationship('Book', back_populates='copies')
    loans = db.relationship('Loan', back_populates='copy', lazy='dynamic')

    # ── Availability helpers ──────────────────────────────────
    @property
    def is_available_for_issue(self) -> bool:
        """True if the copy can be issued to a member right now."""
        return self.status == 'available'

    def __repr__(self) -> str:
        return f'<BookCopy {self.copy_id} barcode={self.barcode} [{self.status}]>'
