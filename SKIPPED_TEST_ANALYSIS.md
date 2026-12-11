# Skipped Test Analysis

## Latest run
 
Command: `python -m pytest -q -rs` from `backend`.

The suite reported **117 passed, 4 skipped**. All four skips are in
`tests/test_mysql_concurrency.py` and have the same reason:

> Set `MYSQL_TEST_DB_NAME` to a disposable database named
> `smart_parking_test_*`.
 
Skipped tests:
  
1. `test_mysql_concurrent_same_vehicle_creates_at_most_one_active_session`
2. `test_mysql_concurrent_distinct_vehicles_do_not_overallocate_same_slot`
3. `test_mysql_failed_entry_rolls_back_vehicle_insert`
4. `test_mysql_duplicate_exit_request_creates_one_payment`

`MYSQL_TEST_DB_NAME` was unset in the latest run, so no MariaDB test database
was accessed or modified. These tests are guarded at module level and were not
deleted or disabled.

## Previous MariaDB verification

The earlier acceptance pass recorded a successful run using
`smart_parking_test_acceptance` against XAMPP MariaDB. That historical result
does not replace the four skipped tests in the latest run; this session did
not rerun MariaDB concurrency tests.

## Password-rotation TestClient

The earlier focused tests and browser password-change flow did not reproduce
the reported hang. The current backend suite also completed without hanging;
the password-rotation TestClient tests were among the passing tests.
