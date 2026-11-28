# Merged Library Management Data

Dataset A (CSV files) is the base schema. Dataset B (zip: books, members, issued_status,
return_status, employees, branch) was mapped into it. Every row has a `source` column (A or B).

| Table | Rows | Notes |
|---|---|---|
| categories | 24 | A's 20 + 4 new (Horror, Classic, Literary Fiction, Dystopian) |
| books | 500 | A's 100 + B's 35 (book_id 101-135) + 365 synthetic (136-500). New `rental_price` column (empty for A's books) |
| members | 1000 | A's 239 + B's 12 (member_id 240-251) + 749 synthetic (252-1000). `legacy_member_id` keeps B's C1xx id |
| loans | 195 | A's 160 + B's 35 (loan_id 161-195). New `issued_by_emp_id`, `legacy_issued_id` |
| employees | 11 | Staff and login accounts in one table (replaces `users`): B's employee fields plus username, email, password_hash, status, created_at |
| branches | 5 | From B (branch_id, manager_id, address, contact_no) |
| fines, fine_payments, audit_logs | 90 / 48 / 300 | From A, unchanged |

## Mapping decisions
- B books: category text mapped to category_id; copies set to 1 (available = 1 if status 'yes', else 0); publication_year and location_rack left empty.
- B members: name split into first/last (single names leave last_name empty); status set to Active; email, phone, membership_type, expiration_date empty (B has none).
- B loans: book_id looked up by ISBN; due_date = issue date + 14 days (matches A's loan period); return_date from return_status; status = Returned if returned, otherwise Overdue.

## Things to review
- 3 return records (IS101, IS103, IS105) point to issues not present in B's issued_status, so they were dropped.
- 20 of B's loans have no return record (2024 loans), so they are marked Overdue. No fines were generated for them or for late B returns.
- There is no separate `users` table: employees and users are one table (`employees`). Members have no login accounts and no `user_id`.
- Employee usernames and emails were generated from their names (firstname.lastname@librarynet.edu). Password hashes and created_at values were reused from the old librarian accounts in order; E111 has a new placeholder hash and created_at.
- audit_logs now uses `emp_id` instead of `user_id`; entity_type `User` became `Employee` (entity_id = numeric part of emp_id, e.g. 103 for E103) and CREATE_USER/UPDATE_USER became CREATE_EMPLOYEE/UPDATE_EMPLOYEE. The mapping of old log actors to employees is arbitrary, not historical.
- Two B titles appear twice with different ISBNs (1984, The Road); both kept.

## Synthetic data
Rows with source = `synthetic` are randomly generated (seed 42) to bulk up the project data: invented titles, authors, names, emails, phones, addresses and placeholder password hashes. They follow the patterns of the original data (ISBN and rack formats, 1-year memberships, valid category links). Do not treat them as real records. No loans or fines were generated for them.
