# Final Remediation Report

| Area | Status | Evidence |
|---|---|---|
| Overnight billing | PASS | Centralized service, policy field, migrations, UI, and 11 focused billing tests. |
| Notification ownership | PASS | Recipient scoping and role-aware acknowledge behavior implemented and tested. |
| Dhaka timezone | PARTIAL | UTC API serialization and Dhaka frontend utilities implemented; historical rows preserved. Full browser verification remains to be run. |
| ALPR threshold | PASS | Centralized `settings.ALPR_CONFIDENCE_THRESHOLD`; no entry-route hardcoded threshold remains. |
| Docker | PARTIAL | Dockerfiles, ignore rules, and runtime environment injection hardened; Docker runtime NOT TESTED. |
| Python environment | PASS | `backend/venv` is the canonical local environment; dependency check passed. |
| Repository privacy | PASS | Eleven tracked plate/upload images removed from Git tracking; files remain locally preserved and ignored. |
| Dependencies | PASS | `pip check` reports no broken requirements; passlib/Starlette deprecation warnings are documented. |
| AI readiness | BLOCKED BY EXTERNAL DEPENDENCY | Models and Tesseract language packs were not provided. |
| Cameras | PARTIAL | Existing video/upload and stream infrastructure remains; real hardware and ROI occupancy remain NOT TESTED. |
| Payments | PARTIAL | Personal-wallet verification and demo flows are implemented and tested; merchant credentials unavailable. |
| MariaDB concurrency | NOT TESTED | Requires disposable `smart_parking_test_*` database. |
