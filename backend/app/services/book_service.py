"""
Book service — CRUD and copy management business logic.

Safety rules enforced here (not in route handlers):
  - Duplicate ISBN rejected.
  - Category must exist.
  - Books with any loan history cannot be hard-deleted.
  - Copies generated automatically on book creation.
"""
from __future__ import annotations
from datetime import datetime
from app.extensions import db
from app.models.book import Book
from app.models.book_copy import BookCopy
from app.models.category import Category
from app.utils.audit import log_action


# ── Serializers ───────────────────────────────────────────────────────────

def serialize_book(b: Book) -> dict:
    return {
        'book_id': b.book_id,
        'isbn': b.isbn,
        'title': b.title,
        'author': b.author,
        'publisher': b.publisher,
        'publication_year': b.publication_year,
        'category_id': b.category_id,
        'category_name': b.category.name if b.category else None,
        'total_copies': b.total_copies,
        'available_copies': b.available_copies,
        'location_rack': b.location_rack,
        'rental_price': str(b.rental_price) if b.rental_price is not None else None,
        'source': b.source,
        'created_at': b.created_at.isoformat() if b.created_at else None,
        'updated_at': b.updated_at.isoformat() if b.updated_at else None,
    }


def serialize_copy(c: BookCopy) -> dict:
    return {
        'copy_id': c.copy_id,
        'book_id': c.book_id,
        'barcode': c.barcode,
        'status': c.status,
        'is_synthetic': c.is_synthetic,
        'acquired_at': c.acquired_at.isoformat() if c.acquired_at else None,
        'retired_at': c.retired_at.isoformat() if c.retired_at else None,
        'created_at': c.created_at.isoformat() if c.created_at else None,
        'book_title': c.book.title if c.book else None,
    }


# ── Barcode generation ────────────────────────────────────────────────────

def _generate_barcode(book_id: int, suffix: int) -> str:
    """Generate a unique barcode: BC-{book_id:05d}-{suffix:03d}."""
    return f"BC-{book_id:05d}-{suffix:03d}"


def _ensure_unique_barcode(book_id: int) -> str:
    """Generate a barcode guaranteed not to exist in book_copies."""
    suffix = 1
    while True:
        candidate = _generate_barcode(book_id, suffix)
        if not BookCopy.query.filter_by(barcode=candidate).first():
            return candidate
        suffix += 1


# ── Book CRUD ─────────────────────────────────────────────────────────────

def list_books(filters: dict, page: int, per_page: int):
    """Return paginated, filtered query object (not yet executed)."""
    q = Book.query

    if filters.get('q'):
        term = f"%{filters['q']}%"
        q = q.filter(
            db.or_(Book.title.ilike(term), Book.author.ilike(term))
        )
    if filters.get('category_id'):
        q = q.filter(Book.category_id == filters['category_id'])
    if filters.get('author'):
        q = q.filter(Book.author.ilike(f"%{filters['author']}%"))
    if filters.get('available_only'):
        q = q.filter(Book.available_copies > 0)
    if filters.get('source'):
        q = q.filter(Book.source == filters['source'])

    return q.order_by(Book.title)


def get_book(book_id: int) -> Book | None:
    return db.session.get(Book, book_id)


def get_book_by_isbn(isbn: str) -> Book | None:
    return Book.query.filter_by(isbn=isbn).first()


def create_book(data: dict, actor_id: str) -> Book:
    """
    Create a book and generate initial copies.
    Raises ValueError on duplicate ISBN or missing category.
    """
    isbn = data['isbn'].strip()
    if Book.query.filter_by(isbn=isbn).first():
        raise ValueError(f"ISBN '{isbn}' already exists.")

    cat = db.session.get(Category, data['category_id'])
    if not cat:
        raise ValueError(f"Category {data['category_id']} not found.")

    total = int(data.get('total_copies', 1))
    book = Book(
        isbn=isbn,
        title=data['title'].strip(),
        author=data['author'].strip(),
        publisher=data.get('publisher'),
        publication_year=data.get('publication_year'),
        category_id=data['category_id'],
        location_rack=data.get('location_rack'),
        rental_price=data.get('rental_price'),
        total_copies=0,
        available_copies=0,
        source='synthetic',
        created_at=datetime.utcnow(),
    )
    db.session.add(book)
    db.session.flush()   # get book_id

    # Generate individual copies
    for _ in range(total):
        barcode = _ensure_unique_barcode(book.book_id)
        copy = BookCopy(
            book_id=book.book_id,
            barcode=barcode,
            status='available',
            is_synthetic=True,
            created_at=datetime.utcnow(),
        )
        db.session.add(copy)

    book.total_copies = total
    book.available_copies = total

    log_action('ADD_BOOK', 'Book', book.book_id, actor_id,
               {'isbn': isbn, 'title': book.title, 'copies': total})
    db.session.commit()
    return book


def update_book(book: Book, data: dict, actor_id: str) -> Book:
    """
    Update mutable book fields.
    ISBN is immutable after creation.
    """
    if 'category_id' in data:
        cat = db.session.get(Category, data['category_id'])
        if not cat:
            raise ValueError(f"Category {data['category_id']} not found.")
        book.category_id = data['category_id']
    for field in ('title', 'author', 'publisher', 'publication_year',
                  'location_rack', 'rental_price'):
        if field in data:
            setattr(book, field, data[field])
    book.updated_at = datetime.utcnow()
    log_action('UPDATE_BOOK', 'Book', book.book_id, actor_id,
               {'fields': list(data.keys())})
    db.session.commit()
    return book


def delete_book(book: Book, actor_id: str) -> None:
    """Hard delete only if the book has no loan history."""
    from app.models.loan import Loan
    from sqlalchemy import select, func
    loan_count = db.session.execute(
        select(func.count()).select_from(Loan).where(Loan.book_id == book.book_id)
    ).scalar()
    if loan_count > 0:
        raise ValueError(
            f"Cannot delete book '{book.title}' (ISBN {book.isbn}): "
            f"{loan_count} loan record(s) exist.")
    log_action('DELETE_BOOK', 'Book', book.book_id, actor_id,
               {'isbn': book.isbn, 'title': book.title})
    db.session.delete(book)
    db.session.commit()


# ── Copy management ───────────────────────────────────────────────────────

def list_copies(book_id: int) -> list[dict]:
    copies = BookCopy.query.filter_by(book_id=book_id).order_by(
        BookCopy.copy_id).all()
    return [serialize_copy(c) for c in copies]


def get_copy(copy_id: int) -> BookCopy | None:
    return db.session.get(BookCopy, copy_id)


def add_copies(book: Book, quantity: int, barcode: str | None,
               actor_id: str) -> list[BookCopy]:
    """
    Add one or more copies to an existing book.
    If quantity > 1, barcode param is ignored (auto-generated).
    """
    if barcode and quantity == 1:
        if BookCopy.query.filter_by(barcode=barcode).first():
            raise ValueError(f"Barcode '{barcode}' already in use.")
    new_copies = []
    for i in range(quantity):
        bc = barcode if (quantity == 1 and barcode) else _ensure_unique_barcode(book.book_id)
        copy = BookCopy(
            book_id=book.book_id,
            barcode=bc,
            status='available',
            is_synthetic=False,
            created_at=datetime.utcnow(),
        )
        db.session.add(copy)
        new_copies.append(copy)

    db.session.flush()
    book.recalculate_availability()
    log_action('ADD_COPY', 'BookCopy', book.book_id, actor_id,
               {'count': quantity})
    db.session.commit()
    return new_copies


def update_copy_status(copy: BookCopy, new_status: str,
                       actor_id: str) -> BookCopy:
    """
    Change a copy's status.
    Prevents retiring/losing a copy that has an active loan.
    """
    if new_status in ('retired', 'lost') and copy.status == 'on_loan':
        raise ValueError(
            f"Copy {copy.copy_id} is currently on loan — "
            f"return it before marking as '{new_status}'.")
    old_status = copy.status
    copy.status = new_status
    if new_status == 'retired':
        copy.retired_at = datetime.utcnow()
    copy.updated_at = datetime.utcnow()
    book = copy.book
    book.recalculate_availability()
    log_action('UPDATE_COPY', 'BookCopy', copy.copy_id, actor_id,
               {'old_status': old_status, 'new_status': new_status})
    db.session.commit()
    return copy
