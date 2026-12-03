from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import current_user
from app.api.v1.endpoints import cameras, payments
from app.core.config import settings
from app.core.database import Base, get_db
from app.models.all_models import (
    ActivityLog,
    Blacklist,
    Camera,
    CameraRole,
    CameraType,
    ParkingRecord,
    ParkingSlot,
    ParkingStatus,
    Payment,
    PaymentStatus,
    PlateDetection,
    PricingRule,
    Role,
    SlotStatus,
    User,
    Vehicle,
    VehicleCategory,
)
from app.services.camera_parking import CameraParkingAutomation


def build_db():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    with factory() as db:
        role = Role(role_name="ADMIN", description="Camera automation test")
        db.add(role)
        db.flush()
        operator = User(
            username="camera-operator",
            email="camera-operator@example.test",
            password_hash="test-only",
            full_name="Camera Operator",
            role_id=role.role_id,
        )
        car = VehicleCategory(category_name="CAR")
        motorcycle = VehicleCategory(category_name="MOTORCYCLE")
        db.add_all((operator, car, motorcycle))
        db.flush()
        db.add_all(
            (
                PricingRule(
                    category_id=car.category_id,
                    hourly_rate=50,
                    min_charge=10,
                    grace_period_minutes=0,
                    daily_max_charge=500,
                    overnight_charge=100,
                ),
                PricingRule(
                    category_id=motorcycle.category_id,
                    hourly_rate=20,
                    min_charge=10,
                    grace_period_minutes=0,
                    daily_max_charge=150,
                    overnight_charge=40,
                ),
                ParkingSlot(
                    slot_number="CAR-01",
                    category_id=car.category_id,
                    status=SlotStatus.AVAILABLE,
                ),
                ParkingSlot(
                    slot_number="MOTO-01",
                    category_id=motorcycle.category_id,
                    status=SlotStatus.AVAILABLE,
                ),
                Camera(
                    camera_name="ENTRY-USB",
                    location="Entry",
                    camera_role=CameraRole.ENTRY,
                    camera_type=CameraType.USB,
                    stream_url="0",
                ),
                Camera(
                    camera_name="EXIT-USB",
                    location="Exit",
                    camera_role=CameraRole.EXIT,
                    camera_type=CameraType.USB,
                    stream_url="0",
                ),
            )
        )
        db.commit()
        operator_id = operator.user_id
        entry_camera_id = db.query(Camera).filter_by(camera_role=CameraRole.ENTRY).one().camera_id
        exit_camera_id = db.query(Camera).filter_by(camera_role=CameraRole.EXIT).one().camera_id

    return engine, factory, operator_id, entry_camera_id, exit_camera_id


def recognized_plate(text, vehicle_type, **overrides):
    result = {
        "raw_text": text,
        "normalized_plate": text,
        "confidence": 0.96,
        "detection_confidence": 0.91,
        "vehicle_type": vehicle_type,
        "ocr_language": "en",
        "status": "OCR_COMPLETE",
        "verification_required": False,
    }
    result.update(overrides)
    return result


def test_camera_entry_uses_existing_transaction_for_car_and_motorcycle(monkeypatch):
    monkeypatch.setattr(settings, "WEBCAM_PARKING_ACTION_COOLDOWN_SECONDS", 30)
    engine, factory, operator_id, camera_id, _ = build_db()
    automation = CameraParkingAutomation(factory)

    for plate, vehicle_type, category_name in (
        ("DHAKA METRO GA 12-3456", "CAR", "CAR"),
        ("DHAKA METRO HA 12-3457", "MOTORCYCLE", "MOTORCYCLE"),
    ):
        outcome = automation.process_detection(
            "ENTRY",
            camera_id,
            operator_id,
            recognized_plate(plate, vehicle_type),
            0.94,
        )
        assert outcome["status"] == "ENTRY_CREATED"
        repeated = automation.process_detection(
            "ENTRY",
            camera_id,
            operator_id,
            recognized_plate(plate, vehicle_type),
            0.94,
        )
        assert repeated["status"] == "DUPLICATE_SUPPRESSED"

        with factory() as db:
            vehicle = db.query(Vehicle).filter_by(normalized_plate=plate).one()
            assert vehicle.category.category_name == category_name
            record = db.query(ParkingRecord).filter_by(vehicle_id=vehicle.vehicle_id).one()
            assert record.status == ParkingStatus.PARKED
            assert record.raw_ocr_text == plate
            detection = db.query(PlateDetection).filter_by(parking_record_id=record.record_id).one()
            assert float(detection.confidence) == 0.96
            assert detection.ocr_language == "en"
            assert detection.verification_status == "AUTO_ACCEPTED"

    engine.dispose()


def test_camera_uncertain_plate_requires_operator_and_writes_nothing():
    engine, factory, operator_id, camera_id, _ = build_db()
    automation = CameraParkingAutomation(factory)
    outcome = automation.process_detection(
        "ENTRY",
        camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 12-3456", "CAR", confidence=0.62),
        0.94,
    )

    assert outcome["status"] == "MANUAL_CONFIRMATION_REQUIRED"
    with factory() as db:
        assert db.query(Vehicle).count() == 0
        assert db.query(ParkingRecord).count() == 0
    engine.dispose()


def test_operator_confirmation_creates_entry_and_records_manual_verification():
    engine, factory, operator_id, camera_id, _ = build_db()
    automation = CameraParkingAutomation(factory)
    outcome = automation.confirm_detection(
        "ENTRY",
        camera_id,
        operator_id,
        recognized_plate(
            "uncertain OCR",
            "CAR",
            confidence=0.31,
            verification_required=True,
        ),
        0.42,
        "DHAKA METRO GA 12-3456",
    )

    assert outcome["status"] == "ENTRY_CREATED"
    with factory() as db:
        vehicle = db.query(Vehicle).filter_by(
            normalized_plate="DHAKA METRO GA 12-3456"
        ).one()
        record = db.query(ParkingRecord).filter_by(
            vehicle_id=vehicle.vehicle_id
        ).one()
        detection = db.query(PlateDetection).filter_by(
            parking_record_id=record.record_id
        ).one()
        assert detection.verification_status == "MANUAL_CONFIRMED"
        assert detection.raw_text == "DHAKA METRO GA 12-3456"
        assert float(detection.confidence) == 0.31
        activity = db.query(ActivityLog).filter_by(
            action="PARKING_SESSION_STARTED",
            entity_id=record.record_id,
        ).one()
        assert activity.details["manual_confirmation"] is True
    engine.dispose()


def test_operator_confirmation_rejects_invalid_plate_without_creating_records():
    engine, factory, operator_id, camera_id, _ = build_db()
    automation = CameraParkingAutomation(factory)
    outcome = automation.confirm_detection(
        "ENTRY",
        camera_id,
        operator_id,
        recognized_plate("uncertain OCR", "CAR", verification_required=True),
        0.42,
        "not a valid plate",
    )

    assert outcome["status"] == "INVALID_PLATE"
    with factory() as db:
        assert db.query(Vehicle).count() == 0
        assert db.query(ParkingRecord).count() == 0
    engine.dispose()


def test_camera_full_capacity_rolls_back_new_vehicle():
    engine, factory, operator_id, camera_id, _ = build_db()
    automation = CameraParkingAutomation(factory)
    first = automation.process_detection(
        "ENTRY",
        camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 12-3456", "CAR"),
        0.94,
    )
    assert first["status"] == "ENTRY_CREATED"

    outcome = CameraParkingAutomation(factory).process_detection(
        "ENTRY",
        camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 13-3456", "CAR"),
        0.94,
    )
    assert outcome["status"] == "REJECTED"
    assert "No Available Slot" in outcome["detail"]
    with factory() as db:
        assert db.query(Vehicle).count() == 1
        assert db.query(ParkingRecord).count() == 1
    engine.dispose()


def test_camera_blacklist_is_enforced_and_audited():
    engine, factory, operator_id, camera_id, _ = build_db()
    with factory() as db:
        db.add(
            Blacklist(
                plate_number="DHAKA METRO GA 12-3456",
                reason="Test restriction",
                added_by=operator_id,
                is_active=True,
            )
        )
        db.commit()

    outcome = CameraParkingAutomation(factory).process_detection(
        "ENTRY",
        camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 12-3456", "CAR"),
        0.94,
    )
    assert outcome["status"] == "BLOCKED"
    with factory() as db:
        assert db.query(Vehicle).count() == 0
        assert db.query(ParkingRecord).count() == 0
        assert db.query(ActivityLog).filter_by(action="BLACKLIST_ENTRY_BLOCKED").count() == 1
    engine.dispose()


def test_camera_exit_creates_one_pending_payment_until_authorized_confirmation(monkeypatch):
    engine, factory, operator_id, entry_camera_id, exit_camera_id = build_db()
    monkeypatch.setattr(settings, "WEBCAM_PARKING_ACTION_COOLDOWN_SECONDS", 30)
    entry_result = CameraParkingAutomation(factory).process_detection(
        "ENTRY",
        entry_camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 12-3456", "CAR"),
        0.94,
    )
    assert entry_result["status"] == "ENTRY_CREATED"
    record_id = entry_result["record_id"]
    with factory() as db:
        record = db.get(ParkingRecord, record_id)
        record.entry_time = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
        db.commit()

    exit_result = CameraParkingAutomation(factory).process_detection(
        "EXIT",
        exit_camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 12-3456", "CAR"),
        0.94,
    )
    assert exit_result["status"] == "PAYMENT_PENDING"
    assert exit_result["payment_status"] == "PENDING"

    duplicate_exit = CameraParkingAutomation(factory).process_detection(
        "EXIT",
        exit_camera_id,
        operator_id,
        recognized_plate("DHAKA METRO GA 12-3456", "CAR"),
        0.94,
    )
    assert duplicate_exit["status"] == "REJECTED"
    with factory() as db:
        assert db.query(Payment).filter_by(record_id=record_id).count() == 1
        payment = db.query(Payment).filter_by(record_id=record_id).one()
        assert payment.payment_status == PaymentStatus.PENDING
        record = db.get(ParkingRecord, record_id)
        assert record.status == ParkingStatus.PARKED
        assert record.slot.status == SlotStatus.OCCUPIED
        exit_detection = db.query(PlateDetection).filter_by(
            parking_record_id=record_id,
            camera_id=exit_camera_id,
        ).one()
        assert float(exit_detection.confidence) == 0.96
        assert exit_detection.raw_text == "DHAKA METRO GA 12-3456"
        assert exit_detection.verification_status == "AUTO_ACCEPTED"

    operator = SimpleNamespace(
        user_id=operator_id,
        role=SimpleNamespace(role_name="ADMIN"),
    )
    app = FastAPI()

    def get_test_db():
        with factory() as db:
            yield db

    app.include_router(payments.router, prefix="/payments")
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[current_user] = lambda: operator
    with TestClient(app) as client:
        confirmed = client.post(f"/payments/{record_id}/cash/confirm")
        assert confirmed.status_code == 200
        assert confirmed.json()["payment_status"] == "PAID"
        duplicate_confirmation = client.post(f"/payments/{record_id}/cash/confirm")
        assert duplicate_confirmation.status_code == 409

    with factory() as db:
        assert db.query(Payment).filter_by(record_id=record_id).count() == 1
        record = db.get(ParkingRecord, record_id)
        assert record.status == ParkingStatus.COMPLETED
        assert record.slot.status == SlotStatus.AVAILABLE
        assert record.slot.current_vehicle_id is None
    engine.dispose()


def test_webcam_start_requires_matching_usb_gate_camera(monkeypatch):
    engine, factory, operator_id, entry_camera_id, _ = build_db()
    operator = SimpleNamespace(
        user_id=operator_id,
        role=SimpleNamespace(role_name="ADMIN"),
    )

    class FakeWebcamService:
        def start(self, *args):
            return {"state": "STARTING", "operation_mode": args[0]}

        def status(self):
            return {"state": "RUNNING"}

    monkeypatch.setattr(cameras, "laptop_webcam_service", FakeWebcamService())
    app = FastAPI()

    def get_test_db():
        with factory() as db:
            yield db

    app.include_router(cameras.router, prefix="/cameras")
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[current_user] = lambda: operator
    with TestClient(app) as client:
        response = client.post(
            "/cameras/webcam/start",
            json={"mode": "ENTRY", "camera_id": entry_camera_id},
        )
        assert response.status_code == 202
        assert response.json()["operation_mode"] == "ENTRY"
        wrong_mode = client.post(
            "/cameras/webcam/start",
            json={"mode": "EXIT", "camera_id": entry_camera_id},
        )
        assert wrong_mode.status_code == 422
    engine.dispose()


def test_webcam_confirmation_endpoint_uses_authenticated_operator(monkeypatch):
    engine, factory, operator_id, _, _ = build_db()
    operator = SimpleNamespace(
        user_id=operator_id,
        role=SimpleNamespace(role_name="ADMIN"),
    )

    class FakeWebcamService:
        def __init__(self):
            self.confirmation = None

        def confirm_detection(self, candidate_id, user_id, confirmed_plate):
            self.confirmation = (candidate_id, user_id, confirmed_plate)
            return {"confirmation_result": {"status": "ENTRY_CREATED"}}

    service = FakeWebcamService()
    monkeypatch.setattr(cameras, "laptop_webcam_service", service)
    app = FastAPI()

    def get_test_db():
        with factory() as db:
            yield db

    app.include_router(cameras.router, prefix="/cameras")
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[current_user] = lambda: operator
    with TestClient(app) as client:
        response = client.post(
            "/cameras/webcam/confirm",
            json={
                "candidate_id": "server-held-candidate-123",
                "confirmed_plate": "DHAKA METRO GA 12-3456",
            },
        )
    assert response.status_code == 200
    assert service.confirmation == (
        "server-held-candidate-123",
        operator_id,
        "DHAKA METRO GA 12-3456",
    )
    engine.dispose()
