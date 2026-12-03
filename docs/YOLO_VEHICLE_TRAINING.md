# Vehicle detection model

## Verified local model

The project has local official Ultralytics YOLO26n COCO weights at
`ai-models\vehicle_detector.pt`. Ultralytics 8.4.136 loaded it as a `detect`
model with the COCO labels. The application maps only model labels `car`,
`motorcycle`/`motorbike`, `bus`, and `truck` to vehicle types; it filters out
other labels rather than treating every object as a vehicle.

This is a general COCO model, not a Bangladesh-trained detector and not a
license-plate detector. A live laptop-webcam inference run returned person
labels; no vehicle or plate accuracy result was established. Use
`check_ai.py` to verify the configured path and load status.

Ultralytics' source repository publishes AGPL-3.0 licensing. Confirm the
specific model asset's applicable license and any dataset terms before
redistribution or network service deployment.

## CPU inference

From PowerShell:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe -c "from ultralytics import YOLO; m=YOLO('..\ai-models\vehicle_detector.pt'); print('task=',m.task,'classes=',m.names)"
```

For the webcam, the project uses the shared FastAPI capture stream rather than
`cv2.imshow()`. The backend requirements intentionally use headless OpenCV,
so `show=True` in the YOLO CLI cannot open a desktop window. Use Camera
Management and CCTV Monitor for the browser-based stream.

## Custom vehicle training

No local vehicle dataset was supplied. If training is needed, prepare a
licensed YOLO detection dataset with consistent train/validation/test splits
and class labels. Keep the vehicle training data separate from the
license-plate dataset. Run Ultralytics training only with a reviewed,
locally available checkpoint and the chosen data YAML. Evaluate precision,
recall, mAP50, mAP50-95, and per-class errors on a held-out test split before
deploying. Do not call this model custom-trained until those commands
complete successfully.
