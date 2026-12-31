# AGENTS.md — AI Coding Agent Guidelines

This repository is designed for AI-assisted engineering with strict automated quality and security guardrails. Follow these rules whenever modifying code in `apps/api` or `apps/web`.

---

## Recommended MCP Servers for Development & Maintenance

For the best development and maintenance experience, configure these two MCP servers in your coding agent:

1. **[GitNexus](https://github.com/abhigyanpatwari/GitNexus)** — Local code intelligence & knowledge graph (`npx gitnexus analyze`):
   - Run `impact` before modifying shared functions, classes, or services to inspect blast radius (direct callers, affected flows, risk level).
   - Use `query` and `context` to trace execution flows across layers instead of blind grepping.
   - Use `rename` for safe graph-aware refactoring and `detect_changes` before committing.
2. **[Context7](https://context7.com/)** — Up-to-date library & framework documentation (`resolve-library-id`, `query-docs`):
   - Always fetch current docs before writing or migrating code for FastAPI (incl. built-in `app.mcp()`), SQLAlchemy 2.0, Pydantic v2, Alembic, React 19, Vite 8, Tailwind CSS 4, or TanStack Query — do not rely on stale training data.

---

## Architecture & Engineering Standards (Enforced by Automated Tests)

All changes must pass `./.helper/linux/test.sh` (or `.\.helper\windows\test.ps1` on Windows).

### 1. Backend Layer Boundaries (`apps/api/src/`)
- **Unidirectional layering:** `models` ➔ `schemas` ➔ `services` ➔ `routers`.
- **Domain independence:** `models/` and `schemas/` must never import `services/` or `routers/`.
- **Transport separation:** `services/` must contain pure domain logic and never import FastAPI HTTP transport symbols (`APIRouter`, `Request`, `Response`, `HTTPException`).
- **Database encapsulation:** `routers/` must use `Depends(get_db)` and never import raw SQLAlchemy `engine`.
- **Zero circular imports:** `apps/api/src/` must remain a strict Directed Acyclic Graph (DAG).

### 2. Code Metrics & Single Responsibility Principle (SRP)
- **Functions & methods:** ≤ 80 lines. Decompose complex logic into focused helpers.
- **Classes:** ≤ 150 lines and ≤ 20 methods.
- **Files:** ≤ 800 lines across Python and TypeScript.
- **Directory density:** ≤ 15 files per folder; group domain modules into subdirectories as the app grows.

### 3. Security Rules
- **Fail-fast secrets:** Never introduce default passwords, fallback `SECRET_KEY`s, or hardcoded credentials in code or `docker-compose.yml`.
- **Strict input validation:** All Pydantic write schemas must set `model_config = ConfigDict(extra="forbid")` and explicit `min_length` / `max_length` bounds.
- **Ownership scoping (IDOR prevention):** Every domain query must filter by `owner_id == current.user_id` and return `404` on mismatch. Include a cross-user isolation test for every new resource.
- **Bounded pagination:** Collection endpoints must enforce `skip >= 0` and `1 <= limit <= 100`.
- **SSRF protection:** Validate any user-supplied outbound URL via `src.security.url_validator.validate_outbound_url`.
- **Frontend auth cache:** Scope TanStack Query keys by `user?.id` and never bypass `queryClient.clear()` on logout.
- **Built-in MCP (`apps/api/src/mcp/`):** Mounted via `app.mcp(path="/mcp", auth=JwtTokenVerifier())`. Always authenticate per-request Bearer JWTs (including revocation and password-change checks), forward them via the in-process ASGI client, and configure `FASTMCP_HTTP_ALLOWED_HOSTS` or `FASTAPI_PUBLIC_URL` in production to keep DNS rebinding protection enabled.

### 4. Verification Gates
- **Backend:** `ruff check` (including Bandit `S` rules), `pytest --cov=src --cov-branch --cov-fail-under=80`, and `python scripts/verify_coverage.py` (≥ 80% line, ≥ 70% branch coverage), plus latency & N+1 checks.
- **Frontend:** `npm run lint` (ESLint), `npm run test:run` (Vitest), and `npm run build` (`tsc && vite build`).
- **Built-in MCP tools:** Keep tools thin wrappers calling the API in-process (`apps/api/src/mcp/tools/`). Whenever you add a new backend resource (see `docs/how-to-add-endpoint.md`), consider exposing matching MCP tools so AI clients stay first-class citizens.
