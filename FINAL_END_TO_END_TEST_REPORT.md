# Final End-to-End Test Report

Date: 2026-12-01

## Overall classification

**ACADEMIC DEMO READY** with external integrations explicitly not verified.

## Environment

- Backend: FastAPI on `http://127.0.0.1:8000`
- Frontend: Vite on `http://localhost:5173`
- Database: XAMPP MariaDB on port `3306`
- Python environment: `backend/venv`
- Docker CLI: unavailable

## Acceptance results

| Area | Status | Evidence |
|---|---|---|
| Source diff/remediation review | PASS | Reported authentication, notification, camera, ALPR, exit, and theme changes were present in source. |
| Backend suite | PASS | 78 tests passed with MariaDB integration enabled. |
| Password-rotation TestClient | PASS | Existing focused tests passed; no hang reproduced. |
| MariaDB same-vehicle entry | PASS | Three real MariaDB concurrency tests passed. |
| MariaDB last-slot competition | PASS | One entry succeeded and the competing entry was rejected. |
| MariaDB duplicate exit/payment | PASS | Duplicate exit test confirmed one payment record. |
| Transaction rollback constraint | PASS | Existing SQLite constraint rollback test passed; MariaDB concurrent tests passed. |
| FastAPI root/docs/health | PASS | Root, `/docs`, and `/health` responded; database status was connected. |
| Frontend startup/API connectivity | PASS | Vite returned HTTP 200 and loaded live dashboard APIs. |
| Login form/password rotation | PASS | Temporary account completed login and enforced password rotation. |
| Page refresh/protected navigation | PASS | `/vehicles` loaded and remained protected after reload. |
| HttpOnly auth cookie | PASS | Authentication cookie was not readable through `document.cookie`. |
| CSRF cookie/protection | PASS | Readable CSRF cookie was present; mutation without the header returned 403. |
| Logout | PASS | Authenticated logout returned 200 and cleared browser cookies. |
| Vehicle creation | PASS | Browser-origin API accepted a new vehicle. |
| Parking entry/slot allocation | PASS | Entry allocated slot B01. |
| Positive billing | PASS | A 180-minute session calculated gross/net ৳60. |
| Cash payment confirmation | PASS | Cash confirmation returned PAID and a receipt. |
| Notifications | PASS | Four notification records were visible through the authenticated API. |
| Reports | PASS | Report summary showed entered=1, exited=1, and revenue=60. |
| Audit history | PASS | Eight audit records were returned. |
| Camera/video tests | PASS | Nine camera/video tests passed. |
| AI diagnostic | PASS | Plate and vehicle weights missing; Tesseract and Bengali data unavailable. |
| Database backup | PASS | Timestamped table-only SQL backup was created. |
| Isolated restore | PASS | 19 source tables/19 restored tables, with matching user/payment counts. |
| Docker | NOT TESTED | Docker executable is unavailable. |
| Physical camera | NOT TESTED | No physical camera or hardware feed was available. |
| Real AI footage | NOT TESTED | No trained weights or representative footage were available. |
| Merchant SMS/provider flows | NOT TESTED | No approved credentials or public callback were available. |

## Runtime limitation

The live MariaDB data directory did not contain `smart_parking_db` at the start
of the acceptance pass. The missing database was created without dropping or
overwriting any existing database. No existing account credentials were
available, so password bootstrap and browser login used a temporary local
acceptance credential that was deleted after testing.
