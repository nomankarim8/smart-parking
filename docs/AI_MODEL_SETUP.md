# AI model setup and readiness

## Model files

The backend expects separately trained task-specific weights:

- Plate detector: `ai-models\plate_yolo.pt`
- Vehicle detector: `ai-models\vehicle_yolo.pt`

The plate model must detect plate regions; a generic vehicle detector is not
interchangeable. The vehicle model must use appropriate vehicle classes.
Obtain or train weights only when their provenance, license, labels, and
deployment permissions are known. Do not download untrusted weights
automatically or commit private weights to source control.

The backend defaults to these paths when started from `backend\`. Override
`PLATE_MODEL_PATH` or `VEHICLE_MODEL_PATH` in `backend\.env` for another
location. Configure inference with `AI_DEVICE=cpu` (the safe default),
`ALPR_IMAGE_SIZE=640`, and `ALPR_CONFIDENCE_THRESHOLD=0.80`. A non-CPU
device is used only when CUDA is available; CPU fallback remains available.

## Diagnostics

From `backend\`, run:

```powershell
..\venv\Scripts\python.exe check_ai.py
```

The diagnostic reports configured paths, model loading state, package
versions, OpenCV, configured/effective inference device, and OCR engine and
language availability. The authenticated API equivalent is
`GET /api/v1/alpr/status`. `READY` means a model or engine loaded; it does not
mean accuracy was validated on real footage. The response keeps
`real_footage_verified` false.

## Bengali and English OCR

EasyOCR is configured for English (`en`) and Bengali (`bn`). It initializes
lazily when ALPR is first used, and its recognition resources may need a
controlled network download. The status endpoint distinguishes configured
languages from an initialized reader and reports load errors.
`OCR_LANGUAGES` accepts a JSON list, for example `["en","bn"]`.

Tesseract is an optional secondary engine. Install it locally with both `eng`
and `ben` language data, set `TESSERACT_CMD`, then verify
`languages_available`, `english_ready`, and `bengali_ready`. OCR output is
preserved separately from the normalized searchable plate. The configured
`OCR_CONFIDENCE_THRESHOLD` controls manual review; it is not an accuracy
measurement.

## Entry and exit boundary

The Entry page supports user-initiated image recognition and may submit a
valid high-confidence result through the existing guarded entry API. CCTV
Monitor recognition is started by an operator and does not create entries.
There is no continuous camera tracking/entry worker or automatic camera exit
worker. Do not advertise camera-driven automation until detector weights,
deduplication, transaction safety, payment policy, and hardware integration
have been implemented and verified.

Every entry continues to use backend authorization, blacklist, active-session,
category, and slot checks. Exit remains operator initiated, and OCR never
confirms payment.

## Current verified environment

The local AI diagnostic reported plate and vehicle detector weights missing,
EasyOCR installed but not initialized, Tesseract unavailable, and no real
footage verification. The configured inference device is CPU. These results
describe this machine only; consult
[`FINAL_AI_ACCEPTANCE_REPORT.md`](./FINAL_AI_ACCEPTANCE_REPORT.md) for the
latest recorded test scope.
