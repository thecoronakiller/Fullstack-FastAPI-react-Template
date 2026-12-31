# Contributing

## Philosophy

Keep it simple, secure, and maintainable:

- **Modular monolith first:** No unnecessary microservices or event buses
- **Clarity over cleverness:** Explicit, readable code with strict typing
- **Security by default:** Never introduce hardcoded secrets, unbounded queries, or weak defaults

## Getting Started

1. Copy `.env.example` to `.env` and fill in `POSTGRES_PASSWORD`, `DATABASE_URL`, and a 32+ char `SECRET_KEY`.
2. Start local development with hot reload:
   ```bash
   ./.helper/linux/dev.sh      # Linux / macOS
   .\.helper\windows\dev.ps1   # Windows
   ```
3. Run all quality gates before opening a PR:
   ```bash
   ./.helper/linux/test.sh     # Linux / macOS (all | api | web)
   .\.helper\windows\test.ps1  # Windows
   ```

## Recommended AI-Assisted Dev Tooling

If you use an AI coding agent, we strongly recommend configuring:
- **[GitNexus](https://github.com/abhigyanpatwari/GitNexus)** for local code-graph intelligence, impact analysis before edits, and safe refactoring.
- **[Context7](https://context7.com/)** for fetching up-to-date framework/library documentation (FastAPI, SQLAlchemy 2.0, React 19, Vite, FastMCP).

See [AGENTS.md](AGENTS.md) for the full agent guidelines.

## Code Style & Architecture Standards (Enforced in CI)

### 1. Code Metrics & Single Responsibility Principle (SRP)
- **Functions & Methods:** Max **80 lines**
- **Classes:** Max **150 lines** and **20 methods**
- **Files:** Max **800 lines** across Python and TypeScript
- **Folders:** Max **15 files per directory**

### 2. Layer Boundaries (`apps/api/src/`)
- **Unidirectional layering:** `models` ➔ `schemas` ➔ `services` ➔ `routers`
- **Domain decoupling:** `models/` and `schemas/` never import `services/` or `routers/`
- **Transport isolation:** `services/` never imports FastAPI HTTP transport (`APIRouter`, `Request`, `Response`, `HTTPException`)
- **Database encapsulation:** `routers/` always uses `Depends(get_db)`, never raw SQLAlchemy `engine`
- **Zero circular imports:** `src/` must remain a strict Directed Acyclic Graph (DAG)

### 3. Security, Testing & Coverage
- **Backend:** Ruff (incl. Bandit `S` rules), ≥ **80% line** and ≥ **70% branch** coverage (`verify_coverage.py`), `< 50 ms` health latency, and bounded SQL query counts (N+1 prevention).
- **Schemas:** All Pydantic write schemas must set `ConfigDict(extra="forbid")` and explicit length bounds.
- **SQL / Alembic:** Always implement both `upgrade()` and `downgrade()`.
- **Frontend:** TypeScript strict mode (`tsc`), ESLint, and Vitest.
- **Built-in MCP (`apps/api/src/mcp/`):** Verify Bearer JWTs via `JwtTokenVerifier`, forward tokens per request over ASGI (no shared fallback token), and keep host validation enabled.

## Adding a New Feature

1. Model in `apps/api/src/models/` + Alembic migration
2. Schemas in `apps/api/src/schemas/` (`extra="forbid"`)
3. Pure service in `apps/api/src/services/` (scoped by `owner_id`)
4. Router in `apps/api/src/routers/` registered in `main.py`
5. Unit & integration tests (including cross-user IDOR isolation)
6. UI components/pages in `apps/web/src/`
7. Matching MCP tools in `apps/api/src/mcp/tools/`

See [docs/how-to-add-endpoint.md](docs/how-to-add-endpoint.md) for a full walkthrough.

## Commit Messages

Use [Conventional Commits](https://www.conventionalcommits.org/):

```text
feat(api): add notes CRUD endpoints
fix(web): clear query cache on logout
chore(infra): update postgres base image
docs(security): document SSRF IPv6 checks
```

Common scopes: `api`, `web`, `mcp`, `infra`, `ci`, `docs`, `security`, `deps`.
Keep the subject line concise; add a body for non-obvious design decisions.
