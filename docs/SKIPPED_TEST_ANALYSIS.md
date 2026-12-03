# Skipped Test Analysis

## Final result

**PASS — all tests ran:** `90 passed, 0 skipped` using a newly created,
separate MariaDB database named with the required
`smart_parking_test_*` prefix. The disposable database was dropped after the
run; the configured working database was not changed.

The initial `python -m pytest -q -rs` run, without
`MYSQL_TEST_DB_NAME`, reported `86 passed, 4 skipped`. The four skips were
concurrency/integration tests, not two:

| Test | Skip reason |
|---|---|
| `test_mysql_concurrent_same_vehicle_creates_at_most_one_active_session` | `MYSQL_TEST_DB_NAME` was unset; the test module skips unless a disposable `smart_parking_test_*` database is explicitly named. |
| `test_mysql_concurrent_distinct_vehicles_do_not_overallocate_same_slot` | Same guard. |
| `test_mysql_failed_entry_rolls_back_vehicle_insert` | Same guard. |
| `test_mysql_duplicate_exit_request_creates_one_payment` | Same guard. |

The tests refuse a database name outside the disposable prefix. Their fixture
recreates tables only inside that named database. For the verified run, a
fresh database was created on the configured local MariaDB server at port
3306, all 90 tests passed, and only that disposable database was removed.

## Concurrency coverage verified

- Two simultaneous entries for the same vehicle produced one active session
  and rejected the duplicate.
- Two different vehicles competing for the last available slot did not
  over-allocate it.
- A failed entry with no available slot left no inserted vehicle or active
  parking record.
- Concurrent duplicate exit/payment requests created one payment and rejected
  the duplicate.

## Previously hanging password-rotation TestClient case

The password-rotation module was rerun directly:
`3 passed in 2.49s`. The test client is context-managed and uses an in-memory
SQLite database with `StaticPool`; the login, forced rotation, old-token
revocation, weak-password rejection, and password-reuse checks completed
without hanging. No skip or test deletion was used. The former hang was not
reproduced, so this run does not establish a historical root cause.

The full backend run emitted two dependency deprecation warnings (Starlette's
`httpx` integration and Passlib's Argon2 version lookup); neither caused a
test failure.
