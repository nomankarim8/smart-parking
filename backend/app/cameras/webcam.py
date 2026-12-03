from copy import deepcopy
from dataclasses import dataclass
import hashlib
import threading
import time
from uuid import uuid4

import cv2
import numpy as np
from fastapi import HTTPException

from app.cameras.stream import SharedCameraCaptureManager, camera_capture_manager
from app.core.config import settings
from app.services.alpr import ALPRService, alpr_service
from app.services.camera_parking import (
    CameraParkingAutomation,
    ParkingMode,
    camera_parking_automation,
)


_WEBCAM_CAPTURE_ID = -1


class WebcamModeConflict(RuntimeError):
    pass


class WebcamAutomationUnavailable(RuntimeError):
    pass


@dataclass
class _VehicleTrack:
    track_id: str
    vehicle_type: str
    box: tuple[int, int, int, int]
    last_seen: float


@dataclass
class _PlateTrack:
    track_id: str
    vehicle_track_id: str
    box: tuple[int, int, int, int]
    fingerprint: int
    last_seen: float
    last_attempt_at: float
    result: dict


class WebcamRecognitionTracker:
    def __init__(self):
        self._vehicle_tracks: dict[str, _VehicleTrack] = {}
        self._plate_tracks: dict[str, _PlateTrack] = {}
        self._matched_vehicle_tracks: set[str] = set()
        self._next_vehicle_id = 1
        self._next_plate_id = 1

    def reset(self) -> None:
        self._vehicle_tracks.clear()
        self._plate_tracks.clear()
        self._matched_vehicle_tracks.clear()
        self._next_vehicle_id = 1
        self._next_plate_id = 1

    @staticmethod
    def _iou(first: tuple[int, ...] | list[int], second: tuple[int, ...] | list[int]) -> float:
        x1 = max(first[0], second[0])
        y1 = max(first[1], second[1])
        x2 = min(first[2], second[2])
        y2 = min(first[3], second[3])
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        first_area = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
        second_area = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
        union = first_area + second_area - intersection
        return intersection / union if union else 0.0

    @staticmethod
    def _fingerprint(crop: np.ndarray) -> int | None:
        if not isinstance(crop, np.ndarray) or crop.size == 0:
            return None
        gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY) if crop.ndim == 3 else crop
        resized = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
        differences = resized[:, 1:] > resized[:, :-1]
        fingerprint = 0
        for bit, value in enumerate(differences.ravel()):
            if value:
                fingerprint |= 1 << bit
        return fingerprint

    def begin_frame(self) -> None:
        now = time.monotonic()
        ttl = settings.WEBCAM_TRACK_TTL_SECONDS
        self._matched_vehicle_tracks.clear()
        self._vehicle_tracks = {
            track_id: track
            for track_id, track in self._vehicle_tracks.items()
            if now - track.last_seen <= ttl
        }
        self._plate_tracks = {
            track_id: track
            for track_id, track in self._plate_tracks.items()
            if now - track.last_seen <= ttl
        }

    def track_vehicle(self, box: list[int], vehicle_type: str) -> str:
        now = time.monotonic()
        candidates = [
            (self._iou(track.box, box), track)
            for track in self._vehicle_tracks.values()
            if track.vehicle_type == vehicle_type
            and track.track_id not in self._matched_vehicle_tracks
        ]
        best_iou, best_track = max(candidates, key=lambda item: item[0], default=(0.0, None))
        if best_track is None or best_iou < 0.3:
            track_id = f"vehicle-{self._next_vehicle_id}"
            self._next_vehicle_id += 1
            best_track = _VehicleTrack(track_id, vehicle_type, tuple(box), now)
            self._vehicle_tracks[track_id] = best_track
        else:
            best_track.box = tuple(box)
            best_track.last_seen = now
        self._matched_vehicle_tracks.add(best_track.track_id)
        return best_track.track_id

    def match_plate(
        self,
        vehicle_track_id: str,
        box: list[int],
        crop: np.ndarray,
    ) -> tuple[str, dict] | None:
        fingerprint = self._fingerprint(crop)
        if fingerprint is None:
            return None
        now = time.monotonic()
        candidates = []
        for track in self._plate_tracks.values():
            if track.vehicle_track_id != vehicle_track_id:
                continue
            overlap = self._iou(track.box, box)
            hash_distance = (track.fingerprint ^ fingerprint).bit_count()
            if overlap >= 0.2 and hash_distance <= 14:
                candidates.append((overlap - hash_distance / 128, track))
        if not candidates:
            return None
        _, track = max(candidates, key=lambda item: item[0])
        track.box = tuple(box)
        track.fingerprint = fingerprint
        track.last_seen = now
        cooldown = (
            settings.WEBCAM_PLATE_RECOGNITION_COOLDOWN_SECONDS
            if track.result.get("normalized_plate")
            else min(settings.WEBCAM_PLATE_RECOGNITION_COOLDOWN_SECONDS, 1.0)
        )
        if now - track.last_attempt_at < cooldown:
            return track.track_id, deepcopy(track.result)
        return None

    def remember_plate(
        self,
        vehicle_track_id: str,
        box: list[int],
        crop: np.ndarray,
        result: dict,
    ) -> str:
        fingerprint = self._fingerprint(crop)
        if fingerprint is None:
            fingerprint = 0
        now = time.monotonic()
        candidates = []
        for track in self._plate_tracks.values():
            if track.vehicle_track_id != vehicle_track_id:
                continue
            overlap = self._iou(track.box, box)
            hash_distance = (track.fingerprint ^ fingerprint).bit_count()
            if overlap >= 0.2 and hash_distance <= 14:
                candidates.append((overlap - hash_distance / 128, track))
        if candidates:
            _, track = max(candidates, key=lambda item: item[0])
            track.box = tuple(box)
            track.fingerprint = fingerprint
            track.last_seen = now
            track.last_attempt_at = now
            track.result = deepcopy(result)
            return track.track_id

        track_id = f"plate-{self._next_plate_id}"
        self._next_plate_id += 1
        self._plate_tracks[track_id] = _PlateTrack(
            track_id=track_id,
            vehicle_track_id=vehicle_track_id,
            box=tuple(box),
            fingerprint=fingerprint,
            last_seen=now,
            last_attempt_at=now,
            result=deepcopy(result),
        )
        return track_id


class LaptopWebcamService:
    def __init__(
        self,
        capture_manager: SharedCameraCaptureManager = camera_capture_manager,
        inference_service: ALPRService = alpr_service,
        parking_automation: CameraParkingAutomation = camera_parking_automation,
    ):
        self._capture_manager = capture_manager
        self._inference_service = inference_service
        self._parking_automation = parking_automation
        self._lock = threading.RLock()
        self._stop_event: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self._session = None
        self._camera_index = settings.WEBCAM_INDEX
        self._operation_mode: ParkingMode | None = None
        self._operation_camera_id: int | None = None
        self._operator_id: int | None = None
        self._worker_session_id: str | None = None
        self._pending_confirmations: dict[str, dict] = {}
        self._state = "STOPPED"
        self._last_error: str | None = None
        self._latest_result: dict | None = None
        self._last_processed_at: float | None = None
        self._latest_annotated_frame: bytes | None = None
        self._annotated_frame_sequence = 0
        self._processed_frames = 0
        self._last_processed_frame_sequence = 0
        self._recognition_tracker = WebcamRecognitionTracker()

    def start(
        self,
        mode: ParkingMode | None = None,
        camera_id: int | None = None,
        operator_id: int | None = None,
    ) -> dict:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                if (
                    self._operation_mode,
                    self._operation_camera_id,
                    self._operator_id,
                ) == (mode, camera_id, operator_id):
                    return self.status()
                raise WebcamModeConflict(
                    "The laptop webcam is already running in a different mode; stop it before switching."
                )
            if mode is not None and settings.AUTO_ACTION_ENABLED:
                if mode not in {"ENTRY", "EXIT"} or camera_id is None or operator_id is None:
                    raise ValueError("Automatic webcam mode requires an ENTRY/EXIT role, camera, and operator.")
                if (
                    self._inference_service.vehicle_detector is None
                    or self._inference_service.detector is None
                ):
                    raise WebcamAutomationUnavailable(
                        "Automatic parking mode requires both vehicle and license-plate models."
                    )
            camera_index = settings.WEBCAM_INDEX
            if camera_index < 0 or camera_index > settings.CAMERA_MAX_USB_INDEX:
                raise ValueError("WEBCAM_INDEX must be between zero and CAMERA_MAX_USB_INDEX.")
            session = self._capture_manager.acquire(_WEBCAM_CAPTURE_ID, camera_index)
            stop_event = threading.Event()
            worker = threading.Thread(
                target=self._run,
                args=(session, stop_event),
                daemon=True,
                name="laptop-webcam-alpr",
            )
            self._session = session
            self._stop_event = stop_event
            self._thread = worker
            self._camera_index = camera_index
            self._operation_mode = mode
            self._operation_camera_id = camera_id
            self._operator_id = operator_id
            self._worker_session_id = uuid4().hex
            self._pending_confirmations.clear()
            self._state = "STARTING"
            self._last_error = None
            self._latest_result = None
            self._last_processed_at = None
            self._latest_annotated_frame = None
            self._annotated_frame_sequence = 0
            self._processed_frames = 0
            self._last_processed_frame_sequence = 0
            self._recognition_tracker.reset()
            try:
                worker.start()
            except Exception:
                self._state = "ERROR"
                self._last_error = "Unable to start the webcam inference worker."
                self._session = None
                self._capture_manager.release(_WEBCAM_CAPTURE_ID)
                raise
        return self.status()

    def stop(self) -> dict:
        with self._lock:
            worker = self._thread
            stop_event = self._stop_event
            if worker is None or not worker.is_alive():
                self._state = "STOPPED"
                self._operation_mode = None
                self._operation_camera_id = None
                self._operator_id = None
                self._pending_confirmations.clear()
                return self.status()
            self._state = "STOPPING"
            if stop_event is not None:
                stop_event.set()
        worker.join(timeout=settings.WEBCAM_STOP_TIMEOUT_SECONDS)
        with self._lock:
            if worker.is_alive():
                self._last_error = "Webcam worker did not stop before the configured timeout."
            else:
                self._state = "STOPPED"
                self._last_error = None
                self._operation_mode = None
                self._operation_camera_id = None
                self._operator_id = None
                self._pending_confirmations.clear()
        return self.status()

    def status(self) -> dict:
        with self._lock:
            state = self._state
            camera_index = self._camera_index
            last_error = self._last_error
            latest_result = deepcopy(self._latest_result)
            last_processed_at = self._last_processed_at
            thread_alive = self._thread is not None and self._thread.is_alive()
            annotated_frame_available = self._latest_annotated_frame is not None
            processed_frames = self._processed_frames
            last_processed_frame_sequence = self._last_processed_frame_sequence
            operation_mode = self._operation_mode
            operation_camera_id = self._operation_camera_id
            auto_action_enabled = settings.AUTO_ACTION_ENABLED
            self._expire_pending_confirmations_locked()
            pending_confirmation_count = len(self._pending_confirmations)
            pending_confirmations = [
                {
                    "candidate_id": candidate_id,
                    "mode": candidate["mode"],
                    "camera_id": candidate["camera_id"],
                    "detection": deepcopy(candidate["detection"]),
                    "vehicle_confidence": candidate["vehicle_confidence"],
                    "expires_in_seconds": max(
                        0.0,
                        candidate["expires_at"] - time.monotonic(),
                    ),
                    "processing": candidate["processing"],
                }
                for candidate_id, candidate in self._pending_confirmations.items()
            ]
        camera_health = self._capture_manager.health(_WEBCAM_CAPTURE_ID)
        return {
            "state": state,
            "running": thread_alive and state == "RUNNING",
            "camera_index": camera_index,
            "camera_connected": camera_health["state"] == "ONLINE",
            "camera": camera_health,
            "last_error": last_error,
            "last_processed_at": last_processed_at,
            "latest_result": latest_result,
            "annotated_frame_available": annotated_frame_available,
            "processed_frames": processed_frames,
            "last_processed_frame_sequence": last_processed_frame_sequence,
            "operation_mode": operation_mode,
            "operation_camera_id": operation_camera_id,
            "auto_action_enabled": auto_action_enabled,
            "pending_confirmation_count": pending_confirmation_count,
            "pending_confirmations": pending_confirmations,
            "frame_skip": settings.WEBCAM_FRAME_SKIP,
            "recognition_cooldown_seconds": settings.WEBCAM_PLATE_RECOGNITION_COOLDOWN_SECONDS,
            "models": {
                "vehicle_ready": self._inference_service.vehicle_detector is not None,
                "vehicle_status": (
                    "READY" if self._inference_service.vehicle_detector is not None
                    else "LOAD_ERROR" if self._inference_service._vehicle_detector_error
                    else "MISSING"
                ),
                "plate_ready": self._inference_service.detector is not None,
                "plate_status": (
                    "READY" if self._inference_service.detector is not None
                    else "LOAD_ERROR" if self._inference_service._detector_error
                    else "MISSING"
                ),
            },
        }

    def confirm_detection(
        self,
        candidate_id: str,
        operator_id: int,
        confirmed_plate: str,
    ) -> dict:
        if settings.AUTO_ACTION_ENABLED:
            raise HTTPException(409, "Operator confirmation is disabled while automatic actions are enabled.")
        with self._lock:
            if (
                self._operation_mode is None
                or self._operation_camera_id is None
                or self._thread is None
                or not self._thread.is_alive()
                or self._state != "RUNNING"
            ):
                raise HTTPException(409, "Start the webcam in ENTRY or EXIT mode before confirming a detection.")
            self._expire_pending_confirmations_locked()
            candidate = self._pending_confirmations.get(candidate_id)
            if candidate is None:
                raise HTTPException(404, "This webcam detection is no longer available for confirmation.")
            if candidate["processing"]:
                raise HTTPException(409, "This webcam detection is already being confirmed.")
            candidate["processing"] = True
            mode = candidate["mode"]
            camera_id = candidate["camera_id"]
            detection = candidate["detection"]
            vehicle_confidence = candidate["vehicle_confidence"]

        outcome = None
        try:
            outcome = self._parking_automation.confirm_detection(
                mode,
                camera_id,
                operator_id,
                detection,
                vehicle_confidence,
                confirmed_plate,
            )
        finally:
            with self._lock:
                current = self._pending_confirmations.get(candidate_id)
                if outcome is not None and outcome.get("status") != "INVALID_PLATE":
                    self._pending_confirmations.pop(candidate_id, None)
                elif current is not None:
                    current["processing"] = False
                    if outcome is not None:
                        current["detection"]["parking_action"] = deepcopy(outcome)
                if self._latest_result:
                    for plate in self._latest_result.get("plates", []):
                        if plate.get("candidate_id") == candidate_id and outcome is not None:
                            plate["parking_action"] = outcome

        return {
            "confirmation_result": outcome,
            **self.status(),
        }

    def _expire_pending_confirmations_locked(self) -> None:
        now = time.monotonic()
        expired = [
            candidate_id
            for candidate_id, candidate in self._pending_confirmations.items()
            if candidate["expires_at"] <= now
        ]
        for candidate_id in expired:
            self._pending_confirmations.pop(candidate_id, None)

    def _candidate_id(self, plate: dict, plate_index: int) -> str:
        track_id = str(plate.get("plate_track_id") or f"plate-{plate_index}")
        identity = "\0".join(
            (
                track_id,
                str(plate.get("normalized_plate") or ""),
                str(plate.get("raw_text") or ""),
            )
        )
        fingerprint = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
        return f"{self._worker_session_id}:{track_id}:{fingerprint}"

    def _remember_pending_confirmation(
        self,
        candidate_id: str,
        mode: ParkingMode,
        camera_id: int,
        detection: dict,
        vehicle_confidence: float,
    ) -> None:
        with self._lock:
            self._expire_pending_confirmations_locked()
            self._pending_confirmations[candidate_id] = {
                "mode": mode,
                "camera_id": camera_id,
                "detection": deepcopy(detection),
                "vehicle_confidence": vehicle_confidence,
                "expires_at": time.monotonic() + settings.WEBCAM_CONFIRMATION_TTL_SECONDS,
                "processing": False,
            }
            if len(self._pending_confirmations) > 100:
                oldest = min(
                    self._pending_confirmations,
                    key=lambda key: self._pending_confirmations[key]["expires_at"],
                )
                self._pending_confirmations.pop(oldest, None)

    def wait_for_first_frame(self, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if self._latest_annotated_frame is not None:
                    return True
                worker = self._thread
                state = self._state
            if worker is None or not worker.is_alive() or state == "ERROR":
                return False
            time.sleep(0.05)
        return False

    def stream_frames(self):
        last_sequence = 0
        while True:
            with self._lock:
                frame = self._latest_annotated_frame
                sequence = self._annotated_frame_sequence
                state = self._state
                worker_alive = self._thread is not None and self._thread.is_alive()
            if frame is not None and sequence != last_sequence:
                last_sequence = sequence
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Cache-Control: no-cache\r\n\r\n"
                    + frame
                    + b"\r\n"
                )
            elif not worker_alive and state not in {"STARTING", "RUNNING", "STOPPING"}:
                return
            time.sleep(0.05)

    def _annotate_frame(self, frame: np.ndarray, result: dict) -> np.ndarray:
        annotated = frame.copy()

        def draw_label(x: int, y: int, text: str, color: tuple[int, int, int]) -> None:
            text = text[:100]
            (text_width, text_height), baseline = cv2.getTextSize(
                text,
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                1,
            )
            top = max(0, y - text_height - baseline - 6)
            cv2.rectangle(
                annotated,
                (x, top),
                (min(annotated.shape[1] - 1, x + text_width + 6), y),
                color,
                thickness=-1,
            )
            cv2.putText(
                annotated,
                text,
                (x + 3, max(text_height + 2, y - baseline - 3)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (0, 0, 0),
                1,
                cv2.LINE_AA,
            )

        for vehicle in result.get("vehicles", []):
            x1, y1, x2, y2 = vehicle["box"]
            color = (0, 220, 0)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            label = f"{vehicle['vehicle_type']} {vehicle['confidence']:.3f}"
            draw_label(x1, y1, label, color)

        for plate in result.get("plates", []):
            x1, y1, x2, y2 = plate["plate_box"]
            color = (0, 220, 255)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            text = plate.get("normalized_plate") or plate.get("raw_text") or plate.get("status", "OCR_PENDING")
            if not text.isascii():
                text = plate.get("normalized_plate") or plate.get("status", "OCR_PENDING")
            action = plate.get("parking_action")
            if action:
                text = f"{text} - {action['status']}"
            label = (
                f"DET {plate['detection_confidence']:.3f} "
                f"OCR {plate['confidence']:.3f} {text}"
            )
            draw_label(x1, y1, label, color)

        status_parts = ["WEBCAM", result.get("status", "PROCESSING")]
        if self._inference_service.vehicle_detector is None:
            model_status = "LOAD_ERROR" if self._inference_service._vehicle_detector_error else "MISSING"
            status_parts.append(f"VEHICLE MODEL {model_status}")
        if self._inference_service.detector is None:
            model_status = "LOAD_ERROR" if self._inference_service._detector_error else "MISSING"
            status_parts.append(f"PLATE MODEL {model_status}")
        cv2.putText(
            annotated,
            " | ".join(status_parts),
            (10, 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (40, 240, 240),
            2,
            cv2.LINE_AA,
        )
        return annotated

    def _run(self, session, stop_event: threading.Event) -> None:
        started_at = time.monotonic()
        with session.lock:
            last_processed_sequence = session.frame_sequence
        try:
            while not stop_event.is_set():
                with session.lock:
                    encoded_frame = session.latest_frame
                    frame_sequence = session.frame_sequence
                    capture_error = session.last_error
                    last_success_at = session.last_success_at
                if encoded_frame is None:
                    if (
                        capture_error
                        and time.monotonic() - started_at >= settings.WEBCAM_START_TIMEOUT_SECONDS
                    ):
                        with self._lock:
                            self._state = "ERROR"
                            self._last_error = capture_error
                        return
                    stop_event.wait(0.05)
                    continue
                if capture_error or (
                    last_success_at is None
                    or time.time() - last_success_at > settings.WEBCAM_START_TIMEOUT_SECONDS
                ):
                    with self._lock:
                        self._state = "ERROR"
                        self._last_error = capture_error or "No fresh webcam frame is available."
                    stop_event.wait(0.1)
                    continue
                if frame_sequence - last_processed_sequence < settings.WEBCAM_FRAME_SKIP:
                    stop_event.wait(0.01)
                    continue
                frame = cv2.imdecode(
                    np.frombuffer(encoded_frame, dtype=np.uint8),
                    cv2.IMREAD_COLOR,
                )
                if frame is None:
                    raise RuntimeError("OpenCV could not decode a captured webcam frame.")
                result = self._inference_service.process_frame(
                    frame,
                    recognition_cache=self._recognition_tracker,
                )
                with self._lock:
                    operation_mode = self._operation_mode
                    operation_camera_id = self._operation_camera_id
                    operator_id = self._operator_id
                if operation_mode and operation_camera_id and operator_id:
                    vehicles = result.get("vehicles", [])
                    for plate_index, plate in enumerate(result.get("plates", [])):
                        vehicle_index = plate.get("vehicle_index")
                        vehicle_confidence = 0.0
                        if isinstance(vehicle_index, int) and 0 <= vehicle_index < len(vehicles):
                            vehicle_confidence = vehicles[vehicle_index].get("confidence", 0.0)
                        if settings.AUTO_ACTION_ENABLED:
                            plate["parking_action"] = self._parking_automation.process_detection(
                                operation_mode,
                                operation_camera_id,
                                operator_id,
                                plate,
                                vehicle_confidence,
                            )
                        else:
                            candidate_id = self._candidate_id(plate, plate_index)
                            self._remember_pending_confirmation(
                                candidate_id,
                                operation_mode,
                                operation_camera_id,
                                plate,
                                vehicle_confidence,
                            )
                            plate["candidate_id"] = candidate_id
                            plate["parking_action"] = {
                                "status": "AWAITING_OPERATOR_CONFIRMATION",
                                "detail": "Review or correct the plate, then confirm the parking action.",
                            }
                elif result.get("plates") and not operation_mode:
                    for plate in result["plates"]:
                        plate["parking_action"] = {"status": "OBSERVATION_ONLY"}
                annotated = self._annotate_frame(frame, result)
                encoded_ok, annotated_frame = cv2.imencode(
                    ".jpg",
                    annotated,
                    [int(cv2.IMWRITE_JPEG_QUALITY), 82],
                )
                if not encoded_ok:
                    raise RuntimeError("OpenCV could not encode the annotated webcam frame.")
                with self._lock:
                    self._latest_result = result
                    self._last_processed_at = time.time()
                    self._latest_annotated_frame = annotated_frame.tobytes()
                    self._annotated_frame_sequence += 1
                    self._processed_frames += 1
                    self._last_processed_frame_sequence = frame_sequence
                    self._last_error = result.get("error")
                    if self._state != "STOPPING":
                        self._state = "RUNNING"
                last_processed_sequence = frame_sequence
                stop_event.wait(settings.WEBCAM_INFERENCE_INTERVAL_SECONDS)
        except Exception as exc:
            with self._lock:
                self._state = "ERROR"
                self._last_error = f"{type(exc).__name__}: {str(exc)[:240]}"
        finally:
            self._capture_manager.release(_WEBCAM_CAPTURE_ID)
            with self._lock:
                self._session = None
                if self._state not in {"ERROR", "STOPPING"}:
                    self._state = "STOPPED"


laptop_webcam_service = LaptopWebcamService()
