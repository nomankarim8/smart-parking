# Final Release Readiness

**Decision: PARTIAL — limited academic demonstration only.** Automated
regressions are green, but external and real-application acceptance gates
remain open. This is not a production-ready release sign-off.

| Gate | Status | Evidence / release condition |
|---|---|---|
| Backend tests | PASS | Current full run: 111 passed, 4 MariaDB tests skipped because `MYSQL_TEST_DB_NAME` was unset. |
| Camera transaction wiring | PASS | Synthetic ALPR results exercised entry/exit and payment logic against isolated SQLite; this is not real recognition or MariaDB concurrency evidence. |
| Frontend lint/typecheck/build | PASS | ESLint and `tsc -b && vite build` passed. |
| AI readiness diagnostic | PASS | Vehicle model loaded; EasyOCR `bn`/`en` initialized on CPU. |
| Dedicated plate recognition | BLOCKED | Provide licensed plate detector weights and verify against an authorized labeled holdout dataset. |
| OCR accuracy evidence | NOT TESTED | Runtime initialization does not demonstrate Bengali/English plate accuracy. |
| Camera hardware and browser stream | NOT TESTED | Verify actual device, multi-view behavior, reconnect, health, and resource cleanup on deployment hardware. |
| Automatic entry/exit transactions | PARTIAL | Explicit mode and existing-handler integration are tested with synthetic results; genuine plate weights and real-footage acceptance are still missing. |
| Live backend/frontend acceptance | NOT TESTED | Start the application on a safe test database and exercise login, CSRF, protected navigation, parking, payments, notifications, reports, and audit history. |
| Backup and restore | NOT TESTED | Make a verified backup and restore it only into a separate disposable database before sign-off. |
| Docker | NOT TESTED | Docker CLI unavailable; validate Compose, image build, secrets, health, and persistence on a Docker-capable host. |
| Working database safety | PASS | This pass used in-memory SQLite only and did not connect to or alter a working database. |

## Release controls

- Do not package local model weights or secrets unless their licenses and
  distribution permissions are verified. Model weights remain excluded from
  Git.
- Do not enable real traffic processing until a verified plate model and
  authorized camera footage have been validated; the current model checkpoint
  is missing.
- Keep operator review and the existing payment workflow authoritative.
- Configure and run the four MariaDB concurrency tests against a separately
  named disposable test database before making production-readiness claims.
- Complete the untested real-server/browser, backup/restore, camera, and Docker
  gates before making production-readiness claims.

See [`FINAL_END_TO_END_TEST_REPORT.md`](./FINAL_END_TO_END_TEST_REPORT.md),
[`SKIPPED_TEST_ANALYSIS.md`](./SKIPPED_TEST_ANALYSIS.md), and
[`FINAL_AI_ACCEPTANCE_REPORT.md`](./FINAL_AI_ACCEPTANCE_REPORT.md) for
supporting details.
