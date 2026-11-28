# Library Circulation & Analytics Tracker — Project Progress

---

## Decisions Log

| # | Decision | Value | Notes |
|---|----------|-------|-------|
| D1 | DB host | localhost | — |
| D2 | DB port | 3306 | — |
| D3 | DB name | library_analytics_db | — |
| D4 | DB user | root | Credentials in .env only |
| D5 | DB engine | MySQL 9.1 + SQLAlchemy 2.x + PyMySQL | — |
| D6 | Fine rate | **NOT CONFIGURED** | `FINE_PER_DAY` must be set by Admin before any fine can be assessed. App returns a config error if unset. |
| D7 | Loan duration default | 14 days | Configurable via `DEFAULT_LOAN_DAYS` env var |
| D8 | Member login | Not implemented | Out of scope unless separately approved |
| D9 | Credentials storage | `.env` only, never hardcoded | python-dotenv |
| D10 | API versioning | `/api/v1/` prefix on all routes | — |
| D11 | Employee role | Separate `role` ENUM (`admin`\|`librarian`) | `position` column kept unchanged; default = `librarian` |
| D12 | Initial admin | Secure bootstrap script only | No auto-mapping from `position`; promoted by admin API only |
| D13 | Book copies | Generate individual copy records during import | N rows per book; nullable `copy_id` on historical loans |
| D14 | Fine amount_paid | Dynamic via `SUM(fine_payments.amount_paid)` | No denormalized column; `sync_status()` keeps status consistent |

---

## Phase Tracker

| Phase | Description | Status |
|-------|-------------|--------|
| **Phase 1** | Dataset Audit & Profiling | ✅ Complete |
| **Phase 2** | Project scaffold, SQLAlchemy models, Flask-Migrate | ✅ Complete |
| **Phase 3** | Flask REST API, JWT Auth & RBAC, Core CRUD | ✅ Complete (52/52 tests) |
| **Phase 4** | Circulation & Financial Workflows (Loans, Fines, Payments) | ✅ Complete (20/20 tests) |
| **Phase 5** | Dataset import pipeline (9 CSVs → MySQL) | ✅ Complete (5/5 tests) |
| **Phase 6** | Analytics API (Pandas / NumPy / Plotly) | ✅ Complete (8/8 tests) |
| **Phase 7** | Streamlit web frontend (12 pages, REST-only) | ✅ Complete (5/5 tests) |
| **Phase 8** | Tkinter desktop application (13 views, REST-only) | ✅ Complete (8/8 tests) |
| Phase 9 | Integration test suite & End-to-End verification | ⬜ Pending |
| Phase 10 | Docs & deployment instructions | ⬜ Pending |

---

## Phase 1 — Dataset Audit & Profiling

**Completed:** Pre-implementation  
**Scripts:** `scripts/audit_dataset.py`, `scripts/deep_profile.py`

### Pre-flight Checks

| Check | Result |
|-------|--------|
| Python version | 3.11.6 ✅ |
| MySQL Server | 9.1.0 reachable at localhost:3306 ✅ |
| PyMySQL connectivity | Connected successfully ✅ |
| All 9 CSV files present | ✅ |
| SQLite reference artifact | `data/library_merged.db` present — reference only, not used for import |

### Row Count Verification

| Table | Expected | Actual | Status |
|-------|----------|--------|--------|
| categories | 24 | 24 | ✅ |
| books | 500 | 500 | ✅ |
| members | 1,000 | 1,000 | ✅ |
| employees | 11 | 11 | ✅ |
| branches | 5 | 5 | ✅ |
| loans | 195 | 195 | ✅ |
| fines | 90 | 90 | ✅ |
| fine_payments | 48 | 48 | ✅ |
| audit_logs | 300 | 300 | ✅ |
| **Total** | **2,173** | **2,173** | ✅ |

### Primary Key Integrity

All 9 tables: zero duplicate PKs ✅

### Referential Integrity

All foreign key relationships clean — zero orphan rows across all checked paths:
- `books.category_id → categories.category_id` ✅
- `loans.book_id → books.book_id` ✅
- `loans.member_id → members.member_id` ✅
- `fines.loan_id → loans.loan_id` ✅
- `fine_payments.fine_id → fines.fine_id` ✅
- `branches.manager_id → employees.emp_id` ✅ (circular — handled at model level)
- `employees.branch_id → branches.branch_id` ✅

### Source Provenance Summary

| Table | Source A | Source B | Synthetic |
|-------|----------|----------|-----------|
| books | 100 | 35 | 365 |
| members | 239 | 12 | 749 |
| loans | 160 | 35 | — |
| others | all original | — | — |

### Schema Profile (for model design)

#### categories (24 rows)
- Columns: `category_id`, `name`, `description`, `section_code`
- No nulls. All 24 have unique `section_code` (3-char).

#### books (500 rows)
- Columns: `book_id`, `isbn`, `title`, `author`, `publisher`, `publication_year`, `category_id`, `total_copies`, `available_copies`, `location_rack`, `rental_price`, `source`
- Nulls: `publication_year` 35 (7%), `location_rack` 35 (7%), `rental_price` 100 (20%)
- `rental_price` nulls are exclusively Source-A books (no rental price in source A schema)
- `publication_year` range: 1995–2024
- `total_copies` range: 1–8; `available_copies` never exceeds `total_copies` ✅
- ISBN format: custom (`978-xx-xxxx-xx-x`) — store as VARCHAR(20)
- No duplicate ISBNs ✅
- `location_rack` format: `XXX-NN-X` (e.g., `SCI-05-A`) — VARCHAR(20)
- Max field lengths: title 53, author 22, publisher 25

#### members (1,000 rows)
- Columns: `member_id`, `first_name`, `last_name`, `email`, `phone`, `address`, `membership_type`, `join_date`, `expiration_date`, `status`, `legacy_member_id`, `source`
- Nulls: `last_name` 2 (0.2%), `email`/`phone`/`membership_type`/`expiration_date` 12 each (1.2% — all Source-B members), `legacy_member_id` 988 (98.8% — only Source-B members have this)
- `membership_type` values: Senior, Student, Standard, Premium
- `status` values: Active (298), Expired (559), Suspended (143)
- `legacy_member_id` format: `C1xx` (Source-B provenance identifier)
- Max field lengths: first_name 11, last_name 9, email 36, phone 15, address 33

#### employees (11 rows)
- Columns: `emp_id`, `emp_name`, `position`, `salary`, `branch_id`, `username`, `email`, `password_hash`, `status`, `created_at`
- No nulls. All `status = Active`.
- `position` values: Clerk, Assistant, Librarian, Manager
- `password_hash`: bcrypt hashes (`$2b$12$...`) — **never expose via API**
- `salary` range: 40,000–65,000 (DECIMAL)
- **No `role` column in employees.** Role for auth must be inferred from `position` or a separate mapping (see open question below)

#### branches (5 rows)
- Columns: `branch_id`, `manager_id`, `branch_address`, `contact_no`
- **Circular dependency:** `branches.manager_id → employees.emp_id` AND `employees.branch_id → branches.branch_id`
- **Data issue noted:** All 5 branches have manager_id of either E109 or E110 only (Manager-position employees). This is correct per the data.
- `contact_no` stored as large integer — store as VARCHAR(20)

#### loans (195 rows)
- Columns: `loan_id`, `book_id`, `member_id`, `loan_date`, `due_date`, `return_date`, `status`, `issued_by_emp_id`, `legacy_issued_id`, `source`
- **Column name:** `loan_date` (not `issue_date`)
- Nulls: `return_date` 54 (27.7% — open loans), `issued_by_emp_id` 160 (82.1% — Source-A loans), `legacy_issued_id` 160 (82.1%)
- `status` values: Returned (141), Overdue (49), Active (5)
- Active + Overdue = 54 open loans
- `due_date = loan_date + 14 days` holds for all Source-A loans ✅
- 86 loans returned after due_date → all 90 fines attach to late-returned or overdue loans ✅ (zero unexplained fines)
- `legacy_issued_id` format: `IS1xx` (Source-B issued_status IDs)

#### fines (90 rows)
- Columns: `fine_id`, `loan_id`, `member_id`, `fine_amount`, `status`, `issue_date`
- No nulls.
- `fine_amount` range: 0.50–25.00; all amounts are multiples of 0.50 (consistent with a per-day rate)
- Distinct amounts: 0.5, 1.0, 1.5, ... 8.0, 12.0, 15.0, 25.0
- **Cannot infer a unique fine rate** — the amounts suggest variable rates or variable overdue days. FINE_PER_DAY remains unconfigured per D6.
- `status` values: Pending (42), Partially Paid (29), Paid (19)
- Payment vs balance: Paid fines have exactly zero remaining balance ✅; zero overpayments ✅
- `fines.amount_paid` column does NOT exist — payment totals come exclusively from `fine_payments.amount_paid`

#### fine_payments (48 rows)
- Columns: `payment_id`, `fine_id`, `payment_date`, `amount_paid`, `payment_method`
- No nulls.
- `payment_method` values: Debit Card (14), Cash (13), Credit Card (11), Online (10)
- `amount_paid` range: 0.25–8.00
- No overpayments ✅

#### audit_logs (300 rows)
- Columns: `log_id`, `emp_id`, `action`, `entity_type`, `entity_id`, `timestamp`, `ip_address`
- No nulls.
- `action` values: EXPIRE_MEMBERSHIP, UPDATE_BOOK, CREATE_EMPLOYEE, LOGIN, UPDATE_MEMBER, PAY_FINE, RENEW_LOAN, UPDATE_EMPLOYEE, ISSUE_LOAN, RETURN_BOOK, ADD_BOOK
- `entity_type` values: Loan, Member, Book, Employee, Auth, Fine
- `emp_id` range: E101–E110 (10 of 11 employees appear in logs)
- `ip_address`: IPv4 format, internal network ranges (192.168.x.x, 10.0.0.x)
- Max action length: 17 chars

### Data Issues & Decisions Required Before Import

| # | Issue | Severity | Recommendation |
|---|-------|----------|----------------|
| I1 | 45 Active/Overdue loans show `available_copies > 0` for their book, suggesting copy availability is inconsistently tracked | Medium | Recalculate `available_copies` from loan data during import, do not use CSV value blindly |
| I2 | `employees` has no `role` column — only `position` (Clerk, Assistant, Librarian, Manager) | Medium | **Decision needed:** Map `position` to auth roles (Admin/Librarian) or add a `role` column. See open questions. |
| I3 | Branches data has `manager_id` referencing employees — circular FK requires deferred constraints or two-pass insert | Low | Use deferred FK or insert employees first with NULL manager, then update branches, then backfill |
| I4 | `fines` has an `issue_date` column (fine creation date), no direct link to overdue days | Low | Store as-is; do not compute retroactive fine rates |
| I5 | `rental_price` is NULL for all 100 Source-A books | Low | Accept NULLs; `rental_price` is optional per README |
| I6 | 20 Source-B loans marked Overdue with no return record — no fines generated for them | Low | Import as-is per README decision; no retroactive fines |

### Open Questions (Decisions Required Before Phase 3)

**OQ1 — Employee role mapping for auth:**  
The `employees` table has `position` values: Clerk, Assistant, Librarian, Manager.  
The spec defines two auth roles: **Administrator** and **Librarian**.  
Options:
- (a) Add a `role` ENUM column (`admin`, `librarian`) to the employees model, populated from position during import (Manager → admin, others → librarian)
- (b) Derive the role from `position` at login time (no extra column)
- (c) Ask for an explicit mapping table

**Recommendation:** Option (a) — add a `role` column, explicit and extensible. Manager-position employees become `admin`; all others become `librarian`. Confirm before Phase 3.

**OQ2 — Book copies model:**  
The spec requires individual `book_copies` records. The CSV has only `total_copies`/`available_copies` aggregate counts (no individual copy IDs). Options:
- (a) Generate individual copy records during import (copy_id, book_id, status)
- (b) Keep aggregate counts in the books table and use a separate copies table only for new copies going forward

**Recommendation:** Option (a) — generate copy records during import. Each book gets N copies where N = `total_copies`, with the first `total_copies - available_copies` copies marked `on_loan`.

**OQ3 — `fines.amount_paid` column:**  
The fines CSV has no `amount_paid` column. Payment totals must be computed from `fine_payments`. The model should not duplicate this. Confirm: compute `amount_paid` dynamically via a property/query, do not store it on the fines table.

## Phase 2 — Database Schema, Models & Migrations

**Status:** ✅ Complete  
**Migrations applied:**
1. `241915627be2` — initial schema (all 11 tables)
2. `966c734e0a61` — `created_at`/`updated_at` on books, members, book_copies

### Confirmed Decisions Implemented (D11–D14)

- **D11 (Employee role):** `role` ENUM (`admin` / `librarian`) column added, default `librarian`, `position` column unchanged.
- **D12 (Initial admin):** `backend/scripts/bootstrap_admin.py` — interactive, bcrypt-hashed, validates uniqueness, minimum 10-char password. Run once after branches are imported.
- **D13 (Book copies):** `book_copies` table with unique barcode, `status` ENUM (available/on_loan/retired/lost/repair), `is_synthetic` flag. `loans.copy_id` nullable for historical loans; new operational loans must reference an available copy.
- **D14 (Fine aggregation):** `Fine.amount_paid` / `outstanding_amount` are computed properties over `SUM(fine_payments.amount_paid)`. `Fine.sync_status()` aligns status with payment history. No denormalized column.

### Files Created

```
backend/
├── .env / .env.example          # environment configuration (secrets excluded from git)
├── run.py                       # Flask entry point
├── app/
│   ├── __init__.py              # application factory
│   ├── extensions.py            # db / migrate / jwt + naming convention
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py          # env-driven config, URL-encoded DB password
│   ├── models/
│   │   ├── __init__.py         # imports all 11 models
│   │   ├── category.py         # 24 rows target
│   │   ├── branch.py           # circular FK handled (use_alter, remote_side)
│   │   ├── employee.py         # role ENUM, bcrypt hash, position kept
│   │   ├── book.py             # aggregates + recalculate_availability()
│   │   ├── book_copy.py        # barcode, status, is_synthetic
│   │   ├── member.py           # eligibility: Active + not past expiration
│   │   ├── loan.py             # nullable copy_id, overdue helpers
│   │   ├── fine.py             # dynamic payment aggregation
│   │   ├── fine_payment.py     # void support, never hard-delete
│   │   ├── audit_log.py        # INSERT-only audit trail
│   │   └── import_batch.py     # per-file import reconciliation
│   ├── routes/  __init__.py    # (populated in Phase 4+)
│   ├── services/__init__.py    # (populated in Phase 4+)
│   ├── schemas/ __init__.py    # (populated in Phase 4+)
│   └── utils/  __init__.py
├── migrations/
│   └── versions/241915627be2_...py   # initial schema (clean)
├── scripts/
│   ├── create_db.py            # create MySQL database
│   ├── bootstrap_admin.py      # secure initial admin
│   └── verify_schema.py        # schema verification
└── tests/
    ├── conftest.py             # test app/db fixtures
    └── test_phase2_schema.py   # 20 tests
```

### Schema Verification Results

- All 11 tables created in `library_analytics_db` on MySQL 9.1.0 ✅
- Circular FK `branches.manager_id ↔ employees.branch_id` works (tested insert/query both directions) ✅
- Unique constraints enforced: ISBN, username, email, barcode, section_code, name ✅
- DECIMAL(10,2) on all monetary fields ✅
- Composite indexes on (member_id, status), (book_id, status), (entity_type, entity_id) ✅
- ENUMs: employee_role, employee_status, membership_type, member_status, copy_status, loan_status, fine_status, payment_method, data_source, batch_status ✅

### Tests — 20/20 passed

| Suite | Tests | Result |
|-------|-------|--------|
| TestTablesExist | 1 | ✅ |
| TestCircularBranchEmployee | 3 | ✅ |
| TestUniqueConstraints | 4 | ✅ |
| TestMonetaryPrecision | 1 | ✅ |
| TestFinePaymentAggregation | 2 | ✅ |
| TestMemberEligibility | 4 | ✅ |
| TestCopyAvailability | 3 | ✅ |
| TestLoanOverdue | 1 | ✅ |
| TestImportBatch | 1 | ✅ |

2 warnings (SQLAlchemy `Query.get()` deprecation) — cosmetic only.

### Issues Resolved During Phase 2

1. **Password with `@` broke the SQLAlchemy URI** — fixed via `urllib.parse.quote_plus` on DB_PASSWORD.
2. **Duplicate index names on `create_all`** — models had both `index=True` on columns and named `db.Index` in `__table_args__` for the same columns. Resolved: single-column indexes declared with `index=True` only; composite indexes in `__table_args__` only.
3. **Unnamed FK constraint on `branches.manager_id` blocked Alembic** — resolved with a global metadata `naming_convention` in `extensions.py`.
4. **Ambiguous join on `Employee.fine_payments_collected`** (two FKs to employees) — resolved with explicit `foreign_keys='FinePayment.collected_by_emp_id'`.

### Unresolved / Notes for Phase 3

- `books` has two category indexes (`ix_books_category`, `ix_books_category_id`) — harmless redundancy, will be consolidated in a later migration if needed.
- Test DB uses `library_analytics_test`, dropped after each session.

### Source Column Preservation Map (no columns discarded)

Every column from every CSV maps to a database column. Columns with no
natural target are preserved via nullable columns or provenance fields:

| CSV column | DB column | Notes |
|-----------|-----------|-------|
| books.source | books.source | ENUM(A,B,synthetic) |
| members.source | members.source | ENUM(A,B,synthetic) |
| members.legacy_member_id | members.legacy_member_id | unique, nullable |
| loans.source | loans.source | ENUM(A,B) |
| loans.legacy_issued_id | loans.legacy_issued_id | B's IS1xx ids |
| loans.loan_date | loans.loan_date | column name kept (not renamed) |
| books.rental_price | books.rental_price | nullable — A books have no value |
| books.location_rack / publication_year | same | nullable — B books have none |
| audit_logs.entity_id | audit_logs.entity_id | mixed numeric/string, VARCHAR(50) |
| employees.password_hash | employees.password_hash | stored, **excluded from any serialization** |
| fines (no amount_paid col in CSV) | computed property | D14 — dynamic SUM |

### Timestamps

| Table | created_at | updated_at | Rationale |
|-------|-----------|------------|-----------|
| books | ✅ | ✅ | mutable catalog record |
| book_copies | ✅ | ✅ | status changes |
| members | ✅ | ✅ | mutable patron record |
| employees | ✅ (from CSV) | — | account metadata; changes via admin action (audited) |
| loans | — (loan_date) | — | transactional; state changes are audit-logged |
| fines | — (issue_date) | — | financial record |
| fine_payments | ✅ | — | immutable except void (voided_at) |
| audit_logs | — (timestamp) | — | INSERT-only |
| import_batches | started_at / finished_at | — | run metadata |

### ER Diagram

See `docs/ER_DIAGRAM.md` (Mermaid format, full FK inventory, circular
dependency resolution notes).

### Database Setup Instructions

See `docs/DATABASE_SETUP.md` (prerequisites, env config, migration workflow,
bootstrap admin, troubleshooting).

---

## Phase 7 — Streamlit Web Application

**Completed:** Phase 7 Implementation  
**Directory:** `frontend_streamlit/`  
**Tests:** `backend/tests/test_phase7_streamlit.py` (5/5 passed)

- Modern web application communicating exclusively with Flask REST API using `requests`.
- 12 pages with role-aware sidebar navigation:
  1. Login
  2. Dashboard
  3. Book Management
  4. Book Copy Management
  5. Member Management
  6. Circulation (Issue/Return)
  7. Active and Overdue Loans
  8. Fines and Payments
  9. Categories and Branches
  10. Employee Administration (Admin only)
  11. Analytics (Plotly interactive charts)
  12. Audit History
- Session state JWT storage, full CRUD operations, and MySQL persistence.

---

## Phase 8 — Tkinter Desktop Application

**Completed:** Phase 8 Implementation  
**Directory:** `frontend_tkinter/`  
**Tests:** `backend/tests/test_phase8_tkinter.py` (8/8 passed)

- Professional librarian-facing desktop application built with Tkinter / ttk.
- Exclusively communicates with the Flask REST API via `requests.Session` — zero direct MySQL connections.
- 13 structured views:
  1. Login
  2. Dashboard (KPI Cards & quick shortcuts)
  3. Book Management (CRUD, search, pagination)
  4. Book Copy Management (Copy inventory, condition, status updates)
  5. Member Management (Registration, profile updates, status toggles)
  6. Issue Book (Checkout workflow, 14-day default loan duration)
  7. Return Book (Check-in workflow, automated overdue fine calculation)
  8. Active & Overdue Loans (Status filtering, quick return processing)
  9. Fines & Payments (Partial/full payment processing, waiving, fine rate config)
  10. Categories and Branches (Dual-tab management with full CRUD)
  11. Employee Administration (Admin only: staff registration, role management, deactivation)
  12. Analytics (KPI metrics and embedded Matplotlib interactive charts)
  13. Audit History (Paginated immutable activity trail)
- Asynchronous execution worker (`run_async`) prevents UI freezing during network operations.
- Cross-application data consistency verified between Tkinter, Streamlit, and MySQL.

---

## Appendix: File Inventory

```
d:\CDAC\Library_Management\
├── data/
│   ├── categories.csv      (24 rows)
│   ├── books.csv           (500 rows)
│   ├── members.csv         (1,000 rows)
│   ├── employees.csv       (11 rows)
│   ├── branches.csv        (5 rows)
│   ├── loans.csv           (195 rows)
│   ├── fines.csv           (90 rows)
│   ├── fine_payments.csv   (48 rows)
│   ├── audit_logs.csv      (300 rows)
│   ├── library_merged.db   (SQLite reference only)
│   └── README.md
├── scripts/
│   ├── audit_dataset.py
│   └── deep_profile.py
├── docs/
│   ├── PROJECT_PROGRESS.md
│   ├── ER_DIAGRAM.md
│   └── DATABASE_SETUP.md
└── backend/
    ├── .env / .env.example
    ├── run.py
    ├── app/
    │   ├── __init__.py              (factory)
    │   ├── extensions.py            (db, migrate, jwt + naming convention)
    │   ├── config/settings.py
    │   └── models/                  (11 model files)
    ├── migrations/versions/         (241915627be2, 966c734e0a61)
    ├── scripts/                     (create_db, bootstrap_admin, verify_schema)
    └── tests/                       (conftest, test_phase2_schema — 20 tests)
```
