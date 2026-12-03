# AI detector training guide

## Readiness and licensing

The project now has a verified generic YOLO26n COCO vehicle-detection
checkpoint, but no dedicated plate weights or labeled plate dataset. No
custom vehicle or plate model was trained. Use only a checkpoint, images, and
annotations whose licenses and collection permissions allow the intended
training and deployment. Keep source records and license terms with the
dataset. Do not use a generic vehicle checkpoint as a plate detector.

The project declares Ultralytics in `backend\requirements.txt`. Before
deployment, check the installed Ultralytics and PyTorch licenses, supported
checkpoint format, CUDA compatibility, and the checkpoint's provenance.

## Dataset structure

For plate localization, create a separately managed dataset:

```text
datasets\bd-plates\
  images\
    train\
    val\
    test\
  labels\
    train\
    val\
    test\
  plates.yaml
```

Use YOLO detection labels: one normalized row per object,
`class_id center_x center_y width height`. Values are normalized to image
dimensions. For a single plate class, the class id is `0`. Keep train,
validation, and test sets separated by vehicle/source/session to reduce
near-duplicate leakage. Do not include an image in more than one split.

Example `plates.yaml` (adjust the absolute dataset path):

```yaml
path: C:/path/to/datasets/bd-plates
train: images/train
val: images/val
test: images/test
names:
  0: license_plate
```

Vehicle detection is a distinct task and needs its own labels, dataset, class
names, and evaluation. Do not point both settings at a plate-only detector.

## Training and evaluation commands

Install dependencies into the project's backend environment if needed, then
activate it from PowerShell:

```powershell
Set-Location .\backend
..\venv\Scripts\Activate.ps1
```

For plate detection, the maintained training script requires an existing
licensed checkpoint and a reviewed dataset YAML. It refuses to download
weights automatically:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe train_plate_model.py `
  --data "C:\licensed-datasets\bd-plates\plates.yaml" `
  --weights "..\ai-models\vehicle_detector.pt" --imgsz 640 --epochs 100
```

Record precision, recall, mAP50, mAP50-95, false detections, missed plates,
and per-condition results (day/night, blur, distance, angle, occlusion). OCR
character accuracy must be evaluated separately on a held-out labeled image
set; detector mAP is not OCR accuracy. Review qualitative false positives
before accepting the checkpoint.

After reviewing the held-out test results and licenses, copy a validated
task-specific checkpoint to the configured path and run the ALPR readiness
diagnostic:

```powershell
New-Item -ItemType Directory -Force ..\ai-models | Out-Null
Copy-Item "runs\plate-detection\bangladesh-plates\weights\best.pt" `
  "..\ai-models\license_plate_detector.pt"
..\venv\Scripts\python.exe check_ai.py
```

The output `MODEL_READY` indicates that weights loaded, not that they are
accurate or appropriate. Preserve original weights and evaluation artifacts;
never overwrite user data or claim training success before the commands
complete and metrics are reviewed.
