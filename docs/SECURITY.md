# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in this template, please **do not** open a public GitHub issue.

Instead, report it privately via GitHub Security Advisories (*Security → Advisories → Report a vulnerability*) or contact the repository maintainer directly. Please include:

- A clear description of the vulnerability and its potential impact
- Steps to reproduce or a minimal proof of concept
- Any suggested remediation

We aim to acknowledge reports within 72 hours and provide a fix or mitigation plan promptly.

---

## Threat Model

This section documents what this template **does** protect against out of the box, and what remains the **responsibility of the operator or downstream application**.

### Architecture & Trust Boundaries

1. **Untrusted Internet → Reverse Proxy (Caddy / TLS):** All external traffic must terminate TLS at a reverse proxy. Container ports are bound to `127.0.0.1` only.
2. **Reverse Proxy → Application Containers (`web`, `api`):** The frontend and API run as unprivileged non-root users with `no-new-privileges:true`, `cap_drop: ["ALL"]`, and `read_only: true` root filesystems.
3. **API Container → Database (`db`):** PostgreSQL is attached exclusively to an internal Docker network with no host port exposure. Only the `api` service can connect to it.

### Threats Mitigated by Default

| Threat | Mitigation in Template |
| :--- | :--- |
| **Default or weak credentials in production** | `docker-compose.yml` uses `${VAR:?}` (fail-fast on missing env vars). `Settings` validates `ENVIRONMENT` against an explicit allowlist (fail-closed `is_production`), rejects empty/weak/`< 32`-char `SECRET_KEY` values (trimming whitespace), rejects invalid `TRUSTED_PROXIES` CIDRs, and forbids wildcard CORS origins in production. |
| **Database exposed to host / internet & runaway queries** | PostgreSQL defines no `ports:` mapping in `docker-compose.yml`, runs on an isolated internal network, uses `pool_pre_ping=True`, and enforces a 30s `statement_timeout`. |
| **Container privilege escalation, resource exhaustion & image bloat** | Non-root users (`appuser` UID `10001`, `nginx`, `node`), `no-new-privileges:true`, `cap_drop: ["ALL"]` (with minimal `cap_add` on `db`), `read_only: true` with bounded `noexec,nosuid,nodev` `tmpfs` mounts, `mem_limit`/`pids_limit`, digest-pinned base images, separate `production` / `development` Python stages (no `pytest`/`ruff` in prod), and strict `.dockerignore` files. |
| **Unbounded request body DoS** | Pure-ASGI `MaxBodySizeMiddleware` enforces `MAX_REQUEST_BODY_BYTES` (default 1 MB) on both `Content-Length` and streamed chunks (returning `413`/`400`), matched by `client_max_body_size 1m` in Nginx and `request_body { max_size 1MB }` in Caddy. |
| **Password cracking, whitespace passwords & bcrypt 72-byte DoS** | Passwords are hashed with `bcrypt`, strictly bounded to `<= 72` UTF-8 bytes, and new passwords reject whitespace-only values and control characters. Registration emails enforce strict RFC-safe syntax checks. |
| **Login email enumeration via timing** | `authenticate_user` runs a dummy `bcrypt.checkpw` when a user is not found to equalize response latency. |
| **Stolen / logged-out / cross-purpose JWT replay & same-second race** | Access tokens require `exp`, `sub`, `jti`, `iat`, `tv`, `type`, `iss`, and `aud` claims; `type` must be `"access"`; `tv` must match `User.token_version` (incremented atomically on password change); `jti` is revoked on logout and password change; and `iat < password_changed_at` is enforced as defense-in-depth. |
| **Brute-force & X-Forwarded-For spoofing** | Auth endpoints (including `/logout` and `PATCH /me`), `/api/items/*`, and `/mcp` are rate-limited (with per-account throttling on `/login` and `/me/password`). `get_client_ip` parses `X-Forwarded-For` right-to-left only from explicit `TRUSTED_PROXIES` CIDRs and normalizes/buckets global IPv6 addresses to `/64`. |
| **Cross-user data access (IDOR) & UI cache leakage** | All domain queries in the reference `items` service are strictly scoped to `owner_id == current.user_id` with bounded pagination (`limit <= 100`). The frontend scopes query keys by `user.id`, clears `localStorage`/user/cache on logout, auth errors, any `401` response, or failed post-login `/me` lookup. |
| **SQL injection, mass assignment & validation bypass** | SQLAlchemy 2.0 ORM parameterized queries + strict Pydantic validation with `ConfigDict(extra="forbid")` on all write schemas. |
| **XSS, clickjacking, caching & MIME sniffing** | Pure-ASGI `SecurityHeadersMiddleware` emits `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store` / `Pragma: no-cache` on `/api/` and `/mcp`. Nginx adds `object-src 'none'`, `server_tokens off;`, and explicit proxy timeouts without duplicating API headers. |
| **SSRF against private & Tailscale/CGNAT networks** | `src/security/url_validator.py` defaults to `allow_http=False`, blocks backslashes/control chars/whitespace/single-label hosts/obfuscated IPv4 notations, enforces `ip_obj.is_global`, checks IPv6 `ipv4_mapped` / `sixtofour` / `teredo`, blocks `100.64.0.0/10` (CGNAT/Tailscale), and fails closed on empty/invalid DNS results. |
| **API schema reconnaissance in production** | OpenAPI (`/docs`, `/redoc`, `/openapi.json`) is automatically disabled when `is_production` is True (fail-closed). |
| **MCP endpoint auth, DNS rebinding & error disclosure** | Built-in FastAPI `app.mcp()` at `/mcp` enforces `JwtTokenVerifier` (with `tv`/`type`/`iss`/`aud`, revocation & password-age checks), uses async in-process ASGI calls with sanitized errors (no internal URL leaks), applies `McpRateLimitMiddleware`, and validates `Host` headers via `FASTMCP_HTTP_ALLOWED_HOSTS` / `FASTAPI_PUBLIC_URL` (both forwarded in Compose). |
| **Supply-chain & code-level SAST** | CI uses SHA-pinned GitHub Actions, runs Ruff with Bandit (`S`) rules, `pip-audit -r requirements.txt`, and `npm audit --audit-level=moderate`; `.github/dependabot.yml` tracks updates for pip, npm, Docker, and GitHub Actions. |

### Explicit Trade-Offs & Out-of-Scope Responsibilities

Being honest about boundaries is essential when building on top of a template:

- **Open registration vs. account enumeration:** `/api/auth/login` equalizes timing to prevent email enumeration, whereas `/api/auth/register` intentionally returns `409 Conflict` for UX convenience in open-registration apps (which inherently reveals whether an email/username is taken). Enable email verification or invite-only registration before launching a privacy-sensitive public service.

- **JWT storage in `localStorage`:** The starter frontend stores the Bearer token in `localStorage` for simplicity across decoupled API/web origins, mitigated by a strict `Content-Security-Policy`. If your application handles high-sensitivity data or integrates third-party scripts, migrate to `HttpOnly; Secure; SameSite=Lax` cookies with CSRF protection.
- **Single-instance rate limiting:** `slowapi` defaults to in-memory storage. For multi-replica deployments, configure a shared Redis backend (on the internal network, without exposed ports).
- **No built-in MFA, OAuth/OIDC, or email verification:** Registration is open by default for demo convenience. Add email verification, invite-only registration, or OIDC/SSO before launching a public multi-tenant service.
- **DNS rebinding (TOCTOU) on outbound fetches:** `validate_outbound_url` validates resolved IPs at check time; high-security outbound HTTP clients should also pin the resolved IP on the transport layer and disable redirects.
- **Host & infrastructure security:** OS patching, firewall rules (`ufw`/`nftables`), TLS certificate management, encrypted backups, and secret management (e.g., Vault, AWS Secrets Manager, SOPS) are outside the scope of this repository.
