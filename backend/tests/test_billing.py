from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.all_models import PricingRule
from app.services.billing import calculate


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as session:
        yield session
    engine.dispose()


def add_rule(db, **overrides):
    values = {
        "category_id": 1,
        "hourly_rate": 50,
        "min_charge": 50,
        "grace_period_minutes": 15,
        "daily_max_charge": 500,
        "overnight_charge": 100,
        "overnight_policy": "per_night",
        "is_active": True,
    }
    values.update(overrides)
    rule = PricingRule(**values)
    db.add(rule)
    db.commit()
    return rule


def test_same_day_billing(db):
    add_rule(db)
    result = calculate(db, 1, datetime(2026, 1, 1, 9), datetime(2026, 1, 1, 11))
    assert result["amount"] == 100
    assert result["overnight_count"] == 0


def test_crosses_midnight_once(db):
    add_rule(db)
    result = calculate(db, 1, datetime(2026, 1, 1, 23), datetime(2026, 1, 2, 2))
    assert result["overnight_count"] == 1
    assert result["overnight_amount"] == 100


def test_multiple_nights(db):
    add_rule(db)
    result = calculate(db, 1, datetime(2026, 1, 1, 22), datetime(2026, 1, 4, 2))
    assert result["overnight_count"] == 3
    assert result["overnight_amount"] == 300


def test_crossing_midnight_with_grace(db):
    add_rule(db)
    result = calculate(db, 1, datetime(2026, 1, 1, 23, 50), datetime(2026, 1, 2, 0, 5))
    assert result["minutes"] == 15
    assert result["hourly_amount"] == 0
    assert result["overnight_amount"] == 100


def test_daily_max_cap(db):
    add_rule(db, hourly_rate=100, daily_max_charge=500)
    result = calculate(db, 1, datetime(2026, 1, 1, 9), datetime(2026, 1, 3, 9))
    assert result["amount"] == 1500


def test_disabled_overnight_policy(db):
    add_rule(db, overnight_policy="disabled")
    result = calculate(db, 1, datetime(2026, 1, 1, 23), datetime(2026, 1, 2, 2))
    assert result["overnight_amount"] == 0


def test_single_overnight_policy(db):
    add_rule(db, overnight_policy="single")
    result = calculate(db, 1, datetime(2026, 1, 1, 22), datetime(2026, 1, 4, 2))
    assert result["overnight_amount"] == 100


def test_exact_midnight_boundary(db):
    add_rule(db)
    result = calculate(db, 1, datetime(2026, 1, 1, 23), datetime(2026, 1, 2))
    assert result["overnight_count"] == 1
    assert result["amount"] == 150


def test_missing_pricing_rule(db):
    with pytest.raises(ValueError, match="No active pricing rule"):
        calculate(db, 999, datetime(2026, 1, 1), datetime(2026, 1, 1, 1))


def test_invalid_pricing_policy(db):
    add_rule(db, overnight_policy="invalid")
    with pytest.raises(ValueError, match="invalid overnight pricing policy"):
        calculate(db, 1, datetime(2026, 1, 1), datetime(2026, 1, 1, 1))


def test_asia_dhaka_aware_billing(db):
    add_rule(db)
    entry = datetime(2026, 1, 1, 17, tzinfo=timezone.utc)
    exit = datetime(2026, 1, 1, 20, tzinfo=timezone.utc)
    result = calculate(db, 1, entry, exit)
    assert result["overnight_count"] == 1
