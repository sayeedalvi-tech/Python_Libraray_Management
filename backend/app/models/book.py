"""Book model — bibliographic record."""
from datetime import datetime
from app.extensions import db


class Book(db.Model):
    """A bibliographic title (not an individual physical copy)."""
    __tablename__ = 'books'

    book_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    isbn = db.Column(db.String(20), nullable=False, unique=True, index=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    publisher = db.Column(db.String(100), nullable=True)
    publication_year = db.Column(db.SmallInteger, nullable=True)
    category_id = db.Column(
        db.Integer,
        db.ForeignKey('categories.category_id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    # Aggregate counts — kept for reference & quick availability display.
    # Authoritative source of truth is the book_copies table.
    total_copies = db.Column(db.SmallInteger, nullable=False, default=0)
    available_copies = db.Column(db.SmallInteger, nullable=False, default=0)
    location_rack = db.Column(db.String(20), nullable=True)
    # rental_price: NULL for Source-A books (no rental price in source schema)
    rental_price = db.Column(db.Numeric(8, 2), nullable=True)
    source = db.Column(
        db.Enum('A', 'B', 'synthetic', name='data_source'),
        nullable=False,
        default='synthetic',
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, onupdate=datetime.utcnow)

    # ── Relationships ─────────────────────────────────────────
    category = db.relationship('Category', back_populates='books')
    copies = db.relationship(
        'BookCopy', back_populates='book', lazy='dynamic',
        passive_deletes=True,   # let DB CASCADE handle it, don't nullify first
    )
    loans = db.relationship('Loan', back_populates='book', lazy='dynamic')

    # ── Composite/secondary indexes ───────────────────────────
    __table_args__ = (
        db.Index('ix_books_category', 'category_id'),
    )

    # ── Helpers ───────────────────────────────────────────────
    def recalculate_availability(self) -> None:
        """
        Recount available_copies and total_copies from the book_copies table.
        Call this inside a transaction after any copy status change.
        """
        from app.models.book_copy import BookCopy
        total = BookCopy.query.filter_by(book_id=self.book_id).count()
        available = BookCopy.query.filter_by(
            book_id=self.book_id, status='available'
        ).count()
        self.total_copies = total
        self.available_copies = available

    def __repr__(self) -> str:
        return f'<Book {self.book_id}: {self.title!r}>'
