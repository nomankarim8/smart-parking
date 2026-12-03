# Laptop webcam setup

## Configure the built-in webcam

In the separate **Camera Management** page, add:

- Name: `LAPTOP-ENTRY-CAMERA`
- Type: `USB`
- Role: `ENTRY`
- Location: a descriptive local value
- Source/device index: `0`

USB sources are validated against `CAMERA_MAX_USB_INDEX`. The backend uses
the shared capture manager and the Windows DirectShow backend for a numeric
USB source. Multiple authorized browser viewers share the same camera
session. The capture manager retries after a failed frame and releases the
capture when the last viewer leaves.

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

The built-in webcam can be used as an ENTRY or EXIT camera, but the current
system does not run an unattended entry/exit worker. Camera ALPR remains
operator-started and manual entry/exit remain available. No physical gate
hardware is used.
