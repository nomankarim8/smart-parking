# Laptop webcam setup

## Configure the built-in webcam

The AI worker uses laptop webcam index `0` by default. Change
`WEBCAM_INDEX` in `backend\.env` if the built-in webcam has another local
index; it must not exceed `CAMERA_MAX_USB_INDEX`. Only a local webcam source
is used by this worker.

The persistent worker is controlled through authenticated backend routes:

```text
POST /api/v1/cameras/webcam/start
GET  /api/v1/cameras/webcam/status
POST /api/v1/cameras/webcam/stop
GET  /api/v1/cameras/webcam/stream
POST /api/v1/cameras/webcam/confirm
```

The POST routes use the application's existing authentication/CSRF
protection. Start returns immediately; use the status route to observe
`STARTING`, `RUNNING`, `ERROR`, or `STOPPED`. The worker shares the existing
capture manager with streams for the same local source, processes frames
outside the HTTP request, and releases its capture when stopped. The
authenticated MJPEG route streams the latest annotated frame; it returns a
clear HTTP error if the worker has failed or has not been started. Vehicle and
plate boxes show detector confidence; plate labels show OCR confidence and
normalized recognized text when available.

`WEBCAM_FRAME_SKIP` defaults to `5` captured frames per inference and
`WEBCAM_INFERENCE_INTERVAL_SECONDS` defaults to `0.5` seconds. Both must be
satisfied before the next inference, preventing unnecessary CPU work.
`WEBCAM_PLATE_RECOGNITION_COOLDOWN_SECONDS` defaults to `10`; matched vehicle
and plate boxes plus a plate-image fingerprint reuse a recent OCR result for
that track during the cooldown. Tracking expires after
`WEBCAM_TRACK_TTL_SECONDS` without matching detections. Actual recognition and its
confidence are preserved; the cache does not invent a plate number.

The worker retains the latest in-memory result and annotated frame. A start
without a request body is observation-only. Starting with an ENTRY or EXIT
mode also remains detection-only by default: candidate detections are kept
server-side for `WEBCAM_CONFIRMATION_TTL_SECONDS` (default 30 seconds), and
do not create transactions until an authorized operator confirms them from
CCTV Monitor. The confirmation endpoint accepts only a candidate ID produced
by the running worker and a confirmed/corrected plate.

To review gate detections, configure a USB gate camera with source matching
`WEBCAM_INDEX`, then start with an explicit mode, for example:

```json
{"mode":"ENTRY","camera_id":1}
```

Use `"EXIT"` for exit detections. Only authorized operational roles can start
these modes and confirm actions. Manual confirmation uses the existing
blacklist, active-session, slot-allocation, billing, and audit checks.
Confirmed charged exits create the existing pending payment; payment
verification remains an operator/provider action, and a slot is not released
while payment is pending. Repeated actions are debounced.

`AUTO_ACTION_ENABLED=false` is the safe default. Only set it to `true` after
separate validation and explicit approval; this opt-in requires both genuine
vehicle and license-plate models before a gate mode can start.

For browser viewing, the separate **Camera Management** page can still be
configured with:

- Name: `LAPTOP-ENTRY-CAMERA`
- Type: `USB`
- Role: `ENTRY`
- Location: a descriptive local value
- Source/device index: `0`

USB sources use the shared capture manager and the Windows DirectShow
backend for numeric sources. Multiple authorized viewers of the same source
share a capture session. The capture manager retries after a failed frame
and releases the capture when its last viewer leaves.

Do not probe or open the webcam while Camera, Teams, Zoom, or another
application is using it. To perform a one-frame diagnostic:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe check_ai.py --probe-camera 0
```

The probe releases the camera immediately. `CAMERA_AVAILABLE` confirms only
that a frame was read at that moment; it does not verify plate recognition.
`/api/v1/cameras/{camera_id}/health` reports the shared capture session,
viewer count, last frame time, reconnect count, and current error without
starting a new camera connection.

## View the camera

Use **CCTV Monitor** to request the backend stream in a browser. The backend
uses `opencv-python-headless`; therefore the standalone command
`yolo predict model=... source=0 show=True` cannot display a native window.
Do not replace the server's headless OpenCV dependency merely to enable
`imshow()`.

The AI worker is explicitly operator-started. By default it only exposes
detections for operator confirmation and does not create transactions. The
camera API can expose `MODEL_MISSING`, `NO_VEHICLE_DETECTIONS`,
`PLATE_MODEL_MISSING`, or OCR/manual-review status. A verified plate
checkpoint is currently missing. The real webcam can be probed and streamed,
but plate detection/recognition and transaction results must not be reported
as operational until genuine weights are installed and exercised on real
footage. No physical gate hardware is used.
