import errno
import os
import tempfile
import threading
import time
import platform
from pathlib import Path
from typing import Generator, Union

import cv2


class _DeviceProcessLock:
    def __init__(self, device_index: int):
        self._path = Path(tempfile.gettempdir()) / f"smart-parking-webcam-{device_index}.lock"
        self._file = None

    def acquire(self) -> bool:
        lock_file = self._path.open("a+b")
        if lock_file.seek(0, os.SEEK_END) == 0:
            lock_file.write(b"\0")
            lock_file.flush()
        lock_file.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            lock_file.close()
            if exc.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                return False
            raise
        self._file = lock_file
        return True

    def release(self) -> None:
        lock_file = self._file
        if lock_file is None:
            return
        try:
            lock_file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
        finally:
            lock_file.close()
            self._file = None


class _CaptureSession:
    def __init__(self, camera_id: int, source: Union[str, int]):
        self.camera_id = camera_id
        self.source = source
        self.latest_frame: bytes | None = None
        self.frame_sequence = 0
        self.viewer_count = 0
        self.running = True
        self.last_success_at: float | None = None
        self.last_error: str | None = None
        self.reconnection_count = 0
        device_index = (
            int(source)
            if isinstance(source, int) or (isinstance(source, str) and source.isdigit())
            else None
        )
        self._device_process_lock = (
            _DeviceProcessLock(device_index) if device_index is not None else None
        )
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._capture_loop, daemon=True, name=f"camera-{camera_id}")

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.running = False
        if self.thread.is_alive() and self.thread is not threading.current_thread():
            self.thread.join(timeout=3)

    def _open(self):
        source = int(self.source) if isinstance(self.source, str) and self.source.isdigit() else self.source
        if isinstance(source, int) and platform.system() == "Windows":
            capture = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        else:
            capture = cv2.VideoCapture(source)
        try:
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass
        return capture

    def _capture_loop(self) -> None:
        if self._device_process_lock is not None:
            try:
                acquired = self._device_process_lock.acquire()
            except OSError as exc:
                with self.lock:
                    self.last_error = f"Unable to acquire webcam process lock: {exc}"
                    self.running = False
                return
            if not acquired:
                with self.lock:
                    self.last_error = "Laptop webcam is owned by another backend process"
                    self.running = False
                return

        try:
            while self.running:
                capture = self._open()
                if not capture.isOpened():
                    capture.release()
                    with self.lock:
                        self.last_error = "Unable to open configured camera source"
                    time.sleep(1)
                    continue

                try:
                    while self.running:
                        ok, frame = capture.read()
                        if not ok or frame is None:
                            if isinstance(self.source, str) and Path(self.source).is_file():
                                capture.release()
                                capture = self._open()
                                if capture.isOpened():
                                    continue
                            with self.lock:
                                self.last_error = "Stalled or interrupted frame read"
                                self.reconnection_count += 1
                            break

                        height, width = frame.shape[:2]
                        if width > 960:
                            scale = 960 / width
                            frame = cv2.resize(frame, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA)
                        ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 78])
                        if ok:
                            with self.lock:
                                self.latest_frame = encoded.tobytes()
                                self.frame_sequence += 1
                                self.last_success_at = time.time()
                                self.last_error = None
                        time.sleep(0.05)
                finally:
                    capture.release()
                if self.running:
                    time.sleep(0.5)
        finally:
            if self._device_process_lock is not None:
                self._device_process_lock.release()


class SharedCameraCaptureManager:
    def __init__(self):
        self._sessions: dict[int, _CaptureSession] = {}
        self._source_sessions: dict[str, _CaptureSession] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _source_key(source: Union[str, int]) -> str:
        if isinstance(source, str) and source.isdigit():
            return str(int(source))
        return str(source)

    def _remove_session(self, session: _CaptureSession) -> None:
        for camera_id, active_session in list(self._sessions.items()):
            if active_session is session:
                del self._sessions[camera_id]
        source_key = self._source_key(session.source)
        if self._source_sessions.get(source_key) is session:
            del self._source_sessions[source_key]

    def acquire(self, camera_id: int, source: Union[str, int]) -> _CaptureSession:
        source_key = self._source_key(source)
        while True:
            old_session = None
            with self._lock:
                camera_session = self._sessions.get(camera_id)
                if (
                    camera_session is not None
                    and self._source_key(camera_session.source) != source_key
                ):
                    old_session = camera_session
                    self._remove_session(old_session)
                else:
                    session = self._source_sessions.get(source_key)
                    if session is None:
                        session = _CaptureSession(camera_id, source)
                        self._source_sessions[source_key] = session
                        session.start()
                    self._sessions[camera_id] = session
                    with session.lock:
                        session.viewer_count += 1
                    return session
            if old_session is not None:
                old_session.stop()

    def release(self, camera_id: int) -> None:
        stopped_session = None
        with self._lock:
            session = self._sessions.get(camera_id)
            if session is None:
                return
            with session.lock:
                session.viewer_count = max(0, session.viewer_count - 1)
                no_viewers = session.viewer_count == 0
            if no_viewers:
                self._remove_session(session)
                stopped_session = session
        if stopped_session is not None:
            stopped_session.stop()

    def close_all(self) -> None:
        with self._lock:
            sessions = list(set(self._source_sessions.values()))
            self._sessions.clear()
            self._source_sessions.clear()
        for session in sessions:
            session.stop()

    def health(self, camera_id: int) -> dict:
        with self._lock:
            session = self._sessions.get(camera_id)
        if session is None:
            return {
                "state": "OFFLINE",
                "viewer_count": 0,
                "frame_sequence": 0,
                "last_success_at": None,
                "last_error": None,
                "reconnection_count": 0,
            }
        with session.lock:
            last_success_at = session.last_success_at
            last_error = session.last_error
            reconnection_count = session.reconnection_count
            viewer_count = session.viewer_count
            frame_sequence = session.frame_sequence
        stale = last_success_at is None or time.time() - last_success_at > 10
        return {
            "state": "STALE_FEED" if stale else "ONLINE",
            "viewer_count": viewer_count,
            "frame_sequence": frame_sequence,
            "last_success_at": last_success_at,
            "last_error": last_error,
            "reconnection_count": reconnection_count,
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
