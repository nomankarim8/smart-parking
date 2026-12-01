import threading
import time
from pathlib import Path
from typing import Generator, Union

import cv2


class _CaptureSession:
    def __init__(self, camera_id: int, source: Union[str, int]):
        self.camera_id = camera_id
        self.source = source
        self.latest_frame: bytes | None = None
        self.viewer_count = 0
        self.running = True
        self.last_success_at: float | None = None
        self.last_error: str | None = None
        self.reconnection_count = 0
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._capture_loop, daemon=True, name=f"camera-{camera_id}")

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.running = False

    def _open(self):
        source = int(self.source) if isinstance(self.source, str) and self.source.isdigit() else self.source
        capture = cv2.VideoCapture(source)
        try:
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass
        return capture

    def _capture_loop(self) -> None:
        while self.running:
            capture = self._open()
            if not capture.isOpened():
                with self.lock:
                    self.last_error = "Unable to open configured camera source"
                time.sleep(1)
                continue

            while self.running:
                ok, frame = capture.read()
                if not ok:
                    if isinstance(self.source, str) and Path(self.source).exists():
                        capture.release()
                        capture = self._open()
                        if capture.isOpened():
                            continue
                    with self.lock:
                        self.last_error = "Stalled or interrupted frame read"
                        self.reconnection_count += 1
                    time.sleep(0.5)
                    continue

                height, width = frame.shape[:2]
                if width > 960:
                    scale = 960 / width
                    frame = cv2.resize(frame, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA)
                ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 78])
                if ok:
                    with self.lock:
                        self.latest_frame = encoded.tobytes()
                        self.last_success_at = time.time()
                        self.last_error = None
                time.sleep(0.05)
            capture.release()


class SharedCameraCaptureManager:
    def __init__(self):
        self._sessions: dict[int, _CaptureSession] = {}
        self._lock = threading.Lock()

    def acquire(self, camera_id: int, source: Union[str, int]) -> _CaptureSession:
        with self._lock:
            session = self._sessions.get(camera_id)
            if session is None:
                session = _CaptureSession(camera_id, source)
                self._sessions[camera_id] = session
                session.start()
            elif session.source != source:
                session.stop()
                session = _CaptureSession(camera_id, source)
                self._sessions[camera_id] = session
                session.start()
            session.viewer_count += 1
            return session

    def release(self, camera_id: int) -> None:
        with self._lock:
            session = self._sessions.get(camera_id)
            if session is None:
                return
            session.viewer_count = max(0, session.viewer_count - 1)
            if session.viewer_count == 0:
                session.stop()
                del self._sessions[camera_id]

    def close_all(self) -> None:
        with self._lock:
            for session in self._sessions.values():
                session.stop()
            self._sessions.clear()

    def health(self, camera_id: int) -> dict:
        session = self._sessions.get(camera_id)
        if session is None:
            return {"state": "OFFLINE", "viewer_count": 0, "last_success_at": None, "last_error": None, "reconnection_count": 0}
        stale = session.last_success_at is None or time.time() - session.last_success_at > 10
        return {
            "state": "STALE_FEED" if stale else "ONLINE",
            "viewer_count": session.viewer_count,
            "last_success_at": session.last_success_at,
            "last_error": session.last_error,
            "reconnection_count": session.reconnection_count,
        }


camera_capture_manager = SharedCameraCaptureManager()


class CameraStream:
    def __init__(self, camera_id: int, source: Union[str, int]):
        self.camera_id = camera_id
        self.source = source

    def frames(self) -> Generator[bytes, None, None]:
        session = camera_capture_manager.acquire(self.camera_id, self.source)
        try:
            last_frame: bytes | None = None
            while session.running:
                with session.lock:
                    frame = session.latest_frame
                if frame is not None and frame != last_frame:
                    last_frame = frame
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        b"Cache-Control: no-cache\r\n\r\n"
                        + frame
                        + b"\r\n"
                    )
                time.sleep(0.1)
        finally:
            camera_capture_manager.release(self.camera_id)
