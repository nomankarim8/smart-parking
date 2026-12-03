# Camera setup guide

## Camera registry and sources

Use the separate Camera Management page to register a camera and assign its
role (`ENTRY`, `EXIT`, or `PARKING_ZONE`). Current source handling includes
USB device indexes, supported network stream URLs, uploaded demo video, and
configured camera records. The backend owns camera capture; a browser cannot
play an arbitrary RTSP URL directly.

For network sources:

1. Make the source reachable from the FastAPI host.
2. Set `CAMERA_ALLOWED_HOSTS` to the authorized host/IP/CIDR values.
3. Configure `CAMERA_CREDENTIALS_KEY` before saving credential-bearing URLs.
4. Confirm the camera does not expose credentials in API responses.

For USB sources, use a numeric device index within `CAMERA_MAX_USB_INDEX`.
Uploaded video is a simulation source, not a physical-camera test.

## Starting the services

From the project root, use the existing startup scripts or run the backend
and frontend separately:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another PowerShell window:

```powershell
Set-Location .\frontend
npm run dev
```

Use the UI Camera Management and CCTV Monitor pages to configure and view a
camera. The monitor's sampled ALPR scan is user-started; it is not an
automatic entry/exit worker.

## Health and cleanup

The shared capture manager is process-local and shares frames among active
viewers. `/api/v1/cameras/{camera_id}/health` reports the current shared
capture without opening a new device. Stop viewing streams when finished so
the manager can release resources. It retries after a failed frame read.

The laptop webcam at source `0` was opened for a YOLO CPU inference run. The
run did not display a preview because the backend uses headless OpenCV; its
observed frame labels were people, not vehicles or plates. This is not a
vehicle or ALPR accuracy test. Use the demo clip for software-path checks
only, and label those results as simulated.
See [`CAMERA_AND_ALPR_WORKFLOW.md`](./CAMERA_AND_ALPR_WORKFLOW.md) and
[`AUTOMATIC_ENTRY_EXIT_GUIDE.md`](./AUTOMATIC_ENTRY_EXIT_GUIDE.md).
