# Database Setup & Migration Instructions

## Prerequisites

| Requirement | Version | Check |
|------------|---------|-------|
| MySQL Server | 9.1 | `mysql --version` |
| Python | 3.11+ | `python --version` |
| PyMySQL | 1.1.1 | `pip show pymysql` |
| Flask-Migrate | 4.1.0 | `pip show flask-migrate` |

---

## 1. Install dependencies

```bash
cd backend
pip install -r requirements.txt    # (or install manually — see Phase 2 notes)
```

---

## 2. Configure environment

```bash
# Copy the template, then edit
cp .env.example .env
```

Required values in `.env`:

```
DB_HOST=localhost
DB_PORT=3306
DB_NAME=library_analytics_db
DB_USER=root
DB_PASSWORD=<your password>

SECRET_KEY=<long random string>
JWT_SECRET_KEY=<different long random string>

DEFAULT_LOAN_DAYS=14
FINE_PER_DAY=              # Leave blank until Admin configures policy
```

> **Note:** Special characters in DB_PASSWORD (e.g. `@`, `#`) are
> automatically URL-encoded in the connection URI by `urllib.parse.quote_plus`.
> Write the raw password in .env — do not encode it yourself.

---

## 3. Create the MySQL database

```bash
cd backend
python scripts/create_db.py
```

Expected output:
```
Database 'library_analytics_db' ready: ('library_analytics_db',)
```

---

## 4. Apply migrations (create all tables)

```bash
cd backend
flask db upgrade
```

Expected output:
```
INFO  Running upgrade  -> 241915627be2, Phase 2: initial schema - all 11 tables (clean)
```

Verify:
```bash
python scripts/verify_schema.py
```

Expected: `Total domain tables: 11 — [OK] All 11 expected tables present`

---

## 5. Bootstrap the initial administrator

Run **once**, after branches are imported (Phase 3), before going live:

```bash
cd backend
python scripts/bootstrap_admin.py
```

The script will prompt for:
- Full name
- Username (no spaces, lowercase)
- Email address
- Password (min 10 chars, hidden input, confirmed)

It will:
- Assign the first available branch (or use `--branch B001`)
- Hash the password with bcrypt (12 rounds)
- Insert the employee with `role='admin'`
- Never print or log the password

> Only an existing administrator can promote other employees to `admin` via
> the management API (Phase 5+). Do not run this script more than once
> in production unless the initial admin record is lost.

---

## 6. Migration workflow for future schema changes

```bash
# After editing a model:
flask db migrate -m "Brief description of change"

# Review the generated script in migrations/versions/
# Then apply:
flask db upgrade

# To revert the last migration:
flask db downgrade
```

> Always review the auto-generated migration script before applying it.
> Alembic may not detect column type changes or server defaults correctly.

---

## 7. Table reference

| Table | Purpose | Rows (post-import) |
|-------|---------|-------------------|
| categories | Book genres / sections | 24 |
| branches | Physical library branches | 5 |
| employees | Staff + login accounts | 11+ |
| books | Bibliographic titles | 500 |
| book_copies | Individual physical copies | ~1,500 (generated) |
| members | Library patrons | 1,000 |
| loans | Borrowing transactions | 195 |
| fines | Overdue penalties | 90 |
| fine_payments | Fine payment history | 48 |
| audit_logs | Immutable action trail | 300 |
| import_batches | Import run metadata | 9 (one per CSV) |
| alembic_version | Migration tracking | 1 |

---

## 8. Data safety rules (enforced at database level)

| Rule | Enforcement |
|------|-------------|
| No duplicate ISBNs | UNIQUE on books.isbn |
| No duplicate barcodes | UNIQUE on book_copies.barcode |
| No orphan books | FK books.category_id → categories RESTRICT |
| No orphan copies | FK book_copies.book_id → books CASCADE (copy deleted with book) |
| No orphan loans | FK loans.book_id, member_id RESTRICT |
| No orphan fines | FK fines.loan_id RESTRICT |
| No orphan payments | FK fine_payments.fine_id RESTRICT |
| Employee deletion safe | loans.issued_by_emp_id → SET NULL |
| Audit log safe | audit_logs.emp_id → SET NULL |

---

## 9. Troubleshooting

**`Can't connect to MySQL server on 'xxxx@localhost'`**
The DB_PASSWORD contains a special character and the config is not URL-encoding
it. This is handled automatically by `urllib.parse.quote_plus` in
`app/config/settings.py`. Confirm you are using the latest config file.

**`Duplicate key name 'ix_...'`**
Occurs when `flask db upgrade` tries to create a table that already partially
exists. Run `flask db current` to check the applied revision, then
`flask db downgrade base` and `flask db upgrade` to reapply cleanly.

**`AssertionError` on drop_all in tests**
SQLAlchemy's `drop_all()` can fail on `use_alter=True` FK constraints in MySQL.
The test suite uses raw SQL `DROP TABLE` with `FOREIGN_KEY_CHECKS=0` instead.

**`One or more mappers failed to initialize`**
Usually caused by an ambiguous multi-FK relationship. If you add a new FK from
a table that already has another FK to the same target, specify `foreign_keys=`
explicitly on the relationship.
