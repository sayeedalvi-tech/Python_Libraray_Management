"""
Phase 1: Dataset Audit and Profiling Script
Profiles all nine CSV files: shape, columns, nulls, dtypes, source distribution,
duplicate PKs, referential integrity, and key business-rule checks.
"""
import pandas as pd
import numpy as np
import os
import sys

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')

FILES = {
    'categories':    'categories.csv',
    'books':         'books.csv',
    'members':       'members.csv',
    'employees':     'employees.csv',
    'branches':      'branches.csv',
    'loans':         'loans.csv',
    'fines':         'fines.csv',
    'fine_payments': 'fine_payments.csv',
    'audit_logs':    'audit_logs.csv',
}

PK_COLS = {
    'categories':    'category_id',
    'books':         'book_id',
    'members':       'member_id',
    'employees':     'emp_id',
    'branches':      'branch_id',
    'loans':         'loan_id',
    'fines':         'fine_id',
    'fine_payments': 'payment_id',
    'audit_logs':    'log_id',
}

results = {}

def sep(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

# ── 1. Load and basic profile ──────────────────────────────────
sep("BASIC PROFILE")
dfs = {}
for name, fname in FILES.items():
    path = os.path.join(DATA_DIR, fname)
    if not os.path.exists(path):
        print(f"  [MISSING] {path}")
        sys.exit(1)
    df = pd.read_csv(path, low_memory=False)
    dfs[name] = df
    print(f"\n--- {name} ({fname}) ---")
    print(f"  Rows    : {len(df)}")
    print(f"  Columns : {list(df.columns)}")
    null_counts = df.isnull().sum()
    nulls = null_counts[null_counts > 0]
    if len(nulls):
        print(f"  Nulls   :")
        for col, cnt in nulls.items():
            pct = 100 * cnt / len(df)
            print(f"            {col}: {cnt} ({pct:.1f}%)")
    else:
        print(f"  Nulls   : none")
    if 'source' in df.columns:
        print(f"  Source  : {df['source'].value_counts().to_dict()}")

# ── 2. Duplicate primary keys ──────────────────────────────────
sep("DUPLICATE PRIMARY KEY CHECK")
for name, pk in PK_COLS.items():
    df = dfs[name]
    if pk in df.columns:
        dupes = df[df.duplicated(pk, keep=False)]
        if len(dupes):
            print(f"  [WARN] {name}.{pk} has {len(dupes)} duplicate rows:")
            print(dupes[[pk]].value_counts().head(10).to_string())
        else:
            print(f"  [OK]   {name}.{pk} — no duplicates ({len(df)} unique)")
    else:
        print(f"  [SKIP]  {name} — column '{pk}' not found")

# ── 3. Referential integrity ───────────────────────────────────
sep("REFERENTIAL INTEGRITY CHECK")

# books.category_id → categories.category_id
cat_ids = set(dfs['categories']['category_id'].dropna().astype(int))
book_cats = dfs['books']['category_id'].dropna().astype(int)
orphan_books = book_cats[~book_cats.isin(cat_ids)]
print(f"  books.category_id orphans   : {len(orphan_books)}")

# loans.book_id → books.book_id
book_ids = set(dfs['books']['book_id'].dropna().astype(int))
loan_books = dfs['loans']['book_id'].dropna().astype(int)
orphan_loan_books = loan_books[~loan_books.isin(book_ids)]
print(f"  loans.book_id orphans       : {len(orphan_loan_books)}")

# loans.member_id → members.member_id
member_ids = set(dfs['members']['member_id'].dropna().astype(int))
loan_members = dfs['loans']['member_id'].dropna().astype(int)
orphan_loan_members = loan_members[~loan_members.isin(member_ids)]
print(f"  loans.member_id orphans     : {len(orphan_loan_members)}")

# fines.loan_id → loans.loan_id
loan_ids = set(dfs['loans']['loan_id'])
fine_loans = dfs['fines']['loan_id']
orphan_fine_loans = fine_loans[~fine_loans.isin(loan_ids)]
print(f"  fines.loan_id orphans       : {len(orphan_fine_loans)}")

# fine_payments.fine_id → fines.fine_id
fine_ids = set(dfs['fines']['fine_id'])
pay_fines = dfs['fine_payments']['fine_id']
orphan_pay_fines = pay_fines[~pay_fines.isin(fine_ids)]
print(f"  fine_payments.fine_id orphans: {len(orphan_pay_fines)}")

# branches.manager_id → employees.emp_id  (circular — just report)
emp_ids = set(dfs['employees']['emp_id'])
branch_mgrs = dfs['branches']['manager_id'].dropna()
orphan_mgrs = branch_mgrs[~branch_mgrs.isin(emp_ids)]
print(f"  branches.manager_id orphans : {len(orphan_mgrs)}")

# employees.branch_id → branches.branch_id
branch_ids = set(dfs['branches']['branch_id'])
emp_branches = dfs['employees']['branch_id'].dropna()
orphan_emp_branches = emp_branches[~emp_branches.isin(branch_ids)]
print(f"  employees.branch_id orphans : {len(orphan_emp_branches)}")

# ── 4. Data type / format checks ──────────────────────────────
sep("DATA TYPE & FORMAT CHECKS")

# Dates in loans
loans = dfs['loans']
for col in ['issue_date', 'due_date', 'return_date']:
    if col in loans.columns:
        try:
            parsed = pd.to_datetime(loans[col], errors='coerce')
            bad = parsed.isnull().sum() - loans[col].isnull().sum()
            print(f"  loans.{col}: {bad} unparseable date(s)")
        except Exception as e:
            print(f"  loans.{col}: error — {e}")

# Monetary fields
for tbl, col in [('fines', 'fine_amount'), ('fines', 'amount_paid'),
                 ('fine_payments', 'amount_paid')]:
    if col in dfs[tbl].columns:
        series = pd.to_numeric(dfs[tbl][col], errors='coerce')
        neg = (series < 0).sum()
        bad = series.isnull().sum() - dfs[tbl][col].isnull().sum()
        print(f"  {tbl}.{col}: {neg} negative, {bad} non-numeric")

# Member status values
if 'status' in dfs['members'].columns:
    print(f"  members.status values : {dfs['members']['status'].value_counts().to_dict()}")

# Loan status values
if 'status' in dfs['loans'].columns:
    print(f"  loans.status values   : {dfs['loans']['status'].value_counts().to_dict()}")

# Employee roles
if 'role' in dfs['employees'].columns:
    print(f"  employees.role values : {dfs['employees']['role'].value_counts().to_dict()}")

# Employee status
if 'status' in dfs['employees'].columns:
    print(f"  employees.status      : {dfs['employees']['status'].value_counts().to_dict()}")

# Fine status
if 'status' in dfs['fines'].columns:
    print(f"  fines.status values   : {dfs['fines']['status'].value_counts().to_dict()}")

# ── 5. Business rule checks ────────────────────────────────────
sep("BUSINESS RULE CHECKS")

loans = dfs['loans']
# Due date should be issue_date + 14 days (for source A)
if all(c in loans.columns for c in ['issue_date', 'due_date', 'source']):
    src_a = loans[loans['source'] == 'A'].copy()
    src_a['issue_date_p'] = pd.to_datetime(src_a['issue_date'], errors='coerce')
    src_a['due_date_p']   = pd.to_datetime(src_a['due_date'],   errors='coerce')
    src_a['gap'] = (src_a['due_date_p'] - src_a['issue_date_p']).dt.days
    mismatch = src_a[src_a['gap'] != 14]
    print(f"  Source-A loans with due_date != issue_date+14: {len(mismatch)}")
    if len(mismatch):
        print(mismatch[['loan_id','issue_date','due_date','gap']].head(10).to_string())

# Fines: amount_paid should not exceed fine_amount
fines = dfs['fines']
if all(c in fines.columns for c in ['fine_amount', 'amount_paid']):
    fines_num = fines[['fine_amount','amount_paid']].apply(pd.to_numeric, errors='coerce')
    overpaid = fines_num[fines_num['amount_paid'] > fines_num['fine_amount']]
    print(f"  Fines where amount_paid > fine_amount: {len(overpaid)}")

# Duplicate ISBNs across books
if 'isbn' in dfs['books'].columns:
    isbn_dupes = dfs['books'][dfs['books'].duplicated('isbn', keep=False)]
    print(f"  Duplicate ISBNs in books: {len(isbn_dupes)} rows "
          f"({isbn_dupes['isbn'].nunique()} distinct ISBNs)")
    if len(isbn_dupes):
        print(isbn_dupes[['book_id','isbn','title','source']].to_string())

# ── 6. Summary row count ───────────────────────────────────────
sep("ROW COUNT SUMMARY")
total = 0
expected = {
    'categories': 24, 'books': 500, 'members': 1000, 'employees': 11,
    'branches': 5, 'loans': 195, 'fines': 90,
    'fine_payments': 48, 'audit_logs': 300,
}
for name, df in dfs.items():
    exp = expected[name]
    actual = len(df)
    status = 'OK' if actual == exp else f'MISMATCH (expected {exp})'
    print(f"  {name:<16} : {actual:>4} rows — {status}")
    total += actual
print(f"  {'TOTAL':<16} : {total:>4} rows")

print("\n[AUDIT COMPLETE]")
