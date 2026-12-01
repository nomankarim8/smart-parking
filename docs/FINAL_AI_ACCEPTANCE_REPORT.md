# Final AI acceptance report

**Scope:** source inspection and targeted OCR/parser/camera regression checks
in the current local checkout. This is not a production or physical-camera
acceptance certificate.

| Item | Status | Evidence / limitation |
|---|---|---|
| Bangla digit and selected class normalization | PASS | Parser tests cover the requested Bengali examples and canonical output. |
| English example normalization | PASS | Parser regression tests cover both supplied English examples. |
| EasyOCR Bengali/English configuration | PASS | EasyOCR 1.7.2 is installed and its package configuration includes Bengali; source now requests `en` and `bn`. Reader model initialization is lazy and not verified here. |
| Raw OCR preservation and confidence gating | PASS | Focused unit test verifies original OCR text remains unchanged and low confidence stays manual. |
| ALPR / camera focused regression tests | PASS | Baseline camera tests passed; run current targeted suite for final count. |
| Vehicle detector weights | BLOCKED | `ai-models` has no weights; vehicle detection is unavailable. |
| Plate detector weights | BLOCKED | `ai-models` has no weights; automatic plate localization is unavailable. |
| Tesseract and `ben`/`eng` data | BLOCKED | Diagnostic returned `TesseractNotFoundError`; no language data was available. |
| EasyOCR runtime inference | NOT TESTED | No OCR model assets were intentionally downloaded or initialized. |
| Actual Bengali plate images | NOT TESTED | No labeled plate-image dataset was found or run. |
| Actual English plate images | NOT TESTED | No labeled plate-image dataset was found or run. |
| Camera hardware / multi-view capture | NOT TESTED | No physical camera was available. Demo video is simulation only. |
| Automatic camera entry / exit | BLOCKED | No background tracking/entry or exit worker is implemented; detector weights are missing. Existing image-assisted entry and operator checkout remain available. |
| MariaDB automatic-entry concurrency | NOT TESTED | No automatic camera entry workflow exists to exercise; do not use the working database for experiments. |
| Dashboard camera section removal | PASS | Existing Dashboard-only removal is preserved; no camera page/service was removed. |

## Current diagnostic evidence

The project diagnostic reported: EasyOCR 1.7.2 installed and available but
not initialized; plate and vehicle model statuses `MODEL_MISSING`; Tesseract
`MISSING`; configured inference device CPU; `real_footage_verified=false`.
The code change does not fabricate detections or assert accuracy.

## Next steps

Provide institution-authorized trained plate and vehicle checkpoints, install
and verify the Bengali/English OCR resources, test on labeled authorized
images, and provide the physical camera and an isolated MariaDB test
environment. Implement and validate the missing persistent automatic camera
workers before claiming end-to-end entry/exit automation. See
[`AI_TRAINING_GUIDE.md`](./AI_TRAINING_GUIDE.md) and
[`AUTOMATIC_ENTRY_EXIT_GUIDE.md`](./AUTOMATIC_ENTRY_EXIT_GUIDE.md).
