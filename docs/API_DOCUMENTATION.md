# Flask REST API Documentation

Base URL: `http://127.0.0.1:5000/api/v1`  
All protected endpoints require an `Authorization: Bearer <JWT>` header.

---

## 1. Authentication Endpoints (`/auth`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `POST` | `/auth/login` | Public | Authenticates employee; returns JWT access token and user info |
| `POST` | `/auth/logout` | Authenticated | Revokes current JWT token |
| `GET` | `/auth/me` | Authenticated | Returns current authenticated employee profile |

---

## 2. Book & Copy Management (`/books`, `/copies`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/books` | Authenticated | List books with search (`q`), category filter, pagination |
| `GET` | `/books/<id>` | Authenticated | Retrieve book details and copy summary |
| `POST` | `/books` | Authenticated | Create a new book; auto-generates `total_copies` physical copies |
| `PATCH` | `/books/<id>` | Authenticated | Update book details (title, author, category, rental price) |
| `DELETE` | `/books/<id>` | Admin only | Safe delete book (fails if active loans exist) |
| `GET` | `/books/<id>/copies` | Authenticated | List individual copies for a book |
| `POST` | `/books/<id>/copies` | Authenticated | Add additional physical copies |
| `GET` | `/copies/<id>` | Authenticated | Get copy status and history |
| `PATCH` | `/copies/<id>` | Authenticated | Update copy status (`available`, `repair`, `lost`, `retired`) |

---

## 3. Member Directory (`/members`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/members` | Authenticated | Search and list members with pagination |
| `GET` | `/members/<id>` | Authenticated | Get member profile and borrowing eligibility |
| `POST` | `/members` | Authenticated | Register new member |
| `PATCH` | `/members/<id>` | Authenticated | Update member profile |
| `POST` | `/members/<id>/deactivate` | Authenticated | Suspend member account |
| `POST` | `/members/<id>/reactivate` | Authenticated | Reactivate suspended member |
| `DELETE` | `/members/<id>` | Admin only | Delete member if no active loans/fines exist |

---

## 4. Circulation Workflows (`/loans`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `POST` | `/loans/issue` | Authenticated | Issue an available book copy to an active member |
| `POST` | `/loans/<id>/return` | Authenticated | Return book; calculates overdue days and fines dynamically |
| `GET` | `/loans` | Authenticated | List loans; filters for `status` and `overdue_only=true` |
| `GET` | `/loans/<id>` | Authenticated | Detailed loan information with copy and borrower data |

---

## 5. Fines & Financial Desk (`/fines`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/fines` | Authenticated | List fines with status filtering (`Pending`, `Paid`, `Waived`) |
| `GET` | `/fines/<id>` | Authenticated | Get fine details and payment history |
| `POST` | `/fines` | Authenticated | Create manual fine (e.g. damaged book penalty) |
| `POST` | `/fines/<id>/payments` | Authenticated | Record payment (Cash, Credit Card, Debit Card, Online) |
| `POST` | `/fines/<id>/waive` | Authenticated | Waive remaining fine balance |
| `GET` | `/fines/config` | Authenticated | Get configured `FINE_PER_DAY` |
| `PATCH` | `/fines/config` | Admin only | Update `FINE_PER_DAY` rate |

---

## 6. Categories & Branches (`/categories`, `/branches`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/categories` | Authenticated | List all book genres/categories |
| `POST` | `/categories` | Admin only | Create new category (`name`, `section_code`) |
| `PATCH` | `/categories/<id>` | Admin only | Update category |
| `DELETE` | `/categories/<id>` | Admin only | Delete unused category |
| `GET` | `/branches` | Authenticated | List library branch locations |
| `POST` | `/branches` | Admin only | Create branch location |
| `PATCH` | `/branches/<id>` | Admin only | Update branch details |
| `DELETE` | `/branches/<id>` | Admin only | Delete unused branch |

---

## 7. Employee Administration (`/employees`)

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `GET` | `/employees` | Authenticated | List staff with role and branch info |
| `POST` | `/employees` | Admin only | Register new employee (`admin` or `librarian`) |
| `PATCH` | `/employees/<id>` | Admin only | Update employee info |
| `PUT` | `/employees/<id>/role` | Admin only | Promote or change role (`admin`/`librarian`) |
| `POST` | `/employees/<id>/deactivate` | Admin only | Deactivate employee login |
| `DELETE` | `/employees/<id>` | Admin only | Delete inactive employee |

---

## 8. Analytics Engine (`/analytics`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/analytics/overview` | Global KPIs (titles, copies, loans, fines, members) |
| `GET` | `/analytics/circulation-trends`| Monthly circulation volume, return rates, average durations |
| `GET` | `/analytics/catalog` | Category distribution, top authors, top borrowed titles |
| `GET` | `/analytics/members` | Demographics, borrower penetration, active ratio |
| `GET` | `/analytics/fines-payments` | Assessments, collections, payment method distribution |
| `GET` | `/analytics/data-quality` | Source provenance split, null counts audit, import batches |

---

## 9. Audit History (`/audit`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/audit` | Paginated immutable activity ledger with table and action filters |
