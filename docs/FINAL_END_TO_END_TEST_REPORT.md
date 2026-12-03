# Final End-to-End Test Report

**Overall status: PARTIAL — not a production-readiness certificate.** This
report distinguishes automated tests from real-server, browser, hardware, and
deployment checks.

| Acceptance area | Status | Result / limitation |
|---|---|---|
| Source changes and regression scope | PASS | AI model readiness, OCR, camera manager, health endpoint, training/diagnostic tooling, UI readiness, and focused tests are present in the checkout. |
| Backend regression suite | PASS | Current `python -m pytest -q -rs`: 111 passed, 4 skipped. All four skips are MariaDB concurrency tests because `MYSQL_TEST_DB_NAME` was not configured. |
| MariaDB configuration/connectivity | NOT TESTED | No MariaDB connection was made in this pass because `MYSQL_TEST_DB_NAME` was unset. |
| MariaDB concurrency and rollback | NOT TESTED | Same-vehicle, last-slot, rollback, and duplicate-payment MariaDB tests skipped because the disposable test database variable was absent. |
| Camera transaction integration | PASS | Six tests used synthetic high-confidence ALPR results and isolated SQLite to exercise car/motorcycle entry, duplicate suppression, capacity rollback, blacklist enforcement, pending exit payment, and authorized cash confirmation. These do not measure AI accuracy or MariaDB locking. |
| Password-rotation TestClient tests | PASS | 3 passed in 2.49s; prior hang was not reproduced. |
| Frontend ESLint | PASS | `npm run lint` passed with zero warnings allowed. |
| TypeScript and production build | PASS | `npm run build` passed, including `tsc -b` and Vite production bundling. |
| `git diff --check` | PASS | No whitespace errors; Git reported line-ending conversion warnings only. |
| FastAPI startup, `/`, `/docs`, live API connectivity | NOT TESTED | No backend server was started for this final run. |
| Browser login/dashboard/refresh/protected routes/logout/session expiry | NOT TESTED | No authenticated browser acceptance session was performed. |
| Browser vehicle entry, exit, payment, notifications, reports, audit | NOT TESTED | These workflows were not exercised through the running frontend in this pass. |
| Cookie and CSRF browser behavior | NOT TESTED | Unit coverage is not equivalent to browser/network acceptance. |
| Database backup and isolated restore | NOT TESTED | No backup or restore was attempted; the working database was left untouched. |
| Camera manager and worker automated behavior | PASS | Unit/integration tests cover same-source capture sharing, mocked worker start/stop, cleanup, reconnection, API controls, and status reporting. |
| Physical camera/browser stream | NOT TESTED | No physical-device acceptance run; no physical-camera claim is made. |
| AI diagnostics | PASS | Vehicle checkpoint loaded; EasyOCR initialized with Bengali and English on CPU. |
| Plate localization/real plate accuracy | BLOCKED | Dedicated plate weights and authorized labeled evaluation images are missing. |
| Tesseract runtime | BLOCKED | Configured executable is missing; Bengali/English data unavailable. |
| Automatic camera entry/exit transactions | PARTIAL | Explicit mode, confidence/validation gates, and existing parking/payment handler integration are implemented and covered with synthetic results. Real execution is blocked by the missing verified plate model and untested footage. |
| Docker Compose/build/image/health/persistence | NOT TESTED | Docker CLI is unavailable in this environment. |

## Data safety

No MariaDB connection was made in this pass because `MYSQL_TEST_DB_NAME` was
unset. Camera-transaction tests used an in-memory SQLite database. No working
database was accessed or changed. No backup/restore result is claimed.

## Decision

The code is suitable for a **limited academic demonstration of the tested
manual flows and camera transaction wiring**, subject to local configuration.
Do not describe real camera automation as operational or the project as
production-ready until a licensed plate model, authorized footage, MariaDB
concurrency, browser workflows, backup/restore, and deployment checks pass.

Detailed readiness evidence is in
[`FINAL_AI_ACCEPTANCE_REPORT.md`](./FINAL_AI_ACCEPTANCE_REPORT.md),
[`SKIPPED_TEST_ANALYSIS.md`](./SKIPPED_TEST_ANALYSIS.md), and
[`FINAL_RELEASE_READINESS.md`](./FINAL_RELEASE_READINESS.md).
