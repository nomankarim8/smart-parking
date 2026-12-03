# Webcam-driven parking entry and exit

## What the integration does

The authenticated laptop-webcam worker can be explicitly started in
observation-only, `ENTRY`, or `EXIT` mode. `AUTO_ACTION_ENABLED=false` is the
default: gate modes collect short-lived candidates and require an authorized
operator to confirm them from CCTV Monitor before calling existing
transactional parking handlers. The worker does not run inside an HTTP request.

When automatic actions are explicitly enabled, transaction eligibility
requires all of the following:

- The selected gate camera is configured as a local USB camera whose source
  matches `WEBCAM_INDEX`.
- Both vehicle and license-plate models are loaded.
- Vehicle and plate detection meet their configured thresholds.
- OCR returns a valid normalized plate, is not marked for manual verification,
  and meets both `OCR_CONFIDENCE_THRESHOLD` and
  `ALPR_CONFIDENCE_THRESHOLD`.
- The plate-derived category and detected vehicle class do not conflict.

In the default manual-confirmation mode, the server accepts only candidate IDs
produced by the active worker and requires a valid Bangladesh plate after
operator review. Expired or already handled candidates cannot be replayed.
Invalid corrections are rejected without creating parking records. The
original OCR confidence is retained, and successful entry/exit detection
history is marked `MANUAL_CONFIRMED`. Rejected, uncertain, or conflicting
detections do not create parking records until an authorized operator
confirms a valid plate.
Blacklist checks, active-session checks, slot allocation, billing, audit
records, and payment idempotency remain in the existing parking handlers.
Recent repeated camera actions for the same plate and mode are suppressed for
`WEBCAM_PARKING_ACTION_COOLDOWN_SECONDS`.

## Entry behavior

An operator-confirmed `ENTRY` detection calls the normal parking-entry
handler. The handler checks blacklist and duplicate-session state, assigns an
available category-matched slot transactionally, and stores the confirmed
plate, original OCR confidence/language, detection timestamp, and camera
association. Full capacity or any other rejected entry does not leave a
partial vehicle/parking record.

## Exit and payment behavior

An operator-confirmed `EXIT` detection calls the normal exit handler with the
existing cash payment method. It calculates the fee using the canonical
billing rules and creates at most one payment record. A charged exit remains `PENDING`; the
parking session and slot are not completed/released until an authorized
operator confirms cash or the existing configured payment workflow verifies
payment. A no-charge exit is completed by the existing handler.

Camera recognition never marks a payment paid, invents a provider result, or
releases a slot for an unpaid session.

## Setup and operation

1. Install genuine model weights as documented in
   [AI_MODEL_SETUP.md](./AI_MODEL_SETUP.md). Do not use renamed, empty, or
   unverified weights.
2. In Camera Management, configure the built-in webcam as a USB gate camera
   with source equal to `WEBCAM_INDEX` (default `0`) and the intended
   `ENTRY` or `EXIT` role.
3. Ensure the corresponding vehicle category and parking slots are configured.
4. Open Camera Management, explicitly select the gate role and camera, and
   start that mode. Switching roles requires stopping and restarting the
   worker.
5. In CCTV Monitor, review/correct the recognized plate and confidence, then
   confirm the candidate. Complete pending payments using the existing
   authorized payment flow.

Observation-only start remains available and does not create transactions.
With the default setting, missing models are reported in camera status and
the camera may still start for diagnostics; no synthetic detection or
transaction is generated. If `AUTO_ACTION_ENABLED=true`, gate mode is rejected
unless both genuine models are loaded.

## Verification limits

Unit/integration tests use synthetic ALPR result objects and an isolated
SQLite database to exercise transaction wiring and existing handler behavior.
They do not measure model accuracy or prove real-plate recognition. The
license-plate checkpoint is currently absent, so actual camera-driven entry,
exit, billing, and payment remain unverified until genuine model weights and
real authorized footage are available. MariaDB locking/concurrency behavior
also requires the separately configured disposable MariaDB test database.
