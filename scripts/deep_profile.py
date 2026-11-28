"""Targeted deep-dive profiling for schema design decisions."""
import pandas as pd
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')

def p(name, fname):
    return pd.read_csv(os.path.join(DATA_DIR, fname), low_memory=False)

books    = p('books', 'books.csv')
members  = p('members', 'members.csv')
employees= p('employees', 'employees.csv')
branches = p('branches', 'branches.csv')
loans    = p('loans', 'loans.csv')
fines    = p('fines', 'fines.csv')
pays     = p('fine_payments', 'fine_payments.csv')
logs     = p('audit_logs', 'audit_logs.csv')
cats     = p('categories', 'categories.csv')

print("== BOOKS ==")
print("publication_year range:", books['publication_year'].dropna().astype(int).min(), "-",
      books['publication_year'].dropna().astype(int).max())
print("rental_price sample values:", books['rental_price'].dropna().unique()[:10])
print("total_copies range:", books['total_copies'].min(), "-", books['total_copies'].max())
avail_mismatch = books[books['available_copies'] > books['total_copies']]
print("available > total copies:", len(avail_mismatch))
print("isbn format samples:", books['isbn'].head(3).tolist())
print("location_rack samples:", books['location_rack'].dropna().unique()[:5].tolist())
print("max title len:", books['title'].str.len().max())
print("max author len:", books['author'].str.len().max())
print("max publisher len:", books['publisher'].str.len().max())

print("\n== MEMBERS ==")
print("max first_name len:", members['first_name'].str.len().max())
print("max last_name len:", members['last_name'].dropna().str.len().max())
print("max email len:", members['email'].dropna().str.len().max())
print("max phone len:", members['phone'].dropna().str.len().max())
print("max address len:", members['address'].str.len().max())
print("membership_type values:", members['membership_type'].dropna().unique().tolist())
print("join_date range:", members['join_date'].min(), "-", members['join_date'].max())
print("expiration_date range:", members['expiration_date'].dropna().min(), "-", members['expiration_date'].dropna().max())
print("legacy_member_id samples:", members['legacy_member_id'].dropna().unique()[:5].tolist())

print("\n== EMPLOYEES ==")
print(employees[['emp_id','position','username','branch_id','status']].to_string())
print("password_hash samples (first 30 chars):",
      employees['password_hash'].str[:30].tolist())
print("salary range:", employees['salary'].min(), "-", employees['salary'].max())
print("created_at range:", employees['created_at'].min(), "-", employees['created_at'].max())

print("\n== BRANCHES ==")
print(branches.to_string())

print("\n== LOANS ==")
print("loan_date range:", loans['loan_date'].min(), "-", loans['loan_date'].max())
print("issue vs loan col?", "issue_date" in loans.columns)
print("fines.issue_date samples:", fines['issue_date'].head(3).tolist())
# how do loans map to fines issue_date
print("loans.loan_date samples:", loans['loan_date'].head(3).tolist())
print("issued_by_emp_id unique:", sorted(loans['issued_by_emp_id'].dropna().unique().tolist()))
print("legacy_issued_id samples:", loans['legacy_issued_id'].dropna().unique()[:5].tolist())

# loans per book copy: check book availability vs active loans
active = loans[loans['status'].isin(['Active', 'Overdue'])]
print("Active+Overdue loans:", len(active))
# For books in active loans, does available_copies reflect it?
check = active.merge(books[['book_id','total_copies','available_copies']], on='book_id')
print("Books in active loans with available_copies == 0:", (check['available_copies'] == 0).sum())
print("Books in active loans with available_copies > 0:", (check['available_copies'] > 0).sum())

print("\n== FINES ==")
fines['fine_amount'] = pd.to_numeric(fines['fine_amount'])
print("fine_amount range:", fines['fine_amount'].min(), "-", fines['fine_amount'].max())
print("sum of fine_amount:", fines['fine_amount'].sum())
# distinct fine_amount values - can we infer a rate?
print("distinct amounts:", sorted(fines['fine_amount'].unique()))
# payments per fine
pay_totals = pays.groupby('fine_id')['amount_paid'].sum()
fines_idx = fines.set_index('fine_id')
merged = fines_idx.join(pay_totals).fillna(0)
merged['remaining'] = merged['fine_amount'] - merged['amount_paid']
print("fines fully paid per payments:", (merged['remaining'] <= 0).sum())
print("fines with overpayment:", (merged['remaining'] < 0).sum())
# status vs payments consistency
for status in merged['status'].unique():
    sub = merged[merged['status'] == status]
    print(f"  status={status}: {len(sub)} fines, avg remaining = {sub['remaining'].mean():.2f}")

print("\n== FINE PAYMENTS ==")
print("payment_method values:", pays['payment_method'].value_counts().to_dict())
print("payment_date range:", pays['payment_date'].min(), "-", pays['payment_date'].max())
print("amount_paid range:", pays['amount_paid'].min(), "-", pays['amount_paid'].max())

print("\n== AUDIT LOGS ==")
print("action values:", logs['action'].value_counts().to_dict())
print("entity_type values:", logs['entity_type'].value_counts().to_dict())
print("timestamp range:", logs['timestamp'].min(), "-", logs['timestamp'].max())
print("emp_id values:", sorted(logs['emp_id'].unique().tolist()))
print("ip_address samples:", logs['ip_address'].unique()[:5].tolist())
print("max action len:", logs['action'].str.len().max())

print("\n== CATEGORIES ==")
print(cats.to_string())

print("\n== OVERDUE vs RETURNED date logic ==")
loans['return_date_p'] = pd.to_datetime(loans['return_date'], errors='coerce')
loans['due_date_p'] = pd.to_datetime(loans['due_date'], errors='coerce')
late = loans[(loans['return_date_p'].notna()) & (loans['return_date_p'] > loans['due_date_p'])]
print("Returned after due_date:", len(late))
# are fines only on returned-late or overdue loans?
fined_loans = set(fines['loan_id'])
late_or_overdue = set(late['loan_id']) | set(loans[loans['status'] == 'Overdue']['loan_id'])
print("Fined loans:", len(fined_loans))
print("Fined loans that are late-returned or overdue:", len(fined_loans & late_or_overdue))
print("Fined loans NOT late/overdue:", len(fined_loans - late_or_overdue))
