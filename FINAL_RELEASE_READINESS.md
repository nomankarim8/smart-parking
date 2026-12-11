# Final Release Readiness

## Verified
 
- Latest backend regression: **117 passed, 4 skipped**. The four MariaDB tests
  require a disposable `MYSQL_TEST_DB_NAME`; see
  [SKIPPED_TEST_ANALYSIS.md](SKIPPED_TEST_ANALYSIS.md).
- Frontend ESLint, TypeScript check, and production build pass.
- Real built-in webcam index 0 opened, returned an annotated MJPEG frame, and
  was released on stop. No vehicle was detected in the sampled frame.
- Detection-only ENTRY/EXIT behavior, server-held operator confirmation,
  invalid/corrected plate handling, transaction audit metadata, and camera
  lifecycle are covered by automated tests using mocked inference and
  isolated SQLite.
- Earlier 2026-12-01 acceptance evidence covers the browser auth/CSRF flow,
  parking/payment/report/audit operations, database backup/restore, and a
  separate MariaDB integration run. Those flows were not repeated in this
  webcam-focused run.

## Remaining limitations

- Docker runtime: NOT TESTED.
- Vehicle model is loaded on CPU; the separate license-plate model is missing.
- EasyOCR Bengali/English language entries are available, but its reader was
  not initialized during the readiness diagnostic; Tesseract is unavailable.
- Real plate detection, OCR accuracy, and transaction accuracy: NOT TESTED.
- MariaDB concurrency: not rerun; four tests skipped in the latest run.
- Official bKash/Nagad merchant and SMS flows: BLOCKED BY EXTERNAL DEPENDENCY.
- Production HTTPS, reverse proxy, and external immutable audit retention:
  NOT VERIFIED.

## Release classification

**ACADEMIC DEMO READY**

The project is suitable for a controlled academic demonstration using manual
plate entry, configured local data, and clearly labelled demo/simulation
features. It is not claimed to be a production-verified deployment.
