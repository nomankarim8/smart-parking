from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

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

    monkeypatch.setattr(settings, "OCR_LANGUAGES", ["bn", "en"])
    monkeypatch.setattr(settings, "AI_DEVICE", "cpu")
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    monkeypatch.setitem(sys.modules, "easyocr", SimpleNamespace(Reader=FakeReader))
    service = ALPRService()
    monkeypatch.setattr(service, "_cuda_available", lambda: False)

    candidates = service._easy_candidates(np.zeros((8, 8, 3), dtype=np.uint8))

    assert reader_args == [(["bn", "en"], {"gpu": False, "verbose": False})]
    assert candidates[0]["text"] == "ঢাকা মেট্রো গ ১২-৩৪৫৬"
    assert candidates[0]["language"] == "bn"
    assert candidates[0]["script"] == "BENGALI"
    assert readtext_kwargs
    assert all("allowlist" not in kwargs for kwargs in readtext_kwargs)


def test_recognition_preserves_raw_ocr_and_does_not_inflate_confidence(monkeypatch):
    raw_text = "ঢাকা মেট্রো-গ ১২-৩৪৫৬"
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()
    monkeypatch.setattr(service, "_decode", lambda _data: np.zeros((8, 8, 3), dtype=np.uint8))
    monkeypatch.setattr(service, "_detect_plate", lambda image: (image, None, None))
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
    assert result["original_plate"] == raw_text
    assert result["normalized_plate"] == "DHAKA METRO GA 12-3456"
    assert result["confidence"] == 0.75
    assert result["verification_required"] is True
    assert result["status"] == "MANUAL_REQUIRED"
    assert result["ocr_script"] == "BENGALI"


def test_high_confidence_ocr_without_plate_detector_still_requires_review(monkeypatch):
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()
    monkeypatch.setattr(service, "_decode", lambda _data: np.zeros((8, 8, 3), dtype=np.uint8))
    monkeypatch.setattr(service, "_detect_plate", lambda image: (image, None, None))
    monkeypatch.setattr(
        service,
        "_easy_candidates",
        lambda _image: [{
            "text": "DHAKA METRO GA 12-3456",
            "confidence": 0.99,
            "language": "en",
            "script": "ENGLISH",
            "engine": "EasyOCR",
        }],
    )
    monkeypatch.setattr(service, "_tesseract_candidates", lambda _image: [])

    result = service.recognize(b"image")

    assert result["confidence"] == 0.99
    assert result["verification_required"] is True
    assert result["status"] == "MANUAL_REQUIRED"


def test_vehicle_inference_filters_non_vehicle_classes_and_keeps_model_labels(monkeypatch):
    class ArrayValue:
        def __init__(self, value):
            self.value = np.asarray(value)

        def cpu(self):
            return self

        def numpy(self):
            return self.value

    boxes = SimpleNamespace(
        xyxy=ArrayValue([[0, 0, 10, 10], [10, 10, 30, 30], [30, 30, 60, 60]]),
        conf=ArrayValue([0.91, 0.88, 0.87]),
        cls=ArrayValue([0, 2, 5]),
    )
    result = SimpleNamespace(
        boxes=boxes,
        names={0: "person", 2: "car", 5: "bus"},
    )

    class FakeDetector:
        def predict(self, **_kwargs):
            return [result]

    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()
    service.vehicle_detector = FakeDetector()
    monkeypatch.setattr(service, "_decode", lambda _data: np.zeros((64, 64, 3), dtype=np.uint8))

    detections = service.detect_vehicles(b"image")

    assert [item["vehicle_type"] for item in detections] == ["CAR", "BUS"]
    assert [item["class_id"] for item in detections] == [2, 5]
    assert [item["class_name"] for item in detections] == ["car", "bus"]


def test_generic_coco_detector_cannot_be_loaded_as_plate_detector(monkeypatch, tmp_path):
    class GenericVehicleModel:
        task = "detect"
        names = {0: "person", 2: "car"}

        def __init__(self, _path):
            pass

    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=GenericVehicleModel))

    with pytest.raises(ValueError, match="license-plate class"):
        ALPRService._load_detector(Path(tmp_path / "generic.pt"), "plate")
