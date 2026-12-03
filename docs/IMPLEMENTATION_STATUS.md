# Implementation and Verification Status

## Completed in this pass

- Added database-persisted account/IP login attempt state and normalized
  username lookup.
- Added HttpOnly session cookies and double-submit CSRF validation for browser
  mutations while preserving bearer-token API compatibility.
- Restricted notification mark-read operations and added acknowledgement
  activity auditing.
- Added shared per-camera capture sessions with latest-frame buffering,
  reconnection tracking, and stale-feed health reporting.
- Added actual vehicle YOLO weight loading and `/alpr/vehicles` detection
  diagnostics; missing or unloaded weights remain explicitly reported.
- Added ALPR image scanning and completed-exit idempotent recovery in the Exit
  workflow.

- Fixed exit/payment ordering: a positive-fee exit now remains an active parking
  session and keeps its slot occupied until cash, demo, or provider payment is
  confirmed. Duplicate exit/payment attempts are rejected. No-charge exits can
  finish immediately.
- Added a staff cash-confirmation endpoint and audit event.
- Prevented an OCR result supplied with low confidence or an invalid plate
  structure from creating an entry. Manual entry remains available without an
  OCR confidence value.
- Replaced permanent access-token stream URLs with 60-second, camera-scoped
  stream tickets.
- Added an ALPR capability status endpoint and a truthful missing-model message
  in CCTV Monitor. A plate box is shown only when the detector actually returns
  coordinates.
- Changed seeded cameras with no configured source to `UNKNOWN`, rather than
  claiming they are online.
- Added Dhaka-business-timezone date windows to report summaries, CSV exports,
  and dashboard statistics. CSV cells beginning with spreadsheet formula
  characters are escaped.
- Added Windows MySQL backup and guarded restore scripts. Restore requires a
  pre-restore backup and explicit confirmation. Temporary MySQL credential
  files are restricted to the current Windows user.
- Added regression tests for payment/session safety, low-confidence entry,
  stream ticket scope/expiry, report date windows, and CSV formula escaping.

## Verification run

- XAMPP Apache configuration check: passed; HTTP `200` at `http://localhost/`.
- XAMPP MariaDB: running on the configured port `3302`, data directory
  `C:\xampp\mysql\data_recovered`, `innodb_force_recovery=0`.
- Database check: `smart_parking_db` is accessible; its existing rows and
  tables were retained.
- MySQL backup: created a timestamped SQL dump in the ignored `backups\`
  directory. Verified its database declaration, 16 table definitions, and 14
  data statements. The backup directory ACL disables inheritance and grants
  access to the current Windows user.
- Backend: `32 passed` with `python -m pytest tests -q` from `backend\`.
- Backend Python `compileall`: passed.
- Frontend: `npm run build` passed (TypeScript check plus Vite production build).
- Live API checks: authenticated camera list, ALPR status, and dashboard stats
  all returned HTTP `200` from the virtual-environment backend on port `8001`.
- Live frontend: Vite on port `5173`; its current process is configured to use
  the verified API on port `8001`. Apache on port `80` returned HTTP `200`.
- XAMPP MariaDB is listening on port `3302`.

The test runner reports one upstream Starlette/httpx deprecation warning; it
does not fail the test suite.

Port `8000` was still held by an older backend process using base Python without
the IANA timezone data required for `Asia/Dhaka`; its dashboard stats route
returned HTTP `500`. That listener was not treated as safe to terminate. The
working-tree app is running on port `8001` with the project virtual
environment. See the fallback commands in `docs/WINDOWS_RUNBOOK.md`.

## Not complete / external blockers

- The authentic YOLO26n COCO vehicle checkpoint is present locally as
  `ai-models\vehicle_detector.pt`; it is not plate-trained. The dedicated
  `ai-models\license_plate_detector.pt` checkpoint and authorized evaluation
  dataset remain missing. The worker reports this state instead of fabricating
  plate detections.
- The repository does not yet have parking-space ROI configuration or a
  temporally smoothed camera-occupancy worker. Slot occupancy continues to
  reflect parking transactions and the explicitly labelled sensor simulator;
  it is not inferred from video.
- The built-in webcam worker is operator-controlled through authenticated
  start/stop/status API routes and shares a same-source capture within a
  backend process. Physical webcam ALPR and plate accuracy still require
  genuine weights and representative footage.
- EasyOCR is installed and Bengali/English configuration is present.
  Initialization success does not establish OCR accuracy. Tesseract remains
  optional and its executable/language data are not available in the verified
  environment.
- Live camera hardware and payment/SMS merchant credentials were not available
  for end-to-end testing. Provider callback/production payment operation is
  not certified by the local test suite.
- A production-data restore was not run because it can replace the active
  database. Restore only a trusted backup into a disposable test database
  before relying on a recovery procedure.
- PDF reports, camera-health history, a frontend date-range picker, detection
  image retention controls, and comprehensive audit/search filters remain
  future work.

## Changed files

- `backend/app/api/v1/endpoints/parking.py`
- `backend/app/api/v1/endpoints/payments.py`
- `backend/app/api/v1/endpoints/cameras.py`
- `backend/app/api/v1/endpoints/alpr.py`
- `backend/app/core/security.py`
- `backend/app/core/config.py`
- `backend/app/services/alpr.py`
- `backend/app/services/bootstrap.py`
- `backend/app/services/reporting.py`
- `backend/app/api/v1/endpoints/dashboard.py`
- `backend/app/api/v1/endpoints/reports.py`
- `backend/requirements.txt`
- `backend/.env.example`
- `backend/tests/test_operations_features.py`
- `backend/tests/test_camera_video.py`
- `backend/tests/test_reporting.py`
- `frontend/src/components/CameraSidebar.tsx`
- `frontend/src/pages/Monitor.tsx`
- `frontend/src/pages/Exit.tsx`
- `frontend/src/pages/Dashboard.tsx`
- `scripts/mysql-tools.ps1`
- `scripts/backup_mysql.ps1`
- `scripts/restore_mysql.ps1`
- `.gitignore`
- `docs/IMPLEMENTATION_STATUS.md`
- `docs/WINDOWS_RUNBOOK.md`
- `docs/LIVE_CAMERA_SIDEBAR.md`
