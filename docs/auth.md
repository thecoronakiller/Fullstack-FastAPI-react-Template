# Authentication & Authorization

Authentication is stateless-first using **HS256-signed JWTs**, augmented with **server-side revocation** and **per-user token versioning** so logout and password changes take effect immediately across all sessions.

## Endpoints

| Method | Path | Auth | Rate-Limited | Description |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Yes (IP) | Creates user, returns Bearer JWT |
| `POST` | `/api/auth/login` | Public | Yes (IP + account) | Verifies credentials, returns Bearer JWT |
| `GET` | `/api/auth/me` | Bearer | No | Returns current user profile |
| `PATCH` | `/api/auth/me` | Bearer | Yes (IP) | Updates `name` / `username` |
| `POST` | `/api/auth/me/password` | Bearer | Yes (IP + account) | Changes password & invalidates all prior tokens |
| `POST` | `/api/auth/logout` | Bearer | Yes (IP) | Revokes the current token's `jti` |

## Token Claims & Validation Flow

Every access token contains:

- `sub`: User ID (string)
- `jti`: Unique UUIDv4 token identifier
- `iat`: Issued-at UTC timestamp
- `exp`: Expiration UTC timestamp (default: `ACCESS_TOKEN_EXPIRE_MINUTES=60`)
- `tv`: User `token_version` (incremented atomically on password change)
- `type`: Token purpose (`"access"`)
- `iss`: Issuer (`JWT_ISSUER`, default `"fullstack-template-api"`)
- `aud`: Audience (`JWT_AUDIENCE`, default `"fullstack-template-client"`)

On every authenticated request, `get_current_user` in `apps/api/src/dependencies.py` (and `JwtTokenVerifier` in `apps/api/src/mcp/auth.py`):

1. Verifies the JWT signature (`HS256`), expiration, issuer, audience, required claims, and `type == "access"`.
2. Loads the `User` from the database.
3. Compares `tv` against `user.token_version` — eliminates same-second races on password change across concurrent sessions.
4. Checks `revoked_tokens` for the token's `jti`.
5. Compares `iat` against `user.password_changed_at` as defense-in-depth — any token issued before the last password change is rejected with `401 Unauthorized`.

## Bounded Revocation Table

When `revoke_token()` runs on `/api/auth/logout` or password change, it automatically prunes entries older than `ACCESS_TOKEN_EXPIRE_MINUTES + 60` minutes so `revoked_tokens` cannot grow without bound.

## Rate Limiting & Trusted Proxies

Auth endpoints, `/api/items/*`, and `/mcp` use rate limiting with `get_client_ip()`:
- `X-Forwarded-For` is parsed right-to-left and **only** trusted when the direct peer IP matches `TRUSTED_PROXIES` (default: `127.0.0.1/32,::1/128,172.16.0.0/12`).
- Global IPv6 client addresses are normalized and bucketed to `/64` prefixes to prevent rotation bypasses.
- `/api/auth/login` and `/api/auth/me/password` additionally apply per-account throttling (`429 Too Many Requests` with `Retry-After`).

## Ownership Scoping (IDOR Prevention)

Every domain service function takes `owner_id: int` from `current.user_id` (never from the request body) and filters queries by `Model.owner_id == owner_id`. Unauthorized lookups return `404 Not Found` to avoid leaking resource existence.
