# Automatic entry and exit: implementation boundary

## Current supported workflows

- **Entry:** a user can upload an image on the Vehicle Entry page. A valid,
  sufficiently confident recognition may be submitted through the existing
  protected parking-entry API. Backend authorization, blacklist, active
  session, category, and slot checks remain authoritative.
- **Camera monitor:** an operator starts sampled frame ALPR manually. It can
  provide a recognized plate to the Entry page but does not create an entry
  merely because a camera sees a vehicle.
- **Exit:** an operator scans an uploaded plate image or types the plate,
  starts checkout, and follows the existing fee and payment workflow.
- **Payment:** OCR does not mark a payment paid. The parking slot remains
  occupied while a payment is pending and is released only by the existing
  confirmation flow (or an explicitly zero-charge session).

## Not implemented or verified

There is no continuously running server-side vehicle tracker, entry/exit
trigger-zone processor, frame-vote persistence, automatic parking entry
worker, or automatic exit worker. An official generic COCO vehicle model is
available, but no dedicated plate detector or labeled plate evaluation set
is present. The laptop webcam was opened for generic YOLO inference, but
vehicle/plate footage and ALPR were not verified. Therefore camera-driven
automatic entry/exit must not be presented as operational.

## Safe completion checklist

Before enabling an automatic deployment, implement and validate all of the
following together:

1. Verify licensed vehicle and plate detector weights and their class labels.
2. Configure camera role, source, processing interval, ROI/trigger zone, and
   explicit automatic-entry/exit policy.
3. Track vehicles across frames and require stable, valid, confidence-qualified
   OCR consensus; send uncertain cases to operator review.
4. Reuse the existing transactional parking service with persistent
   idempotency/deduplication and concurrent last-slot tests against a
   disposable MariaDB database.
5. Persist camera, time, original OCR, canonical plate, and confidence without
   storing unnecessary full video frames.
6. For exit, create a payment-pending state only; preserve cash confirmation
   and transaction verification, and release the slot only after payment is
   confirmed.
7. Test disconnect/reconnect, resource cleanup, duplicate callbacks, no-slot,
   already-parked, rollback, and repeated exit cases on isolated test data.
8. Run acceptance tests on authorized real cameras and labeled local plate
   images before claiming readiness.

Keep the existing manual entry/exit paths available whenever a model or camera
is missing.
