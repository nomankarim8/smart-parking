import threading
import time

import numpy as np

from app.cameras.stream import SharedCameraCaptureManager, _DeviceProcessLock


class FakeCapture:
    def __init__(self, fail_reads=False):
        self.fail_reads = fail_reads
        self.release_count = 0

    def isOpened(self):
        return True

    def read(self):
        if self.fail_reads:
            return False, None
        return True, np.zeros((8, 8, 3), dtype=np.uint8)

    def set(self, *_args):
        return True

    def release(self):
        self.release_count += 1


def mock_device_process_lock(monkeypatch):
    monkeypatch.setattr(
        "app.cameras.stream._DeviceProcessLock.acquire",
        lambda _self: True,
    )
    monkeypatch.setattr(
        "app.cameras.stream._DeviceProcessLock.release",
        lambda _self: None,
    )


def test_capture_manager_shares_capture_and_releases_after_last_viewer(monkeypatch):
    mock_device_process_lock(monkeypatch)
    manager = SharedCameraCaptureManager()
    captures = []

    def open_capture(*_args):
        capture = FakeCapture()
        captures.append(capture)
        return capture

    monkeypatch.setattr("app.cameras.stream.platform.system", lambda: "Linux")
    monkeypatch.setattr("app.cameras.stream.cv2.VideoCapture", open_capture)

    first = manager.acquire(41, 0)
    second = manager.acquire(41, 0)

    assert first is second
    assert manager.health(41)["viewer_count"] == 2
    deadline = time.monotonic() + 2
    while first.latest_frame is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert first.latest_frame is not None

    manager.release(41)
    assert manager.health(41)["viewer_count"] == 1
    manager.release(41)

    assert manager.health(41)["state"] == "OFFLINE"
    assert not first.thread.is_alive()
    assert len(captures) == 1
    assert captures[0].release_count == 1


def test_capture_manager_reconnects_after_camera_read_failure(monkeypatch):
    mock_device_process_lock(monkeypatch)
    manager = SharedCameraCaptureManager()
    opened = []
    second_capture_ready = threading.Event()

    def open_capture(*_args):
        capture = FakeCapture(fail_reads=not opened)
        opened.append(capture)
        if len(opened) > 1:
            second_capture_ready.set()
        return capture

    monkeypatch.setattr("app.cameras.stream.platform.system", lambda: "Linux")
    monkeypatch.setattr("app.cameras.stream.cv2.VideoCapture", open_capture)

    session = manager.acquire(42, 0)
    try:
        assert second_capture_ready.wait(timeout=3)
        deadline = time.monotonic() + 2
        while manager.health(42)["state"] != "ONLINE" and time.monotonic() < deadline:
            time.sleep(0.01)
        health = manager.health(42)
        assert health["state"] == "ONLINE"
        assert health["reconnection_count"] >= 1
        assert opened[0].release_count == 1
    finally:
        manager.close_all()
    assert not session.thread.is_alive()


def test_capture_manager_shares_the_same_webcam_source_across_camera_ids(monkeypatch):
    mock_device_process_lock(monkeypatch)
    manager = SharedCameraCaptureManager()
    captures = []
    capture_opened = threading.Event()

    def open_capture(*_args):
        capture = FakeCapture()
        captures.append(capture)
        capture_opened.set()
        return capture

    monkeypatch.setattr("app.cameras.stream.platform.system", lambda: "Linux")
    monkeypatch.setattr("app.cameras.stream.cv2.VideoCapture", open_capture)

    camera_stream = manager.acquire(7, 0)
    webcam_worker = manager.acquire(-1, "0")
    assert webcam_worker is camera_stream
    assert manager.health(7)["viewer_count"] == 2
    assert manager.health(-1)["viewer_count"] == 2
    assert capture_opened.wait(timeout=2)
    assert len(captures) == 1

    manager.release(-1)
    assert manager.health(7)["viewer_count"] == 1
    manager.release(7)
    assert manager.health(-1)["state"] == "OFFLINE"
    assert captures[0].release_count == 1


def test_device_process_lock_excludes_a_second_capture_and_releases_cleanly(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(
        "app.cameras.stream.tempfile.gettempdir",
        lambda: str(tmp_path),
    )
    first = _DeviceProcessLock(0)
    second = _DeviceProcessLock(0)

    assert first.acquire()
    try:
        assert not second.acquire()
    finally:
        first.release()

    assert second.acquire()
    second.release()
