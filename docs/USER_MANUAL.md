# Library Management System — User Manual

This manual explains how librarians and administrators interact with the system using both the **Streamlit Web Portal** and the **Tkinter Desktop Application**.

---

## 1. Authentication & Role Privileges

- **Administrator**: Full access to all circulation functions, catalog management, branch/category settings, fine rate configuration, employee administration, and deletion privileges.
- **Librarian**: Access to day-to-day operations including catalog browsing, book creation/editing, member management, book issue/return, fine collections, analytics, and audit logs. Employee administration and destructive deletions are restricted.

---

## 2. Circulation Workflows

### Issuing a Book
1. Navigate to **Issue Book** (or **Circulation** in Streamlit).
2. Enter the **Member ID** of the borrower.
3. Enter the **Book Copy ID** (physical copy with status `available`).
4. Set loan duration (defaults to **14 days**).
5. Click **Confirm & Issue Book**.
6. The system verifies:
   - Member account is `Active` and membership has not expired.
   - The selected copy is currently available (not on loan or in repair).
7. Upon creation, copy status automatically changes to `on_loan`.

### Returning a Book
1. Navigate to **Return Book**.
2. Enter the **Loan ID** (or select from **Active & Overdue Loans**).
3. Click **Process Book Return**.
4. The system automatically:
   - Sets the loan status to `Returned` and records `return_date`.
   - Reverts the book copy status to `available`.
   - Computes overdue days past the due date.
   - If overdue and `FINE_PER_DAY` is set, generates an automated fine.

---

## 3. Fines & Payment Processing

1. Navigate to **Fines & Payments**.
2. View pending fines and outstanding balances.
3. To collect payment:
   - Select the fine.
   - Click **Record Payment**.
   - Enter payment amount (partial or full) and choose payment method (`Cash`, `Credit Card`, `Debit Card`, `Online`).
   - The system prevents overpayments. When fully paid, status updates to `Paid`.
4. To waive a fine:
   - Select fine, click **Waive Fine**, and confirm. Outstanding balance becomes zero and status updates to `Waived`.

---

## 4. Book & Copy Management

1. **Books View**: Search by title, author, or ISBN.
   - Click **Add Book** to create a new title. Specifying initial copies automatically generates physical barcode records.
   - Click **Edit Book** to adjust metadata.
2. **Book Copies View**:
   - Filter copies by Book ID.
   - Update copy maintenance status to `repair`, `lost`, `retired`, or `available`.

---

## 5. Member Management

1. **Members View**:
   - Register new members with name, email, phone, and membership type (`Student`, `Standard`, `Senior`, `Premium`).
   - Toggle account status between `Active` and `Suspended`.
   - Search members in real time.

---

## 6. Analytics & Reports

Navigate to **Analytics** to view live interactive dashboards:
- **Circulation Trends**: Monthly volume of loans vs returns.
- **Financial Performance**: Collection rates and payment method breakdown.
- **Member Engagement**: Active borrower penetration rate and demographic split.
- **Data Quality**: Audit of source provenance and ETL import batches.
