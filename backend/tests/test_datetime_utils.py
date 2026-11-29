from datetime import datetime, timezone

from app.core.datetime_utils import as_utc, serialize_utc


def test_naive_database_timestamp_is_assumed_utc():
    value = datetime(2026, 11, 29, 18, 30)
    assert serialize_utc(value) == "2026-11-29T18:30:00Z"


def test_aware_timestamp_is_normalized_to_utc():
    value = datetime(2026, 11, 30, 0, 30, tzinfo=timezone.utc)
    assert as_utc(value).tzinfo is not None
    assert serialize_utc(value) == "2026-11-30T00:30:00Z"
