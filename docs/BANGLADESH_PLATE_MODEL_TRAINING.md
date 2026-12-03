# Bangladesh license-plate detector training

## Current model gap

`ai-models\license_plate_detector.pt` is not present. YOLO26n's COCO checkpoint has no
license-plate class and must never be configured as the plate detector.
No Bangladesh plate dataset with verified license and labels was supplied.
Do not download or train against a dataset until its source, license,
collection permissions, bounding boxes, and split quality are checked.

## Dataset layout and labels

Prepare a YOLO object-detection dataset:

```text
datasets\bd-plates\
  images\train\
  images\val\
  images\test\
  labels\train\
  labels\val\
  labels\test\
  plates.yaml
```

Each label row is `class_id x_center y_center width height`, normalized to
the image dimensions. Use class `0` and the name `license_plate` for a
single-class plate-localization model. Separate near-duplicate frames and
vehicles across the train, validation, and test splits.

Example `plates.yaml`:

```yaml
path: C:/licensed-datasets/bd-plates
train: images/train
val: images/val
test: images/test
names:
  0: license_plate
```

The paths and dataset are examples only; the project does not include them.

## Train and evaluate

The training script refuses to download starting weights automatically and
requires explicit existing dataset and checkpoint paths:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe train_plate_model.py `
  --data "C:\licensed-datasets\bd-plates\plates.yaml" `
  --weights "..\ai-models\vehicle_detector.pt" `
  --epochs 100 --imgsz 640
```

Use the vehicle checkpoint as transfer-learning initialization only if its
license permits the intended use. The script trains, requires a recognized
plate class, evaluates the held-out `test` split, and prints the actual
precision, recall, mAP50, and mAP50-95. It does not automatically replace
deployment weights. Review the result and copy it only after confirming
metrics, labels, and licensing:

```powershell
Copy-Item "runs\plate-detection\bangladesh-plates\weights\best.pt" `
  "..\ai-models\license_plate_detector.pt"
..\venv\Scripts\python.exe check_ai.py
```

Adapt the copy path to the run directory printed by the training command.
Report detector metrics separately from OCR character accuracy and
Bengali/English plate recognition accuracy.
