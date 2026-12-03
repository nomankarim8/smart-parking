# Webcam-driven parking entry and exit

## What the integration does

The authenticated laptop-webcam worker can now be explicitly started in
observation-only, `ENTRY`, or `EXIT` mode. In a gate mode it passes eligible
ALPR results to the existing transactional parking handlers; it does not run
inside an HTTP request.

Automatic transaction eligibility requires all of the following:

- The selected gate camera is configured as a local USB camera whose source
  matches `WEBCAM_INDEX`.
- Both vehicle and license-plate models are loaded.
- Vehicle and plate detection meet their configured thresholds.
- OCR returns a valid normalized plate, is not marked for manual verification,
  and meets both `OCR_CONFIDENCE_THRESHOLD` and
  `ALPR_CONFIDENCE_THRESHOLD`.
- The plate-derived category and detected vehicle class do not conflict.

Rejected, uncertain, or conflicting detections are reported in webcam status
as requiring operator confirmation. They do not create parking records.
Blacklist checks, active-session checks, slot allocation, billing, audit
records, and payment idempotency remain in the existing parking handlers.
Recent repeated camera actions for the same plate and mode are suppressed for
`WEBCAM_PARKING_ACTION_COOLDOWN_SECONDS`.

## Entry behavior

An eligible `ENTRY` detection calls the normal parking-entry handler. The
handler checks blacklist and duplicate-session state, assigns an available
category-matched slot transactionally, and stores the OCR plate, confidence,
language, detection timestamp, and camera association. Full capacity or any
other rejected entry does not leave a partial vehicle/parking record.

## Exit and payment behavior

An eligible `EXIT` detection calls the normal exit handler with the existing
cash payment method. It calculates the fee using the canonical billing rules
and creates at most one payment record. A charged exit remains `PENDING`; the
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
5. Review the displayed plate, detection/OCR confidence, and action status.
   Complete pending payments using the existing authorized payment flow.

Observation-only start remains available and does not create transactions.
When either model is missing, automatic gate mode is rejected with a clear
error; no synthetic detection or transaction is generated.

## Verification limits

Unit/integration tests use synthetic ALPR result objects and an isolated
SQLite database to exercise transaction wiring and existing handler behavior.
They do not measure model accuracy or prove real-plate recognition. The
license-plate checkpoint is currently absent, so actual camera-driven entry,
exit, billing, and payment remain unverified until genuine model weights and
real authorized footage are available. MariaDB locking/concurrency behavior
also requires the separately configured disposable MariaDB test database.
