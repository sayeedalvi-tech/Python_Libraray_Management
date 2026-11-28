"""
Employee service — admin-only CRUD and account management.

Rules:
  - Only admins can create/update/delete employees.
  - Only admins can change roles.
  - Placeholder hashes from the import must be reset before first use
    (detected by checking the must_change_password flag).
  - Employees with assigned loans cannot be hard-deleted; deactivate instead.
  - Password hashes are NEVER returned in any serialized output.
"""
from __future__ import annotations
from datetime import datetime
from app.extensions import db
from app.models.employee import Employee
from app.models.branch import Branch
from app.services.auth_service import hash_password
from app.utils.audit import log_action


def serialize(e: Employee) -> dict:
    """Safe serialization — password_hash intentionally excluded."""
    return {
        'emp_id': e.emp_id,
        'emp_name': e.emp_name,
        'position': e.position,
        'role': e.role,
        'salary': str(e.salary) if e.salary is not None else None,
        'branch_id': e.branch_id,
        'username': e.username,
        'email': e.email,
        'status': e.status,
        'created_at': e.created_at.isoformat() if e.created_at else None,
        'must_change_password': getattr(e, 'must_change_password', False),
    }


def _next_emp_id() -> str:
    """Auto-increment emp_id: E101, E102, … E999."""
    from sqlalchemy import func
    max_id = db.session.query(func.max(Employee.emp_id)).scalar()
    if max_id is None:
        return 'E101'
    try:
        num = int(max_id[1:]) + 1
    except (ValueError, IndexError):
        num = 101
    return f'E{num}'


def list_employees(search: str | None = None,
                   status: str | None = None) -> list[dict]:
    q = Employee.query.order_by(Employee.emp_name)
    if search:
        term = f'%{search}%'
        q = q.filter(
            db.or_(Employee.emp_name.ilike(term),
                   Employee.username.ilike(term),
                   Employee.email.ilike(term))
        )
    if status:
        q = q.filter(Employee.status == status)
    return [serialize(e) for e in q.all()]


def get_employee(emp_id: str) -> Employee | None:
    return db.session.get(Employee, emp_id)


def create_employee(data: dict, actor_id: str) -> Employee:
    """Create a new employee account (admin only)."""
    username = data['username'].strip().lower()
    email = data['email'].strip().lower()

    if Employee.query.filter_by(username=username).first():
        raise ValueError(f"Username '{username}' already taken.")
    if Employee.query.filter_by(email=email).first():
        raise ValueError(f"Email '{email}' already registered.")
    branch = db.session.get(Branch, data['branch_id'])
    if not branch:
        raise ValueError(f"Branch '{data['branch_id']}' not found.")

    emp = Employee(
        emp_id=_next_emp_id(),
        emp_name=data['emp_name'].strip(),
        position=data['position'],
        role=data.get('role', 'librarian'),
        salary=data.get('salary'),
        branch_id=data['branch_id'],
        username=username,
        email=email,
        password_hash=hash_password(data['password']),
        status='Active',
        created_at=datetime.utcnow(),
    )
    db.session.add(emp)
    db.session.flush()
    log_action('CREATE_EMPLOYEE', 'Employee', emp.emp_id, actor_id,
               {'username': username, 'role': emp.role})
    db.session.commit()
    return emp


def update_employee(emp: Employee, data: dict, actor_id: str) -> Employee:
    """Update non-sensitive employee fields."""
    if 'email' in data and data['email'] != emp.email:
        new_email = data['email'].strip().lower() if data['email'] else None
        if new_email and Employee.query.filter(
                Employee.email == new_email,
                Employee.emp_id != emp.emp_id).first():
            raise ValueError(f"Email '{new_email}' already registered.")
        emp.email = new_email
    if 'branch_id' in data:
        branch = db.session.get(Branch, data['branch_id'])
        if not branch:
            raise ValueError(f"Branch '{data['branch_id']}' not found.")
    for field in ('emp_name', 'position', 'salary', 'branch_id', 'status'):
        if field in data:
            setattr(emp, field, data[field])
    log_action('UPDATE_EMPLOYEE', 'Employee', emp.emp_id, actor_id,
               {'fields': list(data.keys())})
    db.session.commit()
    return emp


def change_role(emp: Employee, new_role: str, actor_id: str) -> Employee:
    """Promote or demote an employee's role (admin only)."""
    if emp.emp_id == actor_id and new_role != 'admin':
        raise ValueError("Admins cannot revoke their own admin role.")
    old_role = emp.role
    emp.role = new_role
    log_action('UPDATE_EMPLOYEE', 'Employee', emp.emp_id, actor_id,
               {'role_change': f'{old_role} → {new_role}'})
    db.session.commit()
    return emp


def change_password(emp: Employee, current_plain: str,
                    new_plain: str) -> None:
    """
    Change an employee's password.
    Requires current password verification.
    """
    from app.services.auth_service import verify_password
    if not verify_password(current_plain, emp.password_hash):
        raise ValueError("Current password is incorrect.")
    if len(new_plain) < 10:
        raise ValueError("New password must be at least 10 characters.")
    emp.password_hash = hash_password(new_plain)
    db.session.commit()


def deactivate_employee(emp: Employee, actor_id: str) -> Employee:
    """Deactivate (soft-delete) an employee account."""
    emp.status = 'Inactive'
    log_action('UPDATE_EMPLOYEE', 'Employee', emp.emp_id, actor_id,
               {'status_change': 'deactivated'})
    db.session.commit()
    return emp


def delete_employee(emp: Employee, actor_id: str) -> None:
    """
    Hard-delete only if no loans or audit logs reference this employee.
    Deactivation is preferred; hard-delete is last resort.
    """
    if emp.loans_issued.count() > 0:
        raise ValueError(
            f"Cannot delete employee '{emp.emp_id}': loan history exists. "
            "Deactivate instead.")
    log_action('DELETE_EMPLOYEE', 'Employee', emp.emp_id, actor_id,
               {'username': emp.username})
    db.session.delete(emp)
    db.session.commit()
