# Automatic entry and exit: safe operating boundary

## Current supported workflows

- **Entry:** the Vehicle Entry page accepts an operator-selected image and
  submits valid, sufficiently confident recognition through the protected
  parking-entry API. Backend authorization, blacklist, active-session,
  category, and slot checks remain authoritative.
- **Camera monitor:** an operator can start sampled ALPR scans and pass a
  plate suggestion to the Entry page.
- **Laptop webcam gate mode:** Camera Management can explicitly start the
  persistent webcam worker in ENTRY or EXIT mode. Eligible detections call
  the existing parking handlers; observation-only start remains available.
- **Exit:** an eligible camera detection or operator scan can start checkout
  through the existing fee and payment workflow.
- **Payment:** OCR does not mark a payment paid. A charged session and its slot
  remain active until authorized cash or configured payment verification
  succeeds. A no-charge session follows the existing immediate completion
  behavior.

## Recognition and transaction gate

Automatic mode requires both loaded vehicle and plate models, a matching
configured USB gate camera, valid plate parsing, OCR and detector confidence
above configured thresholds, and no disagreement between the plate-derived
and detected vehicle categories. Uncertain detections are reported for manual
confirmation and do not create a transaction. The existing parking handler
retains authority over blacklist checks, duplicate sessions, slot allocation,
billing, and audit records. Recent repeated actions are debounced.

The current checkout still lacks a verified dedicated plate checkpoint and
real footage acceptance. Thus the transaction integration is implemented, but
real camera-driven ALPR and parking transactions are not yet demonstrated.

## Safe completion checklist

Before claiming an automatic deployment is ready:

1. Verify licensed vehicle and plate detector weights and their class labels.
2. Configure the webcam index, matching USB gate-camera role, and explicit
   operator-selected entry/exit mode.
3. Validate confidence thresholds and manual handling on authorized,
   representative plate footage.
4. Run duplicate, last-slot, rollback, and payment concurrency tests against
   a disposable MariaDB database.
5. Verify camera, time, original OCR, canonical plate, category, and confidence
   are recorded without storing unnecessary full video frames.
6. Preserve payment-pending state and cash confirmation/provider verification;
   release the slot only after payment is confirmed.
7. Test disconnect/reconnect, resource cleanup, duplicate callbacks, no-slot,
   already-parked, rollback, and repeated-exit cases on isolated test data.
8. Run acceptance tests on authorized real cameras and labeled local plate
   images before claiming readiness.

Keep the existing manual entry/exit paths available whenever a model or camera
is missing. See [AUTOMATIC_ENTRY_EXIT.md](./AUTOMATIC_ENTRY_EXIT.md) for mode
setup, safety rules, and current verification limits.
