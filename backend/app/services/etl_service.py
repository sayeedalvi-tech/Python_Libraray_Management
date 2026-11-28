"""
Phase 5: Dataset ETL and MySQL Import Service.

Loads all nine CSV files from data/raw/merged_library.zip (or data/*.csv)
using Pandas and SQLAlchemy.

Key features:
  1. Follows strict foreign-key dependency order (categories -> branches/employees ->
     books -> book_copies -> members -> loans -> fines -> fine_payments -> audit_logs).
  2. Resolves branches <-> employees circular foreign key via two-pass insert.
  3. Preserves original primary keys, legacy IDs, and source provenance ('A', 'B', 'synthetic').
  4. Nullable fields are preserved as NULL without fabricating placeholder strings.
  5. Generates individual book copies (total_copies rows per book) with unique barcodes.
  6. Reconciles unavailable copies against historical active/overdue loans:
     copies are marked 'on_loan' for each active loan without fabricating copy_id on historical loans.
  7. Idempotent import: checks existing PKs; never overwrites live operational records on rerun.
  8. Tracks each table import in the import_batches table with detailed reconciliation reports.
"""
from __future__ import annotations
import os
import io
import json
import zipfile
import pandas as pd
import numpy as np
from datetime import datetime, date
from decimal import Decimal

from app.extensions import db
from app.models.category import Category
from app.models.branch import Branch
from app.models.employee import Employee
from app.models.book import Book
from app.models.book_copy import BookCopy
from app.models.member import Member
from app.models.loan import Loan
from app.models.fine import Fine
from app.models.fine_payment import FinePayment
from app.models.audit_log import AuditLog
from app.models.import_batch import ImportBatch


def _get_csv_stream(zip_path: str, fallback_dir: str, csv_filename: str):
    """Load a CSV file as a Pandas DataFrame either from zip or directory."""
    if os.path.exists(zip_path):
        with zipfile.ZipFile(zip_path, 'r') as zf:
            if csv_filename in zf.namelist():
                content = zf.read(csv_filename)
                return pd.read_csv(io.BytesIO(content), low_memory=False)
    
    fallback_path = os.path.join(fallback_dir, csv_filename)
    if os.path.exists(fallback_path):
        return pd.read_csv(fallback_path, low_memory=False)

    raise FileNotFoundError(f"Could not find '{csv_filename}' in '{zip_path}' or '{fallback_dir}'.")


def _val(row, col, default=None, cast_type=None):
    """Extract a clean value from a pandas row, converting NaN to None."""
    if col not in row or pd.isna(row[col]):
        return default
    v = row[col]
    if isinstance(v, str):
        v = v.strip()
        if not v:
            return default
    if cast_type is not None and v is not None:
        try:
            return cast_type(v)
        except Exception:
            return default
    return v


def _parse_date(row, col):
    """Parse date string YYYY-MM-DD or return None."""
    val = _val(row, col)
    if not val:
        return None
    try:
        return pd.to_datetime(val).date()
    except Exception:
        return None


def _parse_datetime(row, col):
    """Parse datetime string or return None."""
    val = _val(row, col)
    if not val:
        return None
    try:
        return pd.to_datetime(val).to_pydatetime()
    except Exception:
        return None


def run_pipeline(
    zip_path: str = 'data/raw/merged_library.zip',
    fallback_dir: str = 'data',
    triggered_by: str = 'system'
) -> dict:
    """
    Execute the full ETL pipeline for all 9 CSV files in foreign-key order.
    Returns a summary report of the import run.
    """
    summary = {
        'total_expected_records': 2173,
        'tables': {},
        'started_at': datetime.utcnow().isoformat(),
        'status': 'completed',
        'errors': []
    }

    # 1. Categories (24)
    summary['tables']['categories'] = _import_categories(zip_path, fallback_dir, triggered_by)

    # 2. Branches (5) - Pass 1 (without manager_id)
    summary['tables']['branches'] = _import_branches_pass1(zip_path, fallback_dir, triggered_by)

    # 3. Employees (11)
    summary['tables']['employees'] = _import_employees(zip_path, fallback_dir, triggered_by)

    # 4. Branches - Pass 2 (update manager_id)
    _update_branches_manager(zip_path, fallback_dir)

    # 5. Books (500)
    summary['tables']['books'] = _import_books(zip_path, fallback_dir, triggered_by)

    # 6. Book Copies (generated from total_copies)
    summary['tables']['book_copies'] = _generate_and_reconcile_copies(zip_path, fallback_dir, triggered_by)

    # 7. Members (1000)
    summary['tables']['members'] = _import_members(zip_path, fallback_dir, triggered_by)

    # 8. Loans (195)
    summary['tables']['loans'] = _import_loans(zip_path, fallback_dir, triggered_by)

    # 9. Fines (90)
    summary['tables']['fines'] = _import_fines(zip_path, fallback_dir, triggered_by)

    # 10. Fine Payments (48)
    summary['tables']['fine_payments'] = _import_fine_payments(zip_path, fallback_dir, triggered_by)

    # 11. Audit Logs (300)
    summary['tables']['audit_logs'] = _import_audit_logs(zip_path, fallback_dir, triggered_by)

    summary['finished_at'] = datetime.utcnow().isoformat()
    return summary


def _import_categories(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'categories.csv')
    batch = ImportBatch(
        table_name='categories',
        source_file='categories.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {c.category_id for c in Category.query.all()}

    for _, r in df.iterrows():
        cid = int(r['category_id'])
        if cid in existing_ids:
            skipped += 1
            continue

        cat = Category(
            category_id=cid,
            name=_val(r, 'name'),
            description=_val(r, 'description'),
            section_code=_val(r, 'section_code'),
        )
        db.session.add(cat)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _import_branches_pass1(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'branches.csv')
    batch = ImportBatch(
        table_name='branches',
        source_file='branches.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {b.branch_id for b in Branch.query.all()}

    for _, r in df.iterrows():
        bid = str(r['branch_id']).strip()
        if bid in existing_ids:
            skipped += 1
            continue

        branch = Branch(
            branch_id=bid,
            manager_id=None,  # deferred to pass 2
            branch_address=_val(r, 'branch_address'),
            contact_no=str(_val(r, 'contact_no')),
        )
        db.session.add(branch)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
        'manager_fk': 'deferred_pass_2'
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _import_employees(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'employees.csv')
    batch = ImportBatch(
        table_name='employees',
        source_file='employees.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {e.emp_id for e in Employee.query.all()}
    existing_usernames = {e.username.lower() for e in Employee.query.all()}

    for _, r in df.iterrows():
        eid = str(r['emp_id']).strip()
        uname = str(r['username']).strip().lower()

        if eid in existing_ids or uname in existing_usernames:
            skipped += 1
            continue

        pos = _val(r, 'position')
        # D11: role mapping (Manager -> admin, others -> librarian)
        role = 'admin' if pos and pos.lower() == 'manager' else 'librarian'

        emp = Employee(
            emp_id=eid,
            emp_name=_val(r, 'emp_name'),
            position=pos,
            role=role,
            salary=_val(r, 'salary', cast_type=Decimal),
            branch_id=str(r['branch_id']).strip(),
            username=str(r['username']).strip(),
            email=str(r['email']).strip(),
            password_hash=str(r['password_hash']).strip(),
            status=_val(r, 'status', default='Active'),
            must_change_password=True,
            created_at=_parse_datetime(r, 'created_at') or datetime.utcnow(),
        )
        db.session.add(emp)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
        'admin_promoted': [r['emp_id'] for _, r in df.iterrows() if str(r.get('position', '')).lower() == 'manager']
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _update_branches_manager(zip_path: str, fallback_dir: str) -> None:
    """Pass 2 for branches: link manager_id now that employees exist."""
    df = _get_csv_stream(zip_path, fallback_dir, 'branches.csv')
    for _, r in df.iterrows():
        bid = str(r['branch_id']).strip()
        mid = _val(r, 'manager_id')
        if mid:
            branch = Branch.query.filter_by(branch_id=bid).first()
            if branch and not branch.manager_id:
                branch.manager_id = str(mid).strip()
    db.session.commit()


def _import_books(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'books.csv')
    batch = ImportBatch(
        table_name='books',
        source_file='books.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {b.book_id for b in Book.query.all()}

    for _, r in df.iterrows():
        bid = int(r['book_id'])
        if bid in existing_ids:
            skipped += 1
            continue

        book = Book(
            book_id=bid,
            isbn=str(r['isbn']).strip(),
            title=_val(r, 'title'),
            author=_val(r, 'author'),
            publisher=_val(r, 'publisher'),
            publication_year=_val(r, 'publication_year', cast_type=int),
            category_id=int(r['category_id']),
            total_copies=int(r['total_copies']),
            available_copies=int(r['available_copies']),
            location_rack=_val(r, 'location_rack'),
            rental_price=_val(r, 'rental_price', cast_type=Decimal),
            source=_val(r, 'source', default='synthetic'),
            created_at=datetime.utcnow(),
        )
        db.session.add(book)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _generate_and_reconcile_copies(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    """
    Generate individual BookCopy records for every book based on total_copies.
    Reconciles copy availability against active/overdue loans in loans.csv.
    """
    loans_df = _get_csv_stream(zip_path, fallback_dir, 'loans.csv')
    active_loans_by_book = (
        loans_df[loans_df['status'].isin(['Active', 'Overdue'])]
        .groupby('book_id')
        .size()
        .to_dict()
    )

    batch = ImportBatch(
        table_name='book_copies',
        source_file='generated_from_books_and_loans',
        status='running',
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_barcodes = {c.barcode for c in BookCopy.query.all()}
    reconciliation_details = []

    for book in Book.query.all():
        # If copies already generated for this book, skip
        existing_copies = BookCopy.query.filter_by(book_id=book.book_id).count()
        if existing_copies >= book.total_copies:
            skipped += existing_copies
            continue

        active_loans_count = active_loans_by_book.get(book.book_id, 0)
        # Reconcile on_loan copies: at least active_loans_count copies must be on_loan
        num_on_loan = max(active_loans_count, book.total_copies - book.available_copies)
        # Cap on_loan at total_copies
        num_on_loan = min(num_on_loan, book.total_copies)

        for i in range(1, book.total_copies + 1):
            barcode = f"BC-{book.book_id:04d}-{i:02d}"
            if barcode in existing_barcodes:
                skipped += 1
                continue

            copy_status = 'on_loan' if i <= num_on_loan else 'available'
            copy = BookCopy(
                book_id=book.book_id,
                barcode=barcode,
                status=copy_status,
                is_synthetic=True,
                acquired_at=datetime.utcnow(),
                created_at=datetime.utcnow()
            )
            db.session.add(copy)
            existing_barcodes.add(barcode)
            inserted += 1

        # Re-sync book available copies
        book.recalculate_availability()
        if active_loans_count > 0:
            reconciliation_details.append({
                'book_id': book.book_id,
                'total_copies': book.total_copies,
                'active_loans': active_loans_count,
                'available_copies': book.available_copies,
            })

    batch.rows_total = inserted + skipped
    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'copies_generated': inserted,
        'copies_skipped': skipped,
        'books_reconciled_with_active_loans': len(reconciliation_details),
        'sample_reconciled': reconciliation_details[:10],
    })
    db.session.commit()
    return {'total': inserted + skipped, 'inserted': inserted, 'skipped': skipped}


def _import_members(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'members.csv')
    batch = ImportBatch(
        table_name='members',
        source_file='members.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {m.member_id for m in Member.query.all()}
    existing_emails = {m.email.lower() for m in Member.query.filter(Member.email.isnot(None)).all()}

    for _, r in df.iterrows():
        mid = int(r['member_id'])
        email = _val(r, 'email')
        if email:
            email = email.lower()

        if mid in existing_ids:
            skipped += 1
            continue

        if email and email in existing_emails:
            skipped += 1
            continue

        m = Member(
            member_id=mid,
            first_name=_val(r, 'first_name'),
            last_name=_val(r, 'last_name'),
            email=email,
            phone=_val(r, 'phone'),
            address=_val(r, 'address'),
            membership_type=_val(r, 'membership_type'),
            join_date=_parse_date(r, 'join_date'),
            expiration_date=_parse_date(r, 'expiration_date'),
            status=_val(r, 'status', default='Active'),
            legacy_member_id=_val(r, 'legacy_member_id'),
            source=_val(r, 'source', default='synthetic'),
            created_at=datetime.utcnow(),
        )
        db.session.add(m)
        if email:
            existing_emails.add(email)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _import_loans(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'loans.csv')
    batch = ImportBatch(
        table_name='loans',
        source_file='loans.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {l.loan_id for l in Loan.query.all()}

    for _, r in df.iterrows():
        lid = int(r['loan_id'])
        if lid in existing_ids:
            skipped += 1
            continue

        loan = Loan(
            loan_id=lid,
            copy_id=None,  # D13: nullable on historical loans without fabricated mappings
            book_id=int(r['book_id']),
            member_id=int(r['member_id']),
            issued_by_emp_id=_val(r, 'issued_by_emp_id'),
            loan_date=_parse_date(r, 'loan_date'),
            due_date=_parse_date(r, 'due_date'),
            return_date=_parse_date(r, 'return_date'),
            status=_val(r, 'status', default='Active'),
            legacy_issued_id=_val(r, 'legacy_issued_id'),
            source=_val(r, 'source', default='synthetic'),
        )
        db.session.add(loan)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
        'copy_id_policy': 'nullable_historical'
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _import_fines(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'fines.csv')
    batch = ImportBatch(
        table_name='fines',
        source_file='fines.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {f.fine_id for f in Fine.query.all()}

    for _, r in df.iterrows():
        fid = int(r['fine_id'])
        if fid in existing_ids:
            skipped += 1
            continue

        fine = Fine(
            fine_id=fid,
            loan_id=int(r['loan_id']),
            member_id=int(r['member_id']),
            fine_amount=_val(r, 'fine_amount', cast_type=Decimal),
            status=_val(r, 'status', default='Pending'),
            issue_date=_parse_date(r, 'issue_date'),
        )
        db.session.add(fine)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _import_fine_payments(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'fine_payments.csv')
    batch = ImportBatch(
        table_name='fine_payments',
        source_file='fine_payments.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {p.payment_id for p in FinePayment.query.all()}

    for _, r in df.iterrows():
        pid = int(r['payment_id'])
        if pid in existing_ids:
            skipped += 1
            continue

        payment = FinePayment(
            payment_id=pid,
            fine_id=int(r['fine_id']),
            payment_date=_parse_date(r, 'payment_date'),
            amount_paid=_val(r, 'amount_paid', cast_type=Decimal),
            payment_method=_val(r, 'payment_method'),
            is_voided=False,
            created_at=datetime.utcnow(),
        )
        db.session.add(payment)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}


def _import_audit_logs(zip_path: str, fallback_dir: str, triggered_by: str) -> dict:
    df = _get_csv_stream(zip_path, fallback_dir, 'audit_logs.csv')
    batch = ImportBatch(
        table_name='audit_logs',
        source_file='audit_logs.csv',
        status='running',
        rows_total=len(df),
        triggered_by=triggered_by
    )
    db.session.add(batch)
    db.session.flush()

    inserted, skipped = 0, 0
    existing_ids = {a.log_id for a in AuditLog.query.all()}

    for _, r in df.iterrows():
        lid = int(r['log_id'])
        if lid in existing_ids:
            skipped += 1
            continue

        log = AuditLog(
            log_id=lid,
            emp_id=_val(r, 'emp_id'),
            action=_val(r, 'action'),
            entity_type=_val(r, 'entity_type'),
            entity_id=str(_val(r, 'entity_id')) if _val(r, 'entity_id') is not None else None,
            timestamp=_parse_datetime(r, 'timestamp'),
            ip_address=_val(r, 'ip_address'),
            details=None,
        )
        db.session.add(log)
        inserted += 1

    batch.rows_inserted = inserted
    batch.rows_skipped = skipped
    batch.rows_error = 0
    batch.status = 'completed'
    batch.finished_at = datetime.utcnow()
    batch.reconciliation_report = json.dumps({
        'total_source': len(df),
        'inserted': inserted,
        'skipped': skipped,
    })
    db.session.commit()
    return {'total': len(df), 'inserted': inserted, 'skipped': skipped}
