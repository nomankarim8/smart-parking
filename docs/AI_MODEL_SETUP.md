# AI model setup and verified readiness

## Separate models for separate tasks

The backend uses:

- Vehicle detection: `ai-models\vehicle_detector.pt`
- Dedicated license-plate detection: `ai-models\license_plate_detector.pt`

The local vehicle checkpoint is an authentic copy of the Ultralytics YOLO26n
COCO detection model from the official `ultralytics/assets` v8.4.0 release.
Its task is `detect`; its classes include `car`, `motorcycle`, `bus`, and
`truck`. The application filters vehicle results to those supported classes.
It is not a license-plate detector. The dedicated plate checkpoint remains
missing until suitable plate-labeled weights are trained or independently
verified.

The Ultralytics source repository identifies its software license as
AGPL-3.0. This does not independently establish the redistribution terms for
the specific weight asset. Confirm the asset's applicable license, the
Ultralytics package license, the dataset terms, and the intended deployment
before redistribution or public hosting. No third-party plate checkpoint is
bundled or downloaded because its provenance and license have not been
verified. Model weights are excluded from Git by `.gitignore`.

The default paths are relative to the project root and configurable with
`VEHICLE_MODEL_PATH` and `PLATE_MODEL_PATH` in `backend\.env`. An existing
`.env` value overrides `.env.example`; change only these two values when
adopting the new filenames. The default `AI_DEVICE=auto` uses CPU when CUDA
is unavailable and selects CUDA only when PyTorch reports it available.
`AI_DEVICE=cpu` keeps inference on CPU.

Separate thresholds are `VEHICLE_CONFIDENCE_THRESHOLD` and
`PLATE_CONFIDENCE_THRESHOLD`; `OCR_CONFIDENCE_THRESHOLD` controls OCR review.
The legacy `ALPR_CONFIDENCE_THRESHOLD` remains for existing clients.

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

The laptop webcam index defaults to `0` and is configurable with
`WEBCAM_INDEX`. Authenticated operators can call
`POST /api/v1/cameras/webcam/start`, `GET /api/v1/cameras/webcam/status`, and
`POST /api/v1/cameras/webcam/stop`. Inference runs in a persistent background
worker, not in the request. The shared capture manager shares the webcam
source with other local viewers in the same backend process and releases it
when the worker and viewers stop. Camera Management and CCTV Monitor remain
separate from the Dashboard.

Starting the worker does not create a parking entry, exit a vehicle, or alter
billing. A missing dedicated plate detector produces a clear missing-model
state and no plate result. Real-time ALPR is not verified until genuine
weights and actual webcam footage have been tested.

See [`BANGLA_ENGLISH_OCR_GUIDE.md`](./BANGLA_ENGLISH_OCR_GUIDE.md),
[`LAPTOP_WEBCAM_SETUP.md`](./LAPTOP_WEBCAM_SETUP.md),
[`BANGLADESH_PLATE_MODEL_TRAINING.md`](./BANGLADESH_PLATE_MODEL_TRAINING.md),
and [`AI_INTEGRATION_GUIDE.md`](./AI_INTEGRATION_GUIDE.md).
