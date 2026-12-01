# Authentication Security

## Session modes

- Browser login sets an HttpOnly, SameSite session cookie.
- Browser mutations require a matching `smart_parking_csrf` cookie and
  `X-CSRF-Token` header.
- Bearer tokens remain supported for non-browser API clients.
- Logout clears both authentication and CSRF cookies.

## Login throttling

Failed attempts are persisted in the `login_attempts` table and tracked
separately by normalized account identifier and client IP. A successful login
clears the matching account/IP records. Lockout durations and attempt limits
come from `LOGIN_MAX_ATTEMPTS` and `LOGIN_LOCKOUT_MINUTES`.

Failed login activity is written to the audit log without revealing whether an
account exists in the public login error response.
