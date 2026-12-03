# AI model setup and verified readiness

## Separate models for separate tasks

The backend uses:

- Vehicle detection: `ai-models\vehicle_yolo.pt`
- Dedicated license-plate detection: `ai-models\plate_yolo.pt`

The local vehicle checkpoint is the official Ultralytics YOLO26n COCO
detection model, downloaded from the signed `ultralytics/assets` v8.4.0
release. Its task is `detect`; its classes include `car`, `motorcycle`, `bus`,
and `truck`. It is not a license-plate detector. The plate model remains
missing until suitable plate-labeled weights are trained or verified.

The Ultralytics source repository identifies its software license as
AGPL-3.0. Confirm the applicable terms for the specific model weights,
Ultralytics package, dataset, and intended deployment before redistribution
or public hosting. Model weights are excluded from Git by `.gitignore`.

The backend expects the paths above when started from `backend\`. Override
`PLATE_MODEL_PATH` or `VEHICLE_MODEL_PATH` in the local backend environment
configuration for other locations. CPU is the default; CUDA is used only
when configured and actually available.

## Diagnostics

From PowerShell:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe check_ai.py
..\venv\Scripts\python.exe check_ai.py --initialize-ocr
..\venv\Scripts\python.exe check_ai.py --probe-camera 0
```

`--initialize-ocr` initializes EasyOCR and may download its official language
weights. `--probe-camera` opens one local camera, reads one frame, and releases
it. Do not probe a camera while another application is using it. Without a
probe, the diagnostic reports `REAL_FOOTAGE_NOT_TESTED`.

The authenticated API equivalent for model/OCR status is
`GET /api/v1/alpr/status`. Readiness states distinguish `PACKAGE_INSTALLED`,
`MODEL_MISSING`, `MODEL_LOADED`, `MODEL_LOAD_FAILED`, `OCR_READY`,
`OCR_NOT_INITIALIZED`, and `LANGUAGE_MISSING`. A loaded model is not evidence
of accuracy.

## Bengali and English OCR

EasyOCR is configured for Bengali and English (`["bn", "en"]`) and initializes
once per backend process. Check language support, initialization failures,
and confidence with the diagnostic. Tesseract remains optional and is ready
for bilingual OCR only when its executable and both `ben` and `eng` trained
data are present.

The API preserves untouched OCR output in `raw_text` and `original_plate`,
while `normalized_plate` is the canonical matching form. Low-confidence,
invalid, or unlocalized text requires manual review.

## Camera and parking boundary

USB sources use a numeric camera index (normally `0`) in Camera Management.
The shared capture manager selects DirectShow on Windows, shares a capture
between viewers, and reconnects after frame-read failure. Camera Management
and CCTV Monitor remain separate from the Dashboard.

There is no unattended automatic entry/exit worker. Camera ALPR remains
operator-started; a missing dedicated plate detector forces manual
verification. Exit payment and slot release continue through the existing
verified workflow; OCR never marks a payment paid.

See [`BANGLA_ENGLISH_OCR_GUIDE.md`](./BANGLA_ENGLISH_OCR_GUIDE.md),
[`LAPTOP_WEBCAM_SETUP.md`](./LAPTOP_WEBCAM_SETUP.md),
[`BANGLADESH_PLATE_MODEL_TRAINING.md`](./BANGLADESH_PLATE_MODEL_TRAINING.md),
and [`AI_ACCEPTANCE_TEST_REPORT.md`](./AI_ACCEPTANCE_TEST_REPORT.md).
