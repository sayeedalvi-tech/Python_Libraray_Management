"""Branch service — CRUD business logic."""
from __future__ import annotations
from app.extensions import db
from app.models.branch import Branch
from app.models.employee import Employee
from app.utils.audit import log_action


def serialize(b: Branch) -> dict:
    mgr_name = b.manager.emp_name if b.manager else None
    return {
        'branch_id': b.branch_id,
        'manager_id': b.manager_id,
        'manager_name': mgr_name,
        'branch_address': b.branch_address,
        'contact_no': b.contact_no,
        'employee_count': b.employees.count(),
    }


def list_branches() -> list[dict]:
    return [serialize(b) for b in Branch.query.order_by(Branch.branch_id).all()]


def get_branch(branch_id: str) -> Branch | None:
    return db.session.get(Branch, branch_id)


def create_branch(data: dict, actor_id: str) -> Branch:
    if db.session.get(Branch, data['branch_id']):
        raise ValueError(f"Branch '{data['branch_id']}' already exists.")
    if data.get('manager_id'):
        mgr = db.session.get(Employee, data['manager_id'])
        if not mgr:
            raise ValueError(f"Employee '{data['manager_id']}' not found.")
    b = Branch(
        branch_id=data['branch_id'],
        manager_id=data.get('manager_id'),
        branch_address=data['branch_address'].strip(),
        contact_no=data['contact_no'].strip(),
    )
    db.session.add(b)
    db.session.flush()
    log_action('CREATE_BRANCH', 'Branch', b.branch_id, actor_id)
    db.session.commit()
    return b


def update_branch(b: Branch, data: dict, actor_id: str) -> Branch:
    if 'manager_id' in data:
        new_mgr = data['manager_id']
        if new_mgr is not None:
            mgr = db.session.get(Employee, new_mgr)
            if not mgr:
                raise ValueError(f"Employee '{new_mgr}' not found.")
        b.manager_id = new_mgr
    if 'branch_address' in data:
        b.branch_address = data['branch_address'].strip()
    if 'contact_no' in data:
        b.contact_no = data['contact_no'].strip()
    log_action('UPDATE_BRANCH', 'Branch', b.branch_id, actor_id)
    db.session.commit()
    return b


def delete_branch(b: Branch, actor_id: str) -> None:
    """
    Delete only if no employees are assigned.
    Raises ValueError if employees are present.
    """
    if b.employees.count() > 0:
        raise ValueError(
            f"Cannot delete branch '{b.branch_id}': "
            f"{b.employees.count()} employee(s) assigned.")
    log_action('DELETE_BRANCH', 'Branch', b.branch_id, actor_id)
    db.session.delete(b)
    db.session.commit()
