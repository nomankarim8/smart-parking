# Bengali and English OCR

## Configuration and runtime

The backend configures EasyOCR with Bengali and English in one reader:

```env
OCR_ENABLED=true
OCR_LANGUAGES=["bn","en"]
OCR_CONFIDENCE_THRESHOLD=0.80
AI_DEVICE=auto
```

Set these values in the local `backend\.env`; never commit that file. EasyOCR
downloads language weights on first initialization if they are absent from its
cache. Run explicitly from PowerShell:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe check_ai.py --initialize-ocr
```

The command reports the actual reader status and error. The package being
installed or the language being supported by EasyOCR does not mean its model
weights have loaded. CUDA is optional; CPU remains the fallback.

Tesseract is an optional secondary engine. Configure `TESSERACT_CMD` and
install both `ben` and `eng` language data before expecting bilingual
Tesseract results. Missing Tesseract must not disable EasyOCR.

## Plate text handling

`backend\app\services\plate.py`:

- Preserves raw Bengali/English OCR output for display.
- Converts Bengali digits to ASCII digits only in the canonical value.
- Maps known Bengali registration-class characters and known English aliases.
- Normalizes known region aliases, spaces, and separators.
- Rejects incomplete series/number patterns.
- Does not transliterate unknown Bengali category characters.

Examples:

| Original OCR | Canonical value |
|---|---|
| `ঢাকা মেট্রো-গ ১২-৩৪৫৬` | `DHAKA METRO GA 12-3456` |
| `ঢাকা মেট্রো-চ ১১-২২৩৩` | `DHAKA METRO CHA 11-2233` |
| `DHAKA METRO GA 12-3456` | `DHAKA METRO GA 12-3456` |
| `DHAKA METRO CHA 11-2233` | `DHAKA METRO CHA 11-2233` |

These are normalization tests, not image-recognition accuracy evidence.
`raw_text` and `original_plate` preserve the OCR result; `normalized_plate`
is used for database matching.

## Confidence and manual review

OCR confidence is not adjusted upward because a text string resembles a
valid plate. Low confidence, invalid format, a missing plate detector, or an
unlocalized result requires human review. Vehicle detection confidence and
plate OCR confidence are separate measurements.

Run focused tests:

```powershell
Set-Location .\backend
..\venv\Scripts\python.exe -m pytest -q tests\test_plate.py tests\test_alpr_ocr.py
```
