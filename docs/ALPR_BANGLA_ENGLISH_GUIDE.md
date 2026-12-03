# Bengali and English ALPR guide

## What is configured

- EasyOCR is configured for `bn` and `en`, and is initialized once on the
  first request. Its model assets may require a controlled first-run download.
- Tesseract is optional and is used only when its executable is available.
  Bengali recognition requires `ben`; English requires `eng`.
- `backend/app/services/plate.py` normalizes Bengali digits, selected Bengali
  plate class characters, spacing, punctuation, and known region aliases.
- The ALPR API returns untouched OCR text as `raw_text` and `original_plate`;
  it returns the canonical searchable value separately as `normalized_plate`.
- `OCR_CONFIDENCE_THRESHOLD` controls manual review. Format validity does not
  add to the OCR confidence score.

## Configuration

In `backend\.env`, set:

```env
OCR_ENABLED=true
OCR_LANGUAGES=["bn","en"]
OCR_CONFIDENCE_THRESHOLD=0.80
BENGALI_OCR_ENABLED=true
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

`OCR_LANGUAGES` is a JSON list. Tesseract can remain unavailable without
disabling EasyOCR. To verify readiness, run from the project root:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe check_ai.py
```

The `easyocr` readiness is `OCR_NOT_INITIALIZED` until an OCR request or the
explicit diagnostic initializes it. `Tesseract` readiness and the installed
`eng`/`ben` languages are reported separately.

## Normalization examples

| Original OCR text | Canonical plate |
|---|---|
| `ঢাকা মেট্রো-গ ১২-৩৪৫৬` | `DHAKA METRO GA 12-3456` |
| `ঢাকা মেট্রো-চ ১১-২২৩৩` | `DHAKA METRO CHA 11-2233` |
| `DHAKA METRO GA 12-3456` | `DHAKA METRO GA 12-3456` |
| `DHAKA METRO CHA 11-2233` | `DHAKA METRO CHA 11-2233` |

These are parser regression examples, not evidence that an OCR engine detected
those plates from images. Original text should remain available for user
review; use the canonical value for matching.

## Manual review and limitations

An unreadable, invalid, or low-confidence result must be verified before an
entry is submitted. The OCR integration does not itself establish that a
vehicle was detected, that the plate belongs to it, or that a parking entry
should be created. No Bengali or English plate image dataset was present during
the recorded readiness check. See
[`FINAL_AI_ACCEPTANCE_REPORT.md`](./FINAL_AI_ACCEPTANCE_REPORT.md).
