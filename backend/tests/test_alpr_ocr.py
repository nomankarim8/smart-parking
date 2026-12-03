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

        def __getitem__(self, item):
            return ArrayValue(self.value[item])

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


def test_pipeline_reports_missing_models_and_rejects_invalid_frames(monkeypatch):
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()

    assert service.process_frame(np.zeros((0, 0, 3), dtype=np.uint8))["status"] == "INVALID_FRAME"
    result = service.process_frame(np.zeros((20, 20, 3), dtype=np.uint8))
    assert result == {
        "status": "VEHICLE_MODEL_MISSING",
        "vehicles": [],
        "plates": [],
    }

    service.vehicle_detector = object()
    monkeypatch.setattr(
        service,
        "_infer_vehicles",
        lambda _image: [{
            "box": [0, 0, 20, 20],
            "confidence": 0.9,
            "class_id": 2,
            "class_name": "car",
            "vehicle_type": "CAR",
        }],
    )
    result = service.process_frame(np.zeros((20, 20, 3), dtype=np.uint8))
    assert result["status"] == "PLATE_MODEL_MISSING"
    assert len(result["vehicles"]) == 1
    assert result["plates"] == []


def test_frame_pipeline_applies_separate_thresholds_and_normalizes_plate(monkeypatch):
    class ArrayValue:
        def __init__(self, value):
            self.value = np.asarray(value)

        def cpu(self):
            return self

        def numpy(self):
            return self.value

        def __getitem__(self, item):
            return ArrayValue(self.value[item])

    calls = []

    def detection_result(box, confidence, class_id, class_name):
        class FakeBoxes(SimpleNamespace):
            def __len__(self):
                return len(self.xyxy.numpy())

        boxes = FakeBoxes(
            xyxy=ArrayValue([box]),
            conf=ArrayValue([confidence]),
            cls=ArrayValue([class_id]),
        )
        return SimpleNamespace(
            boxes=boxes,
            names={class_id: class_name},
        )

    class FakeDetector:
        def __init__(self, result):
            self.result = result

        def predict(self, **kwargs):
            calls.append(kwargs["conf"])
            return [self.result]

    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_CONFIDENCE_THRESHOLD", 0.37)
    monkeypatch.setattr(settings, "PLATE_CONFIDENCE_THRESHOLD", 0.61)
    monkeypatch.setattr(settings, "OCR_CONFIDENCE_THRESHOLD", 0.8)
    monkeypatch.setattr(settings, "AI_DEVICE", "cpu")
    service = ALPRService()
    service.vehicle_detector = FakeDetector(
        detection_result([10, 5, 110, 75], 0.91, 0, "car")
    )
    service.detector = FakeDetector(
        detection_result([20, 50, 80, 65], 0.88, 0, "license_plate")
    )
    monkeypatch.setattr(
        service,
        "_easy_candidates",
        lambda _image: [{
            "text": "ঢাকা মেট্রো গ ১২-৩৪৫৬",
            "confidence": 0.93,
            "language": "bn",
            "script": "BENGALI",
            "engine": "EasyOCR",
        }],
    )
    monkeypatch.setattr(service, "_tesseract_candidates", lambda _image: [])

    result = service.process_frame(np.zeros((80, 120, 3), dtype=np.uint8))

    assert calls == [0.37, 0.61]
    assert result["status"] == "PLATE_DETECTIONS_FOUND"
    assert result["vehicles"][0]["vehicle_type"] == "CAR"
    assert result["plates"][0]["normalized_plate"] == "DHAKA METRO GA 12-3456"
    assert result["plates"][0]["plate_box"] == [30, 55, 90, 70]
    assert result["plates"][0]["verification_required"] is False


def test_frame_pipeline_returns_multiple_plates_across_multiple_vehicles(monkeypatch):
    class ArrayValue:
        def __init__(self, value):
            self.value = np.asarray(value)

        def cpu(self):
            return self

        def numpy(self):
            return self.value

    class FakeBoxes(SimpleNamespace):
        def __len__(self):
            return len(self.xyxy.numpy())

    def fake_result(boxes, confidences, class_ids, names):
        return SimpleNamespace(
            boxes=FakeBoxes(
                xyxy=ArrayValue(boxes),
                conf=ArrayValue(confidences),
                cls=ArrayValue(class_ids),
            ),
            names=names,
        )

    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    monkeypatch.setattr(settings, "PLATE_CONFIDENCE_THRESHOLD", 0.5)
    monkeypatch.setattr(settings, "VEHICLE_CONFIDENCE_THRESHOLD", 0.5)
    service = ALPRService()
    service.vehicle_detector = SimpleNamespace(
        predict=lambda **_kwargs: [
            fake_result(
                [[0, 0, 50, 40], [60, 0, 110, 40]],
                [0.9, 0.85],
                [0, 0],
                {0: "car"},
            )
        ]
    )
    plate_calls = []

    def detect_two_plates(**kwargs):
        plate_calls.append(kwargs["source"])
        return [
            fake_result(
                [[5, 10, 20, 20], [25, 10, 40, 20]],
                [0.95, 0.88],
                [0, 0],
                {0: "license_plate"},
            )
        ]

    service.detector = SimpleNamespace(predict=detect_two_plates)
    monkeypatch.setattr(
        service,
        "_easy_candidates",
        lambda _image: [{
            "text": "DHAKA METRO GA 12-3456",
            "confidence": 0.93,
            "language": "en",
            "script": "ENGLISH",
            "engine": "EasyOCR",
        }],
    )
    monkeypatch.setattr(service, "_tesseract_candidates", lambda _image: [])

    result = service.process_frame(np.zeros((80, 120, 3), dtype=np.uint8))

    assert len(plate_calls) == 2
    assert len(result["vehicles"]) == 2
    assert len(result["plates"]) == 4
    assert [plate["vehicle_index"] for plate in result["plates"]] == [0, 0, 1, 1]
    assert [plate["plate_box"] for plate in result["plates"]] == [
        [5, 10, 20, 20],
        [25, 10, 40, 20],
        [65, 10, 80, 20],
        [85, 10, 100, 20],
    ]


def test_webcam_plate_match_reuses_ocr_result_during_cooldown(monkeypatch):
    from app.cameras.webcam import WebcamRecognitionTracker

    class ArrayValue:
        def __init__(self, value):
            self.value = np.asarray(value)

        def cpu(self):
            return self

        def numpy(self):
            return self.value

    class FakeBoxes(SimpleNamespace):
        def __len__(self):
            return len(self.xyxy.numpy())

    def fake_result(box, confidence, class_id, class_name):
        return SimpleNamespace(
            boxes=FakeBoxes(
                xyxy=ArrayValue([box]),
                conf=ArrayValue([confidence]),
                cls=ArrayValue([class_id]),
            ),
            names={class_id: class_name},
        )

    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    monkeypatch.setattr(settings, "WEBCAM_PLATE_RECOGNITION_COOLDOWN_SECONDS", 10)
    monkeypatch.setattr(settings, "WEBCAM_TRACK_TTL_SECONDS", 3)
    service = ALPRService()
    service.vehicle_detector = SimpleNamespace(
        predict=lambda **_kwargs: [fake_result([0, 0, 40, 30], 0.9, 0, "car")]
    )
    service.detector = SimpleNamespace(
        predict=lambda **_kwargs: [fake_result([5, 10, 30, 20], 0.91, 0, "license_plate")]
    )
    ocr_calls = []

    def recognize(_crop, detection_confidence):
        ocr_calls.append(detection_confidence)
        return {
            "raw_text": "DHAKA METRO GA 12-3456",
            "normalized_plate": "DHAKA METRO GA 12-3456",
            "confidence": 0.93,
            "detection_confidence": detection_confidence,
            "status": "OCR_COMPLETE",
            "verification_required": False,
        }

    monkeypatch.setattr(service, "_recognize_plate_crop", recognize)
    tracker = WebcamRecognitionTracker()
    frame = np.zeros((48, 64, 3), dtype=np.uint8)

    first = service.process_frame(frame, recognition_cache=tracker)
    second = service.process_frame(frame, recognition_cache=tracker)

    assert len(ocr_calls) == 1
    assert first["plates"][0]["recognition_reused"] is False
    assert second["plates"][0]["recognition_reused"] is True
    assert first["plates"][0]["vehicle_track_id"] == second["plates"][0]["vehicle_track_id"]
    assert first["plates"][0]["plate_track_id"] == second["plates"][0]["plate_track_id"]


def test_plate_confidence_threshold_filters_returned_boxes(monkeypatch):
    class ArrayValue:
        def __init__(self, value):
            self.value = np.asarray(value)

        def cpu(self):
            return self

        def numpy(self):
            return self.value

    class FakeBoxes(SimpleNamespace):
        def __len__(self):
            return len(self.xyxy.numpy())

    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    monkeypatch.setattr(settings, "PLATE_CONFIDENCE_THRESHOLD", 0.6)
    service = ALPRService()
    boxes = FakeBoxes(
        xyxy=ArrayValue([[1, 1, 10, 8], [10, 1, 20, 8]]),
        conf=ArrayValue([0.59, 0.61]),
        cls=ArrayValue([0, 0]),
    )
    service.detector = SimpleNamespace(
        predict=lambda **_kwargs: [SimpleNamespace(boxes=boxes, names={0: "plate"})]
    )

    detections = service._detect_plates(np.zeros((16, 24, 3), dtype=np.uint8))

    assert len(detections) == 1
    assert detections[0]["box"] == [10, 1, 20, 8]
    assert detections[0]["confidence"] == 0.61


def test_plate_model_load_error_is_reported_without_crashing(monkeypatch, tmp_path):
    plate_model = tmp_path / "broken-plate.pt"
    plate_model.write_bytes(b"not a model")
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", str(plate_model))
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", str(tmp_path / "missing-vehicle.pt"))

    def fail_loading(_cls, _path, _kind):
        raise RuntimeError("invalid checkpoint")

    monkeypatch.setattr(ALPRService, "_cached_detector", classmethod(fail_loading))
    service = ALPRService()

    assert service.detector is None
    assert service._detector_error == "RuntimeError: invalid checkpoint"


def test_invalid_ocr_plate_is_not_normalized_or_accepted(monkeypatch):
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()
    monkeypatch.setattr(service, "_easy_candidates", lambda _image: [{
        "text": "NOT A VALID PLATE",
        "confidence": 0.99,
        "language": "en",
        "script": "ENGLISH",
        "engine": "EasyOCR",
    }])
    monkeypatch.setattr(service, "_tesseract_candidates", lambda _image: [])

    result = service._recognize_plate_crop(np.zeros((16, 48, 3), dtype=np.uint8), 0.9)

    assert result["raw_text"] == "NOT A VALID PLATE"
    assert result["normalized_plate"] == ""
    assert result["status"] == "MANUAL_REQUIRED"
    assert result["verification_required"] is True


def test_ocr_preprocessing_resizes_and_denoises_plate_crop(monkeypatch):
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()

    variants = list(service._preprocess_variants(np.zeros((20, 90, 3), dtype=np.uint8)))

    assert [name for name, _image in variants] == ["gray", "clahe", "adaptive", "otsu"]
    assert all(image.shape == (64, 288) for _name, image in variants)
    assert all(image.dtype == np.uint8 for _name, image in variants)


def test_auto_device_uses_cuda_only_when_runtime_reports_it_available(monkeypatch):
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    monkeypatch.setattr(settings, "AI_DEVICE", "auto")
    service = ALPRService()

    assert service._inference_device(cuda_available=False) == "cpu"
    assert service._inference_device(cuda_available=True) == "0"


def test_model_loader_reuses_a_checkpoint_for_the_same_model_path(monkeypatch, tmp_path):
    loads = []
    model_path = tmp_path / "vehicle-checkpoint.data"
    model_path.write_bytes(b"test checkpoint placeholder")

    class FakeModel:
        task = "detect"
        names = {0: "car"}

        def __init__(self, _path):
            loads.append(_path)

    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=FakeModel))

    first = ALPRService._cached_detector(model_path, "vehicle")
    second = ALPRService._cached_detector(model_path, "vehicle")

    assert first is second
    assert len(loads) == 1


def test_pipeline_reports_ocr_inference_errors(monkeypatch):
    monkeypatch.setattr(settings, "PLATE_MODEL_PATH", "missing-plate-model.pt")
    monkeypatch.setattr(settings, "VEHICLE_MODEL_PATH", "missing-vehicle-model.pt")
    service = ALPRService()
    service.reader = object()

    def failed_reader(_image):
        service._inference_error = "RuntimeError: OCR runtime failed"
        return []

    monkeypatch.setattr(service, "_easy_candidates", failed_reader)
    monkeypatch.setattr(service, "_tesseract_candidates", lambda _image: [])

    result = service._recognize_plate_crop(
        np.zeros((8, 8, 3), dtype=np.uint8),
        0.9,
    )

    assert result["status"] == "OCR_INFERENCE_ERROR"
    assert result["normalized_plate"] == ""
    assert result["verification_required"] is True
