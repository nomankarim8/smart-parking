# Final End-to-End Test Report

Updated: 2026-12-03
 
The browser, database backup/restore, and XAMPP MariaDB results below are from
the earlier 2026-12-01 acceptance pass unless explicitly called out as
current. The latest webcam integration regression and hardware check are
recorded separately in this update.
 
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
| Backend suite | PARTIAL | Latest run: 117 passed, 4 skipped because `MYSQL_TEST_DB_NAME` was unset. Earlier acceptance recorded 78 passing with MariaDB enabled. |
| Password-rotation TestClient | PASS | Existing focused tests passed; no hang reproduced. |
| MariaDB same-vehicle entry | PARTIAL | Earlier acceptance recorded a pass; skipped in the latest run because no disposable test database was configured. |
| MariaDB last-slot competition | PARTIAL | Earlier acceptance recorded a pass; skipped in the latest run because no disposable test database was configured. |
| MariaDB duplicate exit/payment | PARTIAL | Earlier acceptance recorded a pass; skipped in the latest run because no disposable test database was configured. |
| Transaction rollback constraint | PARTIAL | SQLite/isolated transaction tests passed; the MariaDB rollback test was skipped in the latest run. |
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
| Camera/video tests | PASS | Latest backend suite includes the webcam/camera tests; all passed. |
| Built-in webcam lifecycle | PASS | Real device index 0 opened, emitted an annotated MJPEG frame, then stopped with camera health offline. |
| Real vehicle/plate detection | PARTIAL | One real frame was processed with status `NO_VEHICLE_DETECTIONS`; plate detector checkpoint is missing. No detection/accuracy is claimed. |
| AI diagnostic | PARTIAL | Vehicle YOLO model loaded on CPU; plate model is `MODEL_MISSING`; EasyOCR `bn`/`en` language entries are available but the reader was not initialized. Tesseract is missing. |
| Operator-confirmed webcam action | PASS | Automated tests cover the server-held candidate endpoint, corrected/invalid plate handling, and `MANUAL_CONFIRMED` audit metadata using isolated SQLite. |
| Database backup | PASS | Timestamped table-only SQL backup was created. |
| Isolated restore | PASS | 19 source tables/19 restored tables, with matching user/payment counts. |
| Docker | NOT TESTED | Docker executable is unavailable. |
| External/other cameras | NOT TESTED | Only the configured built-in webcam index 0 was probed. |
| Real AI accuracy | NOT TESTED | No plate checkpoint or representative labeled footage; the webcam frame contained no vehicle detection. |
| Merchant SMS/provider flows | NOT TESTED | No approved credentials or public callback were available. |

## Runtime limitation

The live MariaDB data directory did not contain `smart_parking_db` at the start
of the acceptance pass. The missing database was created without dropping or
overwriting any existing database. No existing account credentials were
available, so password bootstrap and browser login used a temporary local
acceptance credential that was deleted after testing.
 