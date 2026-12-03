# Skipped Test Analysis

## Most recent full backend run

`python -m pytest -q -rs` completed with **111 passed, 4 skipped**. All four
skips are the MariaDB concurrency tests because `MYSQL_TEST_DB_NAME` was not
configured. The six new camera transaction tests use synthetic AI results and
in-memory SQLite; they do not replace the MariaDB concurrency checks.

No MariaDB connection was made in this pass. The skips are:

| Test | Skip reason |
|---|---|
| `test_mysql_concurrent_same_vehicle_creates_at_most_one_active_session` | `MYSQL_TEST_DB_NAME` was unset; the test module skips unless a disposable `smart_parking_test_*` database is explicitly named. |
| `test_mysql_concurrent_distinct_vehicles_do_not_overallocate_same_slot` | Same guard. |
| `test_mysql_failed_entry_rolls_back_vehicle_insert` | Same guard. |
| `test_mysql_duplicate_exit_request_creates_one_payment` | Same guard. |

The tests refuse a database name outside the disposable prefix. Their fixture
recreates tables only inside that named database. Set `MYSQL_TEST_DB_NAME` to
a separate database beginning with `smart_parking_test_` and rerun before
claiming MariaDB concurrency acceptance. The working database was not accessed
or changed in the most recent run.

## Concurrency coverage still required on MariaDB

- Same-vehicle entry concurrency.
- Competition for the last available slot.
- Failed-entry rollback.
- Duplicate exit/payment concurrency.

The SQLite camera automation tests separately verify failed-entry rollback,
duplicate camera handling, and one pending payment followed by authorized
cash confirmation; SQLite does not prove MariaDB row-lock semantics.

## Previously hanging password-rotation TestClient case

The password-rotation tests were included in the complete backend run and
passed. The test client is context-managed and uses an in-memory SQLite
database with `StaticPool`; no skip or test deletion was used. The former hang
was not reproduced, so this run does not establish a historical root cause.

The full backend run also emitted existing deprecation warnings, including
SQLAlchemy model defaults using `datetime.utcnow()`, Starlette's `httpx`
TestClient integration, and Passlib's Argon2 version lookup. They did not
cause test failures and were not part of this camera-automation change.
