# AI Model and Laptop Webcam Integration

## What is integrated

The backend runs one shared ALPR service and one operator-controlled webcam
worker. The frame pipeline is:

1. Capture the configured laptop webcam frame (index `0` by default).
2. Detect COCO vehicle classes, retaining only car, motorcycle, bus, and
   truck.
3. Crop each detected vehicle.
4. Run the separate license-plate detector on each vehicle crop and keep all
   recognized plate boxes above the plate confidence threshold.
5. Crop each detected plate, resize small crops, denoise, and run
   Bengali/English EasyOCR (plus Tesseract only when separately installed and
   configured).
6. Normalize with the existing Bangladesh plate parser and mark invalid or
   low-confidence results for manual review.

The worker is an in-process background thread, started/stopped through the
camera API. It does not run inference inside an HTTP request, persist frames,
create parking entries/exits, or submit payments. The status response holds
the latest result in process memory. The dashboard and database schema are
unchanged.

Verified backend runtime for this checkout: Python 3.11.9, PyTorch
2.13.0+cpu, Torchvision 0.28.0, Ultralytics 8.4.136, OpenCV 4.11.0, and
EasyOCR 1.7.2. PyTorch reported CUDA unavailable, so the verified effective
inference device is CPU.

## Model paths and source

| Purpose | Required path | Current evidence and license |
|---|---|---|
| Vehicle detection | `ai-models\vehicle_detector.pt` | A YOLO26n COCO detection checkpoint from the official [Ultralytics assets v8.4.0 release](https://github.com/ultralytics/assets/releases/tag/v8.4.0) is present locally at this path. It exposes COCO car, motorcycle, bus, and truck classes, but is not plate-trained. Ultralytics' current [license terms](https://www.ultralytics.com/license) identify AGPL-3.0 for academic coursework when the complete project is disclosed under that license; other uses may require Enterprise terms. Review the current terms before redistribution or deployment. |
| Plate detection | `ai-models\license_plate_detector.pt` | Not supplied. The [MorseTech Lab YOLOv11 repository](https://github.com/morsetechlab/Yolov11-License-Plate-Detection) and [model card](https://huggingface.co/morsetechlab/yolov11-license-plate-detection) were inspected: the architecture/task and checkpoint format are described, but the card reports train/test contamination and non-Latin plate performance is not guaranteed; the referenced dataset's license could not be independently verified. It was not downloaded. Follow [`../ai-models/README.md`](../ai-models/README.md) and the [Bangladesh plate training workflow](./BANGLADESH_PLATE_MODEL_TRAINING.md) to create a compatible, licensed model instead. |

If downloading the vehicle checkpoint yourself, use only the official release
above, verify its license and the SHA-256 against the trusted release record,
then save it as `ai-models\vehicle_detector.pt`. The verified local copy has
SHA-256
`9B09CC8BF347F0FC8A5F7657480587F25DB09B34BF33B0652110FB03A8AD4FEF`.
The project already has a verified copy; no model is downloaded by the
application or training script.

Only if the target file is absent and the release terms are approved, download
to a temporary filename and install it after the expected hash matches:

```powershell
New-Item -ItemType Directory -Force .\ai-models | Out-Null
$target = ".\ai-models\vehicle_detector.pt"
$download = ".\ai-models\vehicle_detector.download"
if (Test-Path $target) { throw "Target exists; refusing to overwrite it." }
Invoke-WebRequest `
  -Uri "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.pt" `
  -OutFile $download
$expected = "9B09CC8BF347F0FC8A5F7657480587F25DB09B34BF33B0652110FB03A8AD4FEF"
$actual = (Get-FileHash -Algorithm SHA256 $download).Hash
if ($actual -ne $expected) { throw "SHA-256 mismatch; do not install this file." }
Move-Item -LiteralPath $download -Destination $target
```

For the missing plate model, obtain an authorized labeled dataset and train
or source a separately licensed checkpoint. Confirm its object-detection task
and recognized plate class before saving it as
`ai-models\license_plate_detector.pt`; see
[`../ai-models/README.md`](../ai-models/README.md) for the investigated
candidate and exact training setup.

Weights are git-ignored; keep licensed checkpoints local and do not package
or commit them without permission.

## Configuration

Set these in `backend\.env` (the `.env.example` contains the same keys):

```env
VEHICLE_MODEL_PATH=../ai-models/vehicle_detector.pt
PLATE_MODEL_PATH=../ai-models/license_plate_detector.pt
VEHICLE_CONFIDENCE_THRESHOLD=0.50
PLATE_CONFIDENCE_THRESHOLD=0.50
OCR_CONFIDENCE_THRESHOLD=0.80
OCR_ENABLED=true
OCR_LANGUAGES=["bn","en"]
AI_DEVICE=auto
WEBCAM_INDEX=0
WEBCAM_INFERENCE_INTERVAL_SECONDS=0.5
```

An existing `.env` overrides `.env.example`; update only the model-path
entries if it still points at older filenames. Models are loaded once per
resolved path/checkpoint version and reused. Inference is serialized across
the shared models. `AI_DEVICE=auto` uses CPU without CUDA and requests CUDA
device `0` only if `torch.cuda.is_available()` is true. Set `AI_DEVICE=cpu`
to force CPU inference. Vehicle and plate thresholds are independent;
OCR confidence remains a separate review threshold.

## Webcam worker API

Use the existing authenticated application session:

```text
POST /api/v1/cameras/webcam/start
GET  /api/v1/cameras/webcam/status
POST /api/v1/cameras/webcam/stop
GET  /api/v1/cameras/webcam/stream
```

The POST operations use the existing authentication and CSRF controls. Start
returns immediately; poll status for `STARTING`, `RUNNING`, `ERROR`, or
`STOPPED`, plus capture health, model state, and the latest result. The
authenticated stream route returns annotated MJPEG and reports a clear error
when the worker is unavailable. `WEBCAM_FRAME_SKIP` and
`WEBCAM_INFERENCE_INTERVAL_SECONDS` jointly throttle inference. A vehicle
track plus plate-box overlap/image matching and a configurable cooldown reuse
valid OCR results, avoiding repeat OCR for the same observed plate. Run one
backend worker process for one physical webcam. The source is shared with
another in-process stream using the same index, and application shutdown
releases webcam capture.

## Readiness and validation

Run the diagnostic from `backend\`:

```powershell
..\venv\Scripts\python.exe check_ai.py --initialize-ocr
```

The diagnostic verifies installed packages and model load/class compatibility;
OCR initialization may download EasyOCR's language assets. `MODEL_MISSING`,
`VEHICLE_INFERENCE_ERROR`, `PLATE_MODEL_MISSING`, `OCR_UNAVAILABLE`,
`NO_VEHICLE_DETECTIONS`, and `NO_PLATE_DETECTIONS` are explicit states, not
synthetic results. A normalized plate is only returned from actual OCR text.

Unit tests use synthetic frames and mocked models/camera hardware. They do
not verify model accuracy or laptop-camera ALPR. Do not claim real-time ALPR
until the worker is exercised on actual webcam footage with genuine vehicle
and plate checkpoints and evaluated against authorized labeled data.
