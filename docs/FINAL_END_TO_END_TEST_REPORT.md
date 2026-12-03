# Final End-to-End Test Report

**Overall status: PARTIAL — not a production-readiness certificate.** This
report distinguishes automated tests from real-server, browser, hardware, and
deployment checks.

| Acceptance area | Status | Result / limitation |
|---|---|---|
| Source changes and regression scope | PASS | AI model readiness, OCR, camera manager, health endpoint, training/diagnostic tooling, UI readiness, and focused tests are present in the checkout. |
| Backend regression suite | PASS | 90 passed, 0 skipped after running against the regular test setup and a separate disposable MariaDB database. |
| MariaDB configuration/connectivity | PASS | Configured local MariaDB was reachable at port 3306; server identified as MariaDB 10.11.19. |
| MariaDB concurrency and rollback | PASS | Same-vehicle entry, last-slot competition, failed-entry rollback, and duplicate exit/payment tests passed on an isolated database. |
| Password-rotation TestClient tests | PASS | 3 passed in 2.49s; prior hang was not reproduced. |
| Frontend ESLint | PASS | `npm run lint` passed with zero warnings allowed. |
| TypeScript and production build | PASS | `npm run build` passed, including `tsc -b` and Vite production bundling. |
| `git diff --check` | PASS | No whitespace errors; Git reported line-ending conversion warnings only. |
| FastAPI startup, `/`, `/docs`, live API connectivity | NOT TESTED | No backend server was started for this final run. |
| Browser login/dashboard/refresh/protected routes/logout/session expiry | NOT TESTED | No authenticated browser acceptance session was performed. |
| Browser vehicle entry, exit, payment, notifications, reports, audit | NOT TESTED | These workflows were not exercised through the running frontend in this pass. |
| Cookie and CSRF browser behavior | NOT TESTED | Unit coverage is not equivalent to browser/network acceptance. |
| Database backup and isolated restore | NOT TESTED | No backup or restore was attempted; the working database was left untouched. |
| Camera manager automated behavior | PASS | Unit/integration tests cover shared sessions, cleanup, reconnection, and health reporting. |
| Physical camera/browser stream | NOT TESTED | No physical-device acceptance run; no physical-camera claim is made. |
| AI diagnostics | PASS | Vehicle checkpoint loaded; EasyOCR initialized with Bengali and English on CPU. |
| Plate localization/real plate accuracy | BLOCKED | Dedicated plate weights and authorized labeled evaluation images are missing. |
| Tesseract runtime | BLOCKED | Configured executable is missing; Bengali/English data unavailable. |
| Automatic camera entry/exit | BLOCKED | Persistent automatic workers are not implemented, and plate localization is unavailable. |
| Docker Compose/build/image/health/persistence | NOT TESTED | Docker CLI is unavailable in this environment. |

## Data safety

The MariaDB concurrency run created a fresh `smart_parking_test_*` database,
verified that the name did not already exist, and removed only that database
after testing. The configured working database was not dropped, overwritten,
or used by the concurrency fixture. No backup/restore result is claimed.

## Decision

The code is suitable for a **limited academic demonstration of the tested
manual parking flows and AI readiness diagnostics**, subject to local
configuration. Do not describe this as fully end-to-end accepted or
production-ready until browser workflows, backup/restore, authorized plate
evaluation, camera hardware, and deployment checks are completed.

Detailed readiness evidence is in
[`FINAL_AI_ACCEPTANCE_REPORT.md`](./FINAL_AI_ACCEPTANCE_REPORT.md),
[`SKIPPED_TEST_ANALYSIS.md`](./SKIPPED_TEST_ANALYSIS.md), and
[`FINAL_RELEASE_READINESS.md`](./FINAL_RELEASE_READINESS.md).
