# Skipped Test Analysis

## Previous default run

The default run skipped:

1. `test_mysql_concurrent_same_vehicle_creates_at_most_one_active_session`
2. `test_mysql_concurrent_distinct_vehicles_do_not_overallocate_same_slot`

Both skips were caused by `MYSQL_TEST_DB_NAME` not being configured. The test
module requires a disposable database beginning with `smart_parking_test_`.

## Resolution

- Created `smart_parking_test_acceptance`.
- Set `MYSQL_TEST_DB_NAME=smart_parking_test_acceptance`.
- Ran the MariaDB suite with the real XAMPP MariaDB server.
- Both original tests passed.
- An additional duplicate-exit MariaDB test was added and passed.

With the integration database enabled, the complete backend run reported
**78 passed, 0 skipped**.

The password-rotation tests did not hang in the latest run. The focused
TestClient tests passed, and the password-change browser flow also completed
successfully.
