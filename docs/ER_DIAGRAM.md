# Entity-Relationship Diagram — Library Circulation & Analytics Tracker

Database: `library_analytics_db` (MySQL 9.1) · 11 tables · 13 foreign keys

## Mermaid ER Diagram

```mermaid
erDiagram
    CATEGORIES ||--o{ BOOKS : "classifies"
    BRANCHES ||--o{ EMPLOYEES : "staffs"
    EMPLOYEES ||--o{ BRANCHES : "manages"
    BOOKS ||--o{ BOOK_COPIES : "has copies"
    BOOKS ||--o{ LOANS : "borrowed as"
    BOOK_COPIES |o--o{ LOANS : "physical copy"
    MEMBERS ||--o{ LOANS : "borrows"
    EMPLOYEES |o--o{ LOANS : "issued by"
    LOANS ||--o{ FINES : "penalized by"
    MEMBERS ||--o{ FINES : "owes"
    FINES ||--o{ FINE_PAYMENTS : "settled by"
    EMPLOYEES |o--o{ FINE_PAYMENTS : "collected by"
    EMPLOYEES |o--o{ FINE_PAYMENTS : "voided by"
    EMPLOYEES |o--o{ AUDIT_LOGS : "acted by"

    CATEGORIES {
        int category_id PK
        varchar name UK
        varchar description
        varchar section_code UK
    }
    BRANCHES {
        varchar branch_id PK
        varchar manager_id FK, nullable
        varchar branch_address
        varchar contact_no
    }
    EMPLOYEES {
        varchar emp_id PK
        varchar emp_name
        varchar position
        enum role "admin | librarian"
        decimal salary
        varchar branch_id FK
        varchar username UK
        varchar email UK
        varchar password_hash "never serialized"
        enum status "Active | Inactive | Suspended"
        datetime created_at
    }
    BOOKS {
        int book_id PK
        varchar isbn UK
        varchar title
        varchar author
        varchar publisher
        smallint publication_year "nullable (35)"
        int category_id FK
        smallint total_copies
        smallint available_copies
        varchar location_rack "nullable (35)"
        decimal rental_price "nullable (100)"
        enum source "A | B | synthetic"
    }
    BOOK_COPIES {
        int copy_id PK
        int book_id FK
        varchar barcode UK
        enum status "available|on_loan|retired|lost|repair"
        tinyint is_synthetic
        datetime acquired_at
        datetime retired_at
        datetime created_at
    }
    MEMBERS {
        int member_id PK
        varchar first_name
        varchar last_name "nullable (2)"
        varchar email UK, nullable
        varchar phone "nullable (12)"
        varchar address
        enum membership_type "nullable (12)"
        date join_date
        date expiration_date "nullable (12)"
        enum status "Active | Expired | Suspended"
        varchar legacy_member_id UK, nullable
        enum source "A | B | synthetic"
    }
    LOANS {
        int loan_id PK
        int copy_id FK, nullable "historical"
        int book_id FK
        int member_id FK
        varchar issued_by_emp_id FK, nullable
        date loan_date
        date due_date
        date return_date "nullable (54 open)"
        enum status "Active|Returned|Overdue|Voided"
        varchar legacy_issued_id
        enum source "A | B"
    }
    FINES {
        int fine_id PK
        int loan_id FK
        int member_id FK
        decimal fine_amount "DECIMAL(10,2)"
        enum status "Pending|Partially Paid|Paid|Waived"
        date issue_date
    }
    FINE_PAYMENTS {
        int payment_id PK
        int fine_id FK
        date payment_date
        decimal amount_paid "DECIMAL(10,2)"
        enum payment_method "Cash|Credit Card|Debit Card|Online"
        tinyint is_voided
        datetime voided_at
        varchar voided_by_emp_id FK, nullable
        varchar void_reason
        varchar collected_by_emp_id FK, nullable
        datetime created_at
    }
    AUDIT_LOGS {
        int log_id PK
        varchar emp_id FK, nullable
        varchar action
        varchar entity_type
        varchar entity_id
        datetime timestamp
        varchar ip_address
        text details
    }
    IMPORT_BATCHES {
        int batch_id PK
        varchar table_name
        varchar source_file
        enum status "running|completed|failed|partial"
        int rows_total
        int rows_inserted
        int rows_skipped
        int rows_error
        text reconciliation_report
        datetime started_at
        datetime finished_at
        varchar triggered_by
    }
```

## Foreign Key Inventory (13 total)

| # | Table | Column | References | On delete |
|---|-------|--------|------------|-----------|
| 1 | books | category_id | categories.category_id | RESTRICT |
| 2 | branches | manager_id | employees.emp_id | SET NULL (use_alter) |
| 3 | employees | branch_id | branches.branch_id | RESTRICT |
| 4 | book_copies | book_id | books.book_id | CASCADE |
| 5 | loans | copy_id | book_copies.copy_id | RESTRICT |
| 6 | loans | book_id | books.book_id | RESTRICT |
| 7 | loans | member_id | members.member_id | RESTRICT |
| 8 | loans | issued_by_emp_id | employees.emp_id | SET NULL |
| 9 | fines | loan_id | loans.loan_id | RESTRICT |
| 10 | fines | member_id | members.member_id | RESTRICT |
| 11 | fine_payments | fine_id | fines.fine_id | RESTRICT |
| 12 | fine_payments | collected_by_emp_id | employees.emp_id | SET NULL |
| 13 | fine_payments | voided_by_emp_id | employees.emp_id | SET NULL |
| 14 | audit_logs | emp_id | employees.emp_id | SET NULL |

## Circular Dependency Resolution

`branches.manager_id → employees.emp_id` and `employees.branch_id → branches.branch_id`
form a cycle. It is resolved by:

1. `branches.manager_id` is **nullable** and uses `use_alter=True`, so Alembic
   creates the FK in a separate `ALTER TABLE` step after both tables exist.
2. Import order (Phase 3): insert branches with `manager_id = NULL` → insert
   employees → backfill `branches.manager_id`.
3. ORM relationships use explicit `primaryjoin` + `remote_side` on the Branch
   side, so `Branch.manager` and `Employee.managed_branches` both resolve.

## Unique Constraints

| Table | Column(s) |
|-------|-----------|
| books | isbn |
| book_copies | barcode |
| categories | name |
| categories | section_code |
| employees | username |
| employees | email |
| members | email (nullable-safe) |
| members | legacy_member_id (nullable-safe) |

## Monetary Columns (DECIMAL)

| Table | Column | Type |
|-------|--------|------|
| books | rental_price | DECIMAL(8,2) |
| employees | salary | DECIMAL(10,2) |
| fines | fine_amount | DECIMAL(10,2) |
| fine_payments | amount_paid | DECIMAL(10,2) |
