# routes package
from .auth_routes import auth_bp
from .category_routes import cat_bp
from .branch_routes import branch_bp
from .book_routes import books_bp, copies_bp
from .member_routes import members_bp
from .employee_routes import employees_bp
from .loan_routes import loans_bp
from .fine_routes import fines_bp
from .analytics_routes import analytics_bp
from .audit_routes import audit_bp

__all__ = [
    'auth_bp', 'cat_bp', 'branch_bp', 'books_bp',
    'copies_bp', 'members_bp', 'employees_bp',
    'loans_bp', 'fines_bp', 'analytics_bp', 'audit_bp'
]
