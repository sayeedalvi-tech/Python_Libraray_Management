"""Category service — CRUD business logic."""
from __future__ import annotations
from app.extensions import db
from app.models.category import Category
from app.utils.audit import log_action


def serialize(cat: Category) -> dict:
    return {
        'category_id': cat.category_id,
        'name': cat.name,
        'description': cat.description,
        'section_code': cat.section_code,
    }


def list_categories(search: str | None = None) -> list[dict]:
    q = Category.query.order_by(Category.name)
    if search:
        q = q.filter(Category.name.ilike(f'%{search}%'))
    return [serialize(c) for c in q.all()]


def get_category(category_id: int) -> Category | None:
    return db.session.get(Category, category_id)


def create_category(data: dict, actor_id: str) -> Category:
    """Create a new category. Raises ValueError on duplicate name/section_code."""
    if Category.query.filter_by(name=data['name']).first():
        raise ValueError(f"Category name '{data['name']}' already exists.")
    if Category.query.filter_by(section_code=data['section_code']).first():
        raise ValueError(
            f"Section code '{data['section_code']}' already exists.")
    cat = Category(
        name=data['name'].strip(),
        description=data.get('description'),
        section_code=data['section_code'].strip().upper(),
    )
    db.session.add(cat)
    db.session.flush()  # get auto-assigned PK
    log_action('CREATE_CATEGORY', 'Category', cat.category_id, actor_id,
               {'name': cat.name})
    db.session.commit()
    return cat


def update_category(cat: Category, data: dict, actor_id: str) -> Category:
    """Update mutable fields. Raises ValueError on constraint violations."""
    if 'name' in data and data['name'] != cat.name:
        if Category.query.filter(
                Category.name == data['name'],
                Category.category_id != cat.category_id).first():
            raise ValueError(f"Category name '{data['name']}' already exists.")
        cat.name = data['name'].strip()
    if 'section_code' in data and data['section_code'] != cat.section_code:
        new_code = data['section_code'].strip().upper()
        if Category.query.filter(
                Category.section_code == new_code,
                Category.category_id != cat.category_id).first():
            raise ValueError(f"Section code '{new_code}' already exists.")
        cat.section_code = new_code
    if 'description' in data:
        cat.description = data['description']
    log_action('UPDATE_CATEGORY', 'Category', cat.category_id, actor_id,
               {'fields': list(data.keys())})
    db.session.commit()
    return cat


def delete_category(cat: Category, actor_id: str) -> None:
    """
    Hard delete only if no books reference this category.
    Raises ValueError if the category has associated books.
    """
    if cat.books.count() > 0:
        raise ValueError(
            f"Cannot delete category '{cat.name}': "
            f"{cat.books.count()} book(s) reference it.")
    log_action('DELETE_CATEGORY', 'Category', cat.category_id, actor_id,
               {'name': cat.name})
    db.session.delete(cat)
    db.session.commit()
