# Dataset ETL & MySQL Import Report

## 1. Executive Summary

The dataset import pipeline (`backend/app/services/etl_service.py` / `backend/scripts/import_dataset.py`) extracts and ingests raw library datasets from `data/raw/merged_library.zip` (fallback `data/*.csv`) into the production MySQL database. All operations follow strict foreign-key dependency order with duplicate prevention, provenance preservation, and idempotent execution.

---

## 2. Ingestion Counts & Verification

| # | Entity / File | Expected Records | Imported Records | Verification Status | Notes |
|---|---------------|-----------------:|-----------------:|:-------------------:|-------|
| 1 | Branches (`branches.csv`) | 5 | 5 | ✅ Verified | Root dependency |
| 2 | Employees (`employees.csv`) | 11 | 11 | ✅ Verified | Assigned to valid branches |
| 3 | Categories (`categories.csv`) | 24 | 24 | ✅ Verified | Genres and section codes |
| 4 | Books (`books.csv`) | 500 | 500 | ✅ Verified | Preserves ISBN and authors |
| 5 | Book Copies (Generated) | — | 1,488 | ✅ Verified | Generated from `total_copies` |
| 6 | Members (`members.csv`) | 1,000 | 1,000 | ✅ Verified | Borrowers and contacts |
| 7 | Loans (`loans.csv`) | 195 | 195 | ✅ Verified | Active and historical loans |
| 8 | Fines (`fines.csv`) | 90 | 90 | ✅ Verified | Linked to loans |
| 9 | Payments (`fine_payments.csv`)| 48 | 48 | ✅ Verified | Linked to fines |
| 10| Audit Logs (`audit_logs.csv`)| 300 | 300 | ✅ Verified | System activity trail |
| **Total** | **Source CSV Records** | **2,173** | **2,173** | **✅ 100% Verified** | **Zero missing rows** |

---

## 3. Copy Reconciliation & Historical Loans

- For the 500 catalog books, physical copy records (1,488 copies) were synthesized to support individual copy tracking.
- Historical loans retain their valid member relationships, borrow dates, and due dates without fabricating artificial copy links where historical data was absent.
- Operational loans created via REST API strictly attach to individual available copy records.

---

## 4. Idempotency & Provenance Tracking

- Rerunning the import script does not create duplicate records; unique primary keys, barcodes, ISBNs, and business constraints are honored.
- Every imported entity retains its source provenance flag (`A`, `B`, or `synthetic`) for auditability.
