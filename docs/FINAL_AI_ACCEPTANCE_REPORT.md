# Final AI acceptance report

**Scope:** source inspection, focused ALPR tests, the complete backend suite,
and isolated MariaDB integration tests in the current local checkout. This is
not a production or physical-camera acceptance certificate.

| Item | Status | Evidence / limitation |
|---|---|---|
| Bangla digit and selected class normalization | PASS | Parser tests cover the requested Bengali examples and canonical output. |
| English example normalization | PASS | Parser regression tests cover both supplied English examples. |
| EasyOCR Bengali/English configuration | PASS | EasyOCR 1.7.2 is installed and its package configuration includes Bengali; source now requests `en` and `bn`. Reader model initialization is lazy and not verified here. |
| Raw OCR preservation and confidence gating | PASS | Focused unit test verifies original OCR text remains unchanged and low confidence stays manual. |
| Backend regression suite | PASS | 84 backend tests passed with no skips; two dependency deprecation warnings remain. |
| MariaDB same-vehicle and last-slot concurrency | PASS | Both ran against a fresh disposable `smart_parking_test_*` database. |
| MariaDB failed-entry rollback | PASS | A failed no-slot entry left no new vehicle or active record. |
| MariaDB duplicate exit/payment | PASS | Concurrent duplicate exit created one payment; the second request was rejected. |
| Vehicle detector weights | BLOCKED | `ai-models` has no weights; vehicle detection is unavailable. |
| Plate detector weights | BLOCKED | `ai-models` has no weights; automatic plate localization is unavailable. |
| Tesseract and `ben`/`eng` data | BLOCKED | Diagnostic returned `TesseractNotFoundError`; no language data was available. |
| EasyOCR runtime inference | NOT TESTED | No OCR model assets were intentionally downloaded or initialized. |
| Actual Bengali plate images | NOT TESTED | No labeled plate-image dataset was found or run. |
| Actual English plate images | NOT TESTED | No labeled plate-image dataset was found or run. |
| Camera hardware / multi-view capture | NOT TESTED | No physical camera was available. Demo video is simulation only. |
| Automatic camera entry / exit | BLOCKED | No background tracking/entry or exit worker is implemented; detector weights are missing. Existing image-assisted entry and operator checkout remain available. |
| MariaDB automatic-camera-entry concurrency | NOT TESTED | No automatic camera worker exists to exercise; manual/image-assisted entry concurrency passed. |
| Dashboard camera section removal | PARTIAL | Source and production build retain the earlier removal; an authenticated browser render was not repeated. |

## Current diagnostic evidence

The project diagnostic reported EasyOCR 1.7.2 installed and available but not
initialized; plate and vehicle model statuses `MODEL_MISSING`; Tesseract
`MISSING`; configured/effective inference device CPU; CUDA unavailable; and
`real_footage_verified=false`. EasyOCR package source includes Bengali and
English-compatible recognition, and a unit test verifies that the reader is
configured with `["en","bn"]`; actual OCR model assets were not initialized.
The code does not fabricate detections or assert accuracy.

## Next steps

Provide institution-authorized trained plate and vehicle checkpoints, install
and verify the Bengali/English OCR resources, test on labeled authorized
images, and provide the physical camera. Existing parking transaction tests
passed on an isolated MariaDB test database; implement and validate the
missing persistent automatic camera workers before claiming end-to-end
entry/exit automation. See
[`AI_TRAINING_GUIDE.md`](./AI_TRAINING_GUIDE.md) and
[`AUTOMATIC_ENTRY_EXIT_GUIDE.md`](./AUTOMATIC_ENTRY_EXIT_GUIDE.md).
