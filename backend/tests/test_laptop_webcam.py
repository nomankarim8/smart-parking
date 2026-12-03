import threading
import time

import cv2
import numpy as np
import pytest

from app.cameras.stream import SharedCameraCaptureManager
from app.cameras.webcam import (
    LaptopWebcamService,
    WebcamAutomationUnavailable,
    WebcamRecognitionTracker,
)
from app.core.config import settings


class FakeCapture:
    def __init__(self, opened=True):
        self.opened = opened
        self.release_count = 0
        self.read_count = 0

    def isOpened(self):
        return self.opened

    def read(self):
        self.read_count += 1
        return True, np.zeros((24, 32, 3), dtype=np.uint8)

    def set(self, *_args):
        return True

    def release(self):
        self.release_count += 1


class FakeInference:
    vehicle_detector = object()
    detector = None
    _vehicle_detector_error = None
    _detector_error = None

    def __init__(self):
        self.called = threading.Event()
        self.call_count = 0

    def process_frame(self, frame, recognition_cache=None):
        assert frame is not None
        assert recognition_cache is not None
        self.call_count += 1
        self.called.set()
        return {"status": "PLATE_MODEL_MISSING", "vehicles": [], "plates": []}


def test_laptop_webcam_starts_once_processes_frames_and_releases_capture(monkeypatch):
    manager = SharedCameraCaptureManager()
    captures = []
    inference = FakeInference()

    def open_capture(*_args):
        capture = FakeCapture()
        captures.append(capture)
        return capture

    monkeypatch.setattr("app.cameras.stream.platform.system", lambda: "Linux")
    monkeypatch.setattr("app.cameras.stream.cv2.VideoCapture", open_capture)
    monkeypatch.setattr(settings, "WEBCAM_INDEX", 0)
    monkeypatch.setattr(settings, "WEBCAM_INFERENCE_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(settings, "WEBCAM_FRAME_SKIP", 1)
    monkeypatch.setattr(settings, "WEBCAM_STOP_TIMEOUT_SECONDS", 1)
    service = LaptopWebcamService(manager, inference)

    started = service.start()
    service.start()
    assert started["camera_index"] == 0
    assert inference.called.wait(timeout=2)
    assert len(captures) == 1

    stopped = service.stop()
    assert stopped["state"] == "STOPPED"
    assert stopped["running"] is False
    assert manager.health(-1)["state"] == "OFFLINE"
    assert captures[0].release_count == 1
    assert stopped["annotated_frame_available"] is True
    assert stopped["processed_frames"] >= 1
    assert b"--frame" in next(service.stream_frames(), b"")


def test_laptop_webcam_reports_camera_open_failure(monkeypatch):
    manager = SharedCameraCaptureManager()
    captures = []

    def open_capture(*_args):
        capture = FakeCapture(opened=False)
        captures.append(capture)
        return capture

    monkeypatch.setattr("app.cameras.stream.platform.system", lambda: "Linux")
    monkeypatch.setattr("app.cameras.stream.cv2.VideoCapture", open_capture)
    monkeypatch.setattr(settings, "WEBCAM_INDEX", 0)
    monkeypatch.setattr(settings, "WEBCAM_START_TIMEOUT_SECONDS", 0.1)
    monkeypatch.setattr(settings, "WEBCAM_STOP_TIMEOUT_SECONDS", 1)
    service = LaptopWebcamService(manager, FakeInference())

    service.start()
    deadline = time.monotonic() + 2
    while service.status()["state"] != "ERROR" and time.monotonic() < deadline:
        time.sleep(0.01)

    status = service.status()
    assert status["state"] == "ERROR"
    assert "Unable to open configured camera source" in status["last_error"]
    assert captures
    assert all(capture.release_count == 1 for capture in captures)


def test_automatic_webcam_mode_refuses_to_start_without_plate_model():
    manager = SharedCameraCaptureManager()

    class MissingPlateInference:
        vehicle_detector = object()
        detector = None

    service = LaptopWebcamService(manager, MissingPlateInference())

    with pytest.raises(WebcamAutomationUnavailable, match="both vehicle and license-plate models"):
        service.start("ENTRY", camera_id=1, operator_id=1)

    assert manager.health(-1)["state"] == "OFFLINE"


def test_webcam_worker_skips_captured_frames(monkeypatch):
    manager = SharedCameraCaptureManager()
    captures = []
    inference = FakeInference()

    def open_capture(*_args):
        capture = FakeCapture()
        captures.append(capture)
        return capture

    monkeypatch.setattr("app.cameras.stream.platform.system", lambda: "Linux")
    monkeypatch.setattr("app.cameras.stream.cv2.VideoCapture", open_capture)
    monkeypatch.setattr(settings, "WEBCAM_INDEX", 0)
    monkeypatch.setattr(settings, "WEBCAM_FRAME_SKIP", 3)
    monkeypatch.setattr(settings, "WEBCAM_INFERENCE_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(settings, "WEBCAM_STOP_TIMEOUT_SECONDS", 1)
    service = LaptopWebcamService(manager, inference)

    service.start()
    deadline = time.monotonic() + 3
    while service.status()["processed_frames"] < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    stopped = service.stop()

    assert stopped["processed_frames"] >= 2
    assert stopped["last_processed_frame_sequence"] >= stopped["processed_frames"] * 3
    assert captures[0].read_count >= stopped["last_processed_frame_sequence"]
    assert captures[0].release_count == 1


def test_recognition_tracker_reuses_a_matched_plate_during_cooldown(monkeypatch):
    monkeypatch.setattr(settings, "WEBCAM_PLATE_RECOGNITION_COOLDOWN_SECONDS", 10)
    monkeypatch.setattr(settings, "WEBCAM_TRACK_TTL_SECONDS", 3)
    tracker = WebcamRecognitionTracker()
    crop = np.zeros((24, 72, 3), dtype=np.uint8)
    cv2.putText(crop, "ABC123", (1, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    result = {
        "normalized_plate": "DHAKA METRO GA 12-3456",
        "confidence": 0.91,
        "detection_confidence": 0.93,
        "status": "OCR_COMPLETE",
    }

    tracker.begin_frame()
    vehicle_track_id = tracker.track_vehicle([10, 10, 110, 80], "CAR")
    plate_track_id = tracker.remember_plate(
        vehicle_track_id,
        [45, 60, 80, 72],
        crop,
        result,
    )

    tracker.begin_frame()
    current_vehicle_track_id = tracker.track_vehicle([12, 10, 112, 80], "CAR")
    match = tracker.match_plate(
        current_vehicle_track_id,
        [47, 60, 82, 72],
        crop,
    )

    assert current_vehicle_track_id == vehicle_track_id
    assert match is not None
    assert match[0] == plate_track_id
    assert match[1]["normalized_plate"] == result["normalized_plate"]

    tracker._plate_tracks[plate_track_id].last_attempt_at -= 11
    tracker.begin_frame()
    current_vehicle_track_id = tracker.track_vehicle([12, 10, 112, 80], "CAR")
    assert tracker.match_plate(
        current_vehicle_track_id,
        [47, 60, 82, 72],
        crop,
    ) is None
