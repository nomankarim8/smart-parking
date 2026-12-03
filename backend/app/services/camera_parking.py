import logging
import threading
import time
from typing import Literal

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.all_models import (
    Camera,
    CameraRole,
    CameraType,
    User,
    VehicleCategory,
)
from app.schemas.models import EntryIn, ExitIn
from app.services.camera_sources import validate_camera_source
from app.services.plate import parse_plate

logger = logging.getLogger(__name__)
ParkingMode = Literal["ENTRY", "EXIT"]


class CameraParkingAutomation:
    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory
        self._lock = threading.Lock()
        self._recent_actions: dict[tuple[str, str], tuple[float, dict]] = {}

    def process_detection(
        self,
        mode: ParkingMode,
        camera_id: int,
        operator_id: int,
        detection: dict,
        vehicle_confidence: float,
        manual_confirmation: bool = False,
        confirmed_plate: str | None = None,
    ) -> dict:
        raw_text = str(
            confirmed_plate if manual_confirmation else detection.get("raw_text") or ""
        ).strip()
        parsed = parse_plate(raw_text)
        normalized_plate = (
            parsed["normalized_plate"]
            if manual_confirmation
            else str(detection.get("normalized_plate") or "").strip()
        )
        confidence = self._confidence(detection.get("confidence"))
        plate_confidence = self._confidence(detection.get("detection_confidence"))
        vehicle_confidence = self._confidence(vehicle_confidence)

        if manual_confirmation:
            if not parsed.get("valid"):
                return {
                    "status": "INVALID_PLATE",
                    "detail": "Enter a valid Bangladesh number plate before confirming this action.",
                }
        elif (
            detection.get("status") != "OCR_COMPLETE"
            or detection.get("verification_required") is not False
            or not parsed.get("valid")
            or normalized_plate != parsed.get("normalized_plate")
            or confidence < max(
                settings.OCR_CONFIDENCE_THRESHOLD,
                settings.ALPR_CONFIDENCE_THRESHOLD,
            )
            or plate_confidence < settings.PLATE_CONFIDENCE_THRESHOLD
            or vehicle_confidence < settings.VEHICLE_CONFIDENCE_THRESHOLD
        ):
            return {
                "status": "MANUAL_CONFIRMATION_REQUIRED",
                "detail": "Plate or vehicle recognition did not meet the automatic transaction thresholds.",
            }

        category_name = parsed.get("vehicle_category")
        detected_category = str(detection.get("vehicle_type") or "").strip().upper()
        if mode == "ENTRY":
            if (
                not manual_confirmation
                and category_name
                and detected_category
                and category_name != detected_category
            ):
                return {
                    "status": "MANUAL_CONFIRMATION_REQUIRED",
                    "detail": "Detected vehicle class conflicts with the plate-derived category.",
                }
            category_name = category_name or detected_category
            if not category_name:
                return {
                    "status": "MANUAL_CONFIRMATION_REQUIRED",
                    "detail": "Vehicle category could not be determined.",
                }

        key = (mode, normalized_plate)
        reserved = self._reserve_action(key)
        if reserved is not None:
            return reserved

        db: Session = self._session_factory()
        try:
            operator = db.query(User).filter_by(
                user_id=operator_id,
                is_active=True,
            ).first()
            if not operator or not operator.role or operator.role.role_name not in {
                "SUPER_ADMIN",
                "ADMIN",
                "OPERATOR",
            }:
                raise HTTPException(403, "The camera operator is no longer authorized.")

            camera = db.get(Camera, camera_id)
            expected_role = CameraRole.ENTRY if mode == "ENTRY" else CameraRole.EXIT
            if not camera or camera.camera_role != expected_role:
                raise HTTPException(409, f"Camera is no longer configured for {mode}.")
            if camera.camera_type != CameraType.USB:
                raise HTTPException(409, "Automatic parking actions require a configured local USB webcam.")
            try:
                source = validate_camera_source(camera.camera_type, camera.stream_url)
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc
            if source is None or int(source) != settings.WEBCAM_INDEX:
                raise HTTPException(
                    409,
                    "Configured camera source does not match the active laptop webcam index.",
                )

            from app.api.v1.endpoints.parking import entry, exit_vehicle

            if mode == "ENTRY":
                category = db.query(VehicleCategory).filter(
                    VehicleCategory.category_name.ilike(category_name)
                ).first()
                if not category:
                    raise HTTPException(
                        409,
                        "Detected vehicle category is not configured; operator review is required.",
                    )
                response = entry(
                    EntryIn(
                        license_plate=normalized_plate,
                        category_id=category.category_id,
                        ocr_confidence=confidence,
                        raw_ocr_text=raw_text,
                        ocr_language=detection.get("ocr_language"),
                        manual_confirmation=manual_confirmation,
                        camera_id=camera_id,
                    ),
                    db,
                    operator,
                )
                outcome = {
                    "status": "ENTRY_CREATED",
                    "record_id": response["record_id"],
                    "plate": response["license_plate"],
                    "slot": response["slot"],
                }
            else:
                response = exit_vehicle(
                    ExitIn(
                        license_plate=normalized_plate,
                        payment_method="CASH",
                        ocr_confidence=confidence,
                        raw_ocr_text=raw_text,
                        ocr_language=detection.get("ocr_language"),
                        manual_confirmation=manual_confirmation,
                        camera_id=camera_id,
                    ),
                    db,
                    operator,
                )
                outcome = {
                    "status": (
                        "EXIT_NO_CHARGE"
                        if response["payment_status"] == "PAID"
                        else "PAYMENT_PENDING"
                    ),
                    "record_id": response["record_id"],
                    "plate": response["license_plate"],
                    "slot": response["slot"],
                    "payment_status": response["payment_status"],
                    "payment_method": response["payment_method"],
                    "net_amount": response["net_amount"],
                }
        except HTTPException as exc:
            db.rollback()
            detail = str(exc.detail)
            outcome = {
                "status": "BLOCKED" if "blacklist" in detail.lower() else "REJECTED",
                "detail": detail,
                "http_status": exc.status_code,
            }
        except SQLAlchemyError:
            db.rollback()
            logger.exception("Camera-triggered parking transaction failed")
            outcome = {
                "status": "FAILED",
                "detail": "Database operation failed; no automatic parking transaction was completed.",
            }
        finally:
            db.close()

        self._remember_action(key, outcome)
        return outcome

    def confirm_detection(
        self,
        mode: ParkingMode,
        camera_id: int,
        operator_id: int,
        detection: dict,
        vehicle_confidence: float,
        confirmed_plate: str,
    ) -> dict:
        parsed = parse_plate(confirmed_plate)
        if not parsed.get("valid"):
            return {
                "status": "INVALID_PLATE",
                "detail": "Enter a valid Bangladesh number plate before confirming this action.",
            }
        return self.process_detection(
            mode,
            camera_id,
            operator_id,
            detection,
            vehicle_confidence,
            manual_confirmation=True,
            confirmed_plate=parsed["normalized_plate"],
        )

    @staticmethod
    def _confidence(value) -> float:
        try:
            confidence = float(value)
        except (TypeError, ValueError):
            return 0.0
        return confidence if 0.0 <= confidence <= 1.0 else 0.0

    def _reserve_action(self, key: tuple[str, str]) -> dict | None:
        now = time.monotonic()
        cooldown = settings.WEBCAM_PARKING_ACTION_COOLDOWN_SECONDS
        with self._lock:
            expired = [
                action_key
                for action_key, (created_at, _) in self._recent_actions.items()
                if now - created_at >= cooldown
            ]
            for action_key in expired:
                self._recent_actions.pop(action_key, None)
            previous = self._recent_actions.get(key)
            if previous:
                prior_outcome = previous[1]
                return {
                    "status": "DUPLICATE_SUPPRESSED",
                    "detail": "A recent camera action for this plate was already handled.",
                    "previous_status": prior_outcome.get("status", "PROCESSING"),
                    "record_id": prior_outcome.get("record_id"),
                }
            self._recent_actions[key] = (now, {"status": "PROCESSING"})
        return None

    def _remember_action(self, key: tuple[str, str], outcome: dict) -> None:
        with self._lock:
            created_at, _ = self._recent_actions.get(
                key,
                (time.monotonic(), {}),
            )
            self._recent_actions[key] = (created_at, outcome)


camera_parking_automation = CameraParkingAutomation()
