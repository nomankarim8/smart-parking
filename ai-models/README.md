# AI model assets

The application expects these local files:

| File | Purpose | Status |
|---|---|---|
| `vehicle_detector.pt` | Ultralytics YOLO vehicle detection for COCO `car`, `motorcycle`, `bus`, and `truck` classes | Present in this checkout |
| `license_plate_detector.pt` | Separate Ultralytics YOLO plate localization model | Not supplied |

Do not rename or copy the vehicle model to the plate-model path. The backend
checks the model task and class names and reports missing or incompatible
weights without stopping application startup.

## Vehicle model provenance and terms

The local vehicle checkpoint is YOLO26n, a COCO detection model distributed
from the official [Ultralytics assets v8.4.0 release](https://github.com/ultralytics/assets/releases/tag/v8.4.0).
Its expected SHA-256 is
`9B09CC8BF347F0FC8A5F7657480587F25DB09B34BF33B0652110FB03A8AD4FEF`.
Ultralytics offers the AGPL-3.0 license for academic coursework when the
complete project is disclosed under AGPL-3.0; other uses, including
proprietary or commercial deployment, may require an Enterprise License.
Review the current [Ultralytics licensing terms](https://www.ultralytics.com/license)
before distributing or deploying the model. The checkpoint is already in
this checkout; the application does not download it.

If the file is absent, only retrieve the official release asset after
reviewing those terms. Download to a temporary file, verify the SHA-256 above,
and install it as `vehicle_detector.pt`. Never overwrite an existing asset
without first inspecting it.

## Plate model status and acquisition

No third-party plate checkpoint is included or selected. During research, the
[MorseTech Lab YOLOv11 model repository](https://github.com/morsetechlab/Yolov11-License-Plate-Detection)
and its [Hugging Face model card](https://huggingface.co/morsetechlab/yolov11-license-plate-detection)
were checked. They describe a YOLOv11 detection checkpoint and list AGPL-3.0
for the repository, but also disclose contamination between dataset splits
and warn that non-Latin plate performance is not guaranteed. The referenced
Roboflow dataset's terms could not be independently verified. These gaps make
that checkpoint unsuitable for this Bangladesh-plate integration, so it was
not downloaded. No predictions or accuracy are claimed for it.

To produce `license_plate_detector.pt` safely:

1. Obtain a Bangladesh plate dataset whose owner, collection permissions,
   license, labels, and train/validation/test splits can be verified.
2. Ensure near-duplicate frames and vehicles do not cross data splits.
3. Use the existing [Bangladesh plate training workflow](../docs/BANGLADESH_PLATE_MODEL_TRAINING.md)
   to train and evaluate a one-class Ultralytics `detect` model with class
   name `license_plate`. The training script does not fetch model weights or
   datasets automatically.
4. Evaluate on a held-out test split and review the checkpoint's own license
   and Ultralytics terms for the intended use.
5. Only after those checks, place the reviewed checkpoint at
   `ai-models/license_plate_detector.pt` and run `backend/check_ai.py`.

The runtime also accepts plate class names `plate`, `license plate`,
`licence plate`, and `number plate`. Keep the exact source, license, dataset
provenance, and evaluation results with any model supplied later. Model files
are git-ignored; do not commit or package third-party weights without
permission.
