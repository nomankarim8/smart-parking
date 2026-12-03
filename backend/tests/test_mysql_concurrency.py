import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, engine as configured_engine
from app.models.all_models import (
    Payment,
    PaymentMethod,
    PaymentStatus,
    ParkingRecord,
    ParkingSlot,
    ParkingStatus,
    Role,
    SlotStatus,
    User,
    Vehicle,
    VehicleCategory,
)
from app.api.v1.endpoints.parking import entry
from app.api.v1.endpoints.parking import exit_vehicle
from app.schemas.models import EntryIn, ExitIn


TEST_DATABASE_NAME = os.getenv("MYSQL_TEST_DB_NAME", "")
pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_NAME,
    reason="Set MYSQL_TEST_DB_NAME to a disposable database named smart_parking_test_*.",
)


@pytest.fixture
def mysql_database():
    if not TEST_DATABASE_NAME.startswith("smart_parking_test_"):
        pytest.fail("MYSQL_TEST_DB_NAME must identify a disposable smart_parking_test_* database.")
    test_engine = create_engine(configured_engine.url.set(database=TEST_DATABASE_NAME), pool_pre_ping=True)
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    factory = sessionmaker(bind=test_engine, expire_on_commit=False)

    with Session(test_engine) as db:
        role = Role(role_name="ADMIN", description="MySQL concurrency test")
        category = VehicleCategory(category_name="CAR")
        db.add_all((role, category))
        db.flush()
        user = User(
            username="mysql-test-admin",
            email="mysql-test-admin@example.test",
            password_hash="test-only",
            full_name="MySQL Test",
            role_id=role.role_id,
        )
        db.add(user)
        db.flush()
        db.add_all(
            ParkingSlot(
                slot_number="T{:02d}".format(number),
                category_id=category.category_id,
                status=SlotStatus.AVAILABLE,
            )
            for number in range(1, 3)
        )
        db.commit()
        user_id = user.user_id
        category_id = category.category_id

    yield factory, user_id, category_id
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


def _attempt_entry(factory, user_id, category_id, plate):
    with factory() as db:
        user = SimpleNamespace(user_id=user_id)
        try:
            result = entry(EntryIn(license_plate=plate, category_id=category_id), db, user)
            return ("created", result["record_id"])
        except HTTPException as exc:
            return ("rejected", exc.status_code)


def test_mysql_concurrent_same_vehicle_creates_at_most_one_active_session(mysql_database):
    factory, user_id, category_id = mysql_database
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda _: _attempt_entry(factory, user_id, category_id, "TEST VEHICLE 01"),
            range(2),
        ))

    assert sum(result[0] == "created" for result in results) == 1
    assert sum(result == ("rejected", 409) for result in results) == 1
    with factory() as db:
        assert db.query(ParkingRecord).filter_by(status=ParkingStatus.PARKED).count() == 1
        assert db.query(ParkingSlot).filter_by(status=SlotStatus.OCCUPIED).count() == 1


def test_mysql_concurrent_distinct_vehicles_do_not_overallocate_same_slot(mysql_database):
    factory, user_id, category_id = mysql_database
    with factory() as db:
        second_slot = db.query(ParkingSlot).filter_by(slot_number="T02").one()
        db.delete(second_slot)
        db.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda plate: _attempt_entry(factory, user_id, category_id, plate),
            ("TEST VEHICLE 02", "TEST VEHICLE 03"),
        ))

    assert sum(result[0] == "created" for result in results) == 1
    assert sum(result == ("rejected", 409) for result in results) == 1
    with factory() as db:
        assert db.query(ParkingRecord).filter_by(status=ParkingStatus.PARKED).count() == 1
        assert db.query(ParkingSlot).filter_by(status=SlotStatus.OCCUPIED).count() == 1


def test_mysql_failed_entry_rolls_back_vehicle_insert(mysql_database):
    factory, _user_id, category_id = mysql_database
    with factory() as db:
        for slot in db.query(ParkingSlot).all():
            slot.status = SlotStatus.MAINTENANCE
        db.commit()

    with factory() as db:
        with pytest.raises(HTTPException) as exc_info:
            entry(
                EntryIn(license_plate="ROLLBACK VEHICLE 01", category_id=category_id),
                db,
                SimpleNamespace(user_id=1),
            )
        assert exc_info.value.status_code == 409

    with factory() as db:
        assert db.query(Vehicle).filter_by(
            normalized_plate="ROLLBACK VEHICLE 01"
        ).count() == 0
        assert db.query(ParkingRecord).filter_by(
            status=ParkingStatus.PARKED
        ).count() == 0


def test_mysql_duplicate_exit_request_creates_one_payment(mysql_database):
    factory, user_id, category_id = mysql_database
    with factory() as db:
        from app.models.all_models import PricingRule

        vehicle = Vehicle(
            plate_number="DHAKA METRO GA 12-3456",
            normalized_plate="DHAKA METRO GA 12-3456",
            category_id=category_id,
        )
        db.add(vehicle)
        db.flush()
        slot = db.query(ParkingSlot).filter_by(status=SlotStatus.AVAILABLE).first()
        slot.status = SlotStatus.OCCUPIED
        slot.current_vehicle_id = vehicle.vehicle_id
        record = ParkingRecord(
            vehicle_id=vehicle.vehicle_id,
            slot_id=slot.slot_id,
            status=ParkingStatus.PARKED,
            entry_time=datetime.utcnow() - timedelta(hours=1),
        )
        db.add(record)
        db.add(PricingRule(
            category_id=category_id,
            hourly_rate=50,
            min_charge=50,
            grace_period_minutes=15,
            daily_max_charge=500,
            overnight_charge=100,
            overnight_policy="per_night",
            is_active=True,
        ))
        db.commit()
        record_id = record.record_id

    def attempt_exit(_):
        with factory() as db:
            user = SimpleNamespace(user_id=user_id)
            try:
                exit_vehicle(
                    ExitIn(license_plate="DHAKA METRO GA 12-3456", payment_method="CASH"),
                    db,
                    user,
                )
                return "created"
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_exit, range(2)))

    assert sum(result == "created" for result in results) == 1, results
    assert sum(result in (404, 409) for result in results) == 1, results
    with factory() as db:
        assert db.query(Payment).filter_by(record_id=record_id).count() == 1
