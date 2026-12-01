import sys
from types import SimpleNamespace

import numpy as np

from app.core.config import settings
from app.services.alpr import ALPRService


def test_easyocr_loads_bengali_and_english_without_latin_allowlist(monkeypatch):
    reader_args = []
    readtext_kwargs = []

    class FakeReader:
        def __init__(self, languages, **kwargs):
            reader_args.append((languages, kwargs))

        def readtext(self, _image, **kwargs):
            readtext_kwargs.append(kwargs)
            return [([], "ঢাকা মেট্রো গ ১২-৩৪৫৬", 0.9)]

    monkeypatch.setattr(settings, "OCR_LANGUAGES", ["en", "bn"])
    monkeypatch.setattr(settings, "AI_DEVICE", "cpu")
    monkeypatch.setitem(sys.modules, "easyocr", SimpleNamespace(Reader=FakeReader))
    service = ALPRService()
    monkeypatch.setattr(service, "_cuda_available", lambda: False)

    candidates = service._easy_candidates(np.zeros((8, 8, 3), dtype=np.uint8))

    assert reader_args == [(["en", "bn"], {"gpu": False, "verbose": False})]
    assert candidates[0]["text"] == "ঢাকা মেট্রো গ ১২-৩৪৫৬"
    assert candidates[0]["language"] == "bn"
    assert candidates[0]["script"] == "BENGALI"
    assert readtext_kwargs
    assert all("allowlist" not in kwargs for kwargs in readtext_kwargs)


def test_recognition_preserves_raw_ocr_and_does_not_inflate_confidence(monkeypatch):
    raw_text = "ঢাকা মেট্রো-গ ১২-৩৪৫৬"
    service = ALPRService()
    monkeypatch.setattr(service, "_decode", lambda _data: np.zeros((8, 8, 3), dtype=np.uint8))
    monkeypatch.setattr(service, "_detect_plate", lambda image: (image, None))
    monkeypatch.setattr(
        service,
        "_easy_candidates",
        lambda _image: [{
            "text": raw_text,
            "confidence": 0.75,
            "language": "bn",
            "script": "BENGALI",
            "engine": "EasyOCR",
        }],
    )
    monkeypatch.setattr(service, "_tesseract_candidates", lambda _image: [])
    monkeypatch.setattr(settings, "OCR_CONFIDENCE_THRESHOLD", 0.8)

    result = service.recognize(b"image")

    assert result["raw_text"] == raw_text
    assert result["normalized_plate"] == "DHAKA METRO GA 12-3456"
    assert result["confidence"] == 0.75
    assert result["verification_required"] is True
    assert result["status"] == "MANUAL_REQUIRED"
    assert result["ocr_script"] == "BENGALI"
