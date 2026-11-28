"""Category model — book classification taxonomy."""
from app.extensions import db


class Category(db.Model):
    """
    Book category / genre.

    Source data: 24 records (all from Source A, with 4 additions:
    Horror, Classic, Literary Fiction, Dystopian).
    """
    __tablename__ = 'categories'

    category_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.String(500), nullable=True)
    section_code = db.Column(db.String(10), nullable=False, unique=True)

    # ── Relationships ─────────────────────────────────────────
    books = db.relationship('Book', back_populates='category', lazy='dynamic')

    # ── Indexes ───────────────────────────────────────────────
    __table_args__ = (
        db.Index('ix_categories_name', 'name'),
        db.Index('ix_categories_section_code', 'section_code'),
    )

    def __repr__(self) -> str:
        return f'<Category {self.category_id}: {self.name}>'
