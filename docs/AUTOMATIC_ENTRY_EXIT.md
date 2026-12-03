# Automatic entry and exit readiness

## Current verified boundary

- Camera registration supports USB/IP/RTSP/demo sources and ENTRY/EXIT roles.
- CCTV Monitor uses the shared camera stream; an operator can start sampled
  ALPR scans and pass a result to the existing manual Entry page.
- Vehicle YOLO detection is available when the official COCO checkpoint
  loads. Only recognized vehicle labels are returned.
- There is no verified dedicated license-plate detector, vehicle tracker,
  frame-consensus worker, ROI/trigger-line configuration, or server-side
  automatic parking worker.
- Therefore camera observation does not create an entry automatically.
  Missing plate localization forces manual verification.
- Exit remains operator initiated. OCR does not confirm payment or release a
  slot. Existing payment verification and authorized cash workflows remain
  authoritative.

## Safe laptop demonstration

1. Register the built-in webcam as USB source `0` in Camera Management.
2. Open CCTV Monitor and start a scan manually.
3. Check original OCR, canonical plate, confidence, and AI readiness.
4. Require the operator to verify the plate before using the Entry page.
5. Use the existing Exit workflow and confirm payment through its established
   authorization path.

## Requirements before enabling unattended automation

1. Obtain or train a license-compliant, Bangladesh-appropriate plate detector
   and evaluate it on a separate held-out set.
2. Validate real Bengali and English plate images for OCR quality and
   multi-frame agreement.
3. Implement persistent tracking/debounce, camera-specific processing
   controls, and a manual-review queue.
4. Reuse the existing transactional parking-entry service and test
   duplicate and last-slot races against a disposable MariaDB database.
5. For exit, create only a payment-pending request and preserve transaction
   verification and slot-release rules.
6. Exercise camera failure/reconnection, rollback, duplicate callbacks,
   blacklist, no-slot, active-session, and payment cases before enabling any
   unattended policy.

No automatic worker is enabled by default, and this project makes no claim
of complete automatic entry or exit.
