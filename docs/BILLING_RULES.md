# Billing Rules

The centralized `backend/app/services/billing.py::calculate` function is authoritative.

Supported overnight policies:

- `disabled`: no additional overnight charge.
- `single`: one overnight charge when the session crosses at least one midnight.
- `per_night`: one overnight charge for each midnight crossed.

Billing applies the grace period first, enforces the configured daily maximum, and adds the configured overnight charge. A session within the grace period has no hourly charge, but an applicable overnight charge is still evaluated independently.
