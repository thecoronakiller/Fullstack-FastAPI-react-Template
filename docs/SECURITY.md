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
| **Default or weak credentials in production** | `docker-compose.yml` uses `${VAR:?}` (fail-fast on missing env vars). `Settings` rejects empty, weak, or `< 32`-char `SECRET_KEY` values and wildcard CORS origins when `ENVIRONMENT=production`. |
| **Database exposed to host / internet** | PostgreSQL defines no `ports:` mapping in `docker-compose.yml` and runs on an isolated internal network. |
| **Container privilege escalation & image bloat** | Non-root users (`appuser` UID `10001`, `nginx`, `node`), `no-new-privileges:true`, `cap_drop: ["ALL"]` (with minimal `cap_add` on `db`), `read_only: true` with explicit `tmpfs` across `db`/`api`/`web`, plus strict `.dockerignore` files. |
| **Password cracking & bcrypt 72-byte DoS** | Passwords are hashed with `bcrypt` and strictly bounded to `<= 72` UTF-8 bytes in Pydantic schemas and service helpers. |
| **Login email enumeration via timing** | `authenticate_user` runs a dummy `bcrypt.checkpw` when a user is not found to equalize response latency. |
| **Stolen / logged-out JWT replay** | Access tokens require `exp`, `sub`, `jti`, and `iat` claims on decode (`options={"require": ...}`); `jti` is revoked on `/api/auth/logout` and `/api/auth/me/password` (idempotent under concurrency), and tokens issued before `password_changed_at` are rejected. |
| **Brute-force & X-Forwarded-For spoofing** | Auth endpoints (`/register`, `/login`, `/me/password`, `/logout`) are rate-limited via `slowapi`. `_get_client_ip` parses `X-Forwarded-For` from **right to left** and trusts it only from loopback/private proxy peers. |
| **Cross-user data access (IDOR) & UI cache leakage** | All domain queries in the reference `items` service are strictly scoped to `owner_id == current.user_id` with bounded pagination (`limit <= 100`), and the frontend clears TanStack Query cache on logout/auth-error and scopes query keys by `user.id`. |
| **SQL injection, mass assignment & validation bypass** | SQLAlchemy 2.0 ORM parameterized queries + strict Pydantic validation with `ConfigDict(extra="forbid")` on all write schemas. |
| **XSS, clickjacking & MIME sniffing** | `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `server_tokens off;` without header duplication between Nginx/Caddy and FastAPI. |
| **SSRF against private & Tailscale/CGNAT networks** | `src/security/url_validator.py` enforces `ip_obj.is_global`, checks IPv6 `ipv4_mapped` / `sixtofour` / `teredo`, blocks `100.64.0.0/10` (CGNAT/Tailscale) and internal hostnames, and fails closed on DNS errors. |
| **API schema reconnaissance in production** | OpenAPI (`/docs`, `/redoc`, `/openapi.json`) is automatically disabled when `ENVIRONMENT=production`. |
| **MCP endpoint auth & DNS rebinding** | Built-in FastAPI `app.mcp()` at `/mcp` enforces `JwtTokenVerifier` (revocation & password-age checks), forwards per-request Bearer tokens over in-process ASGI, and validates `Host` headers via `FASTMCP_HTTP_ALLOWED_HOSTS` / `FASTAPI_PUBLIC_URL`. |
| **Supply-chain & code-level SAST** | CI runs Ruff with Bandit (`S`) rules, `pip-audit`, and `npm audit --audit-level=high`; `.github/dependabot.yml` tracks updates for pip, npm, Docker, and GitHub Actions. |

### Explicit Trade-Offs & Out-of-Scope Responsibilities

Being honest about boundaries is essential when building on top of a template:

- **Open registration vs. account enumeration:** `/api/auth/login` equalizes timing to prevent email enumeration, whereas `/api/auth/register` intentionally returns `409 Conflict` for UX convenience in open-registration apps (which inherently reveals whether an email/username is taken). Enable email verification or invite-only registration before launching a privacy-sensitive public service.

- **JWT storage in `localStorage`:** The starter frontend stores the Bearer token in `localStorage` for simplicity across decoupled API/web origins, mitigated by a strict `Content-Security-Policy`. If your application handles high-sensitivity data or integrates third-party scripts, migrate to `HttpOnly; Secure; SameSite=Lax` cookies with CSRF protection.
- **Single-instance rate limiting:** `slowapi` defaults to in-memory storage. For multi-replica deployments, configure a shared Redis backend (on the internal network, without exposed ports).
- **No built-in MFA, OAuth/OIDC, or email verification:** Registration is open by default for demo convenience. Add email verification, invite-only registration, or OIDC/SSO before launching a public multi-tenant service.
- **DNS rebinding (TOCTOU) on outbound fetches:** `validate_outbound_url` validates resolved IPs at check time; high-security outbound HTTP clients should also pin the resolved IP on the transport layer and disable redirects.
- **Host & infrastructure security:** OS patching, firewall rules (`ufw`/`nftables`), TLS certificate management, encrypted backups, and secret management (e.g., Vault, AWS Secrets Manager, SOPS) are outside the scope of this repository.
