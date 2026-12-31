# Authentication & Authorization

Authentication is stateless-first using **HS256-signed JWTs**, augmented with **server-side revocation** so logout and password changes take effect immediately.

## Endpoints

| Method | Path | Auth | Rate-Limited | Description |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Yes | Creates user, returns Bearer JWT |
| `POST` | `/api/auth/login` | Public | Yes | Verifies credentials, returns Bearer JWT |
| `GET` | `/api/auth/me` | Bearer | No | Returns current user profile |
| `PATCH` | `/api/auth/me` | Bearer | No | Updates `name` / `username` |
| `POST` | `/api/auth/me/password` | Bearer | Yes | Changes password & invalidates all prior tokens |
| `POST` | `/api/auth/logout` | Bearer | No | Revokes the current token's `jti` |

## Token Claims & Validation Flow

Every access token contains:

- `sub`: User ID (string)
- `jti`: Unique UUIDv4 token identifier
- `iat`: Issued-at UTC timestamp
- `exp`: Expiration UTC timestamp (default: `ACCESS_TOKEN_EXPIRE_MINUTES=60`)

On every authenticated request, `get_current_user` in `apps/api/src/dependencies.py`:

1. Verifies the JWT signature (`HS256`) and expiration against `settings.secret_key`.
2. Loads the `User` from the database.
3. Checks `revoked_tokens` for the token's `jti`.
4. Compares `iat` against `user.password_changed_at` — any token issued before the last password change is rejected with `401 Unauthorized`.

## Bounded Revocation Table

When `revoke_token()` runs on `/api/auth/logout`, it automatically prunes entries older than `ACCESS_TOKEN_EXPIRE_MINUTES + 60` minutes so `revoked_tokens` cannot grow without bound.

## Rate Limiting & Trusted Proxies

Auth endpoints use `slowapi` with `_get_client_ip()`:
- `X-Forwarded-For` is **only** trusted when the direct peer IP is in a loopback or RFC 1918 / ULA private range (e.g., Caddy or Docker bridge).
- Untrusted direct clients cannot spoof `X-Forwarded-For` to bypass rate limits.

## Ownership Scoping (IDOR Prevention)

Every domain service function takes `owner_id: int` from `current.user_id` (never from the request body) and filters queries by `Model.owner_id == owner_id`. Unauthorized lookups return `404 Not Found` to avoid leaking resource existence.
