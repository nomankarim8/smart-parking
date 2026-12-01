# Camera and ALPR Workflow

## Cameras

Default cameras:

| Camera | Role | Location |
|---|---|---|
| ENTRY-01 | ENTRY | Main Entry Gate |
| EXIT-01 | EXIT | Main Exit Gate |
| ZONE-A | PARKING_ZONE | Parking Zone A |

Admins can add, edit and remove cameras from Camera Management.

## Assisted entry flow

The Entry page accepts an operator-selected image and runs ALPR. A valid,
sufficiently confident result may be submitted by the page; the backend still
applies role, blacklist, vehicle, active-session, category, and slot checks.
CCTV Monitor frame scans are explicitly started by an operator and only
provide a plate suggestion. No always-on camera entry worker or vehicle
tracker is implemented.

## Operator exit flow

The Exit page can scan an uploaded plate image or accept a manually entered
plate. An operator initiates checkout; the backend finds the active parking
record, calculates the fee, and creates a payment-pending state. The slot is
not released until the existing payment confirmation process succeeds.
Recognizing a plate does not confirm payment. No automatic camera exit worker
is implemented.

## Parking zone

`ZONE-A` is used for parking-area monitoring and can be extended to `ZONE-B`, `ZONE-C`, etc.

## Browser camera limitation

A raw RTSP URL is not automatically browser-playable. For live browser video, use a camera gateway that converts RTSP into WebRTC/HLS or use a backend OpenCV/FFmpeg capture service. The project keeps the stream URL in the database so the source can be configured without changing business logic.
