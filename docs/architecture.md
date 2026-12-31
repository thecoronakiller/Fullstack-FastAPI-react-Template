# Architecture Overview

This template follows a **modular monolith** architecture with strict, test-enforced layer boundaries.

## High-Level System Topology

```mermaid
flowchart LR
    Client["Browser / API / MCP Client"] -->|HTTPS| Caddy["Caddy Reverse Proxy"]
    Caddy -->|127.0.0.1:5173| Web["Web Container\n(Nginx non-root / Vite)"]
    Caddy -->|127.0.0.1:8000| API["API Container\n(FastAPI + /mcp, non-root)"]
    API -->|internal network| DB["PostgreSQL 19\n(no host port)"]
```

## Backend Layering

Every backend feature flows unidirectionally through four layers:

```text
models  ──▶  schemas  ──▶  services  ──▶  routers
```

| Layer | Directory | Responsibility | Restrictions |
| :--- | :--- | :--- | :--- |
| **Models** | `apps/api/src/models/` | SQLAlchemy 2.0 ORM tables & relationships | Never import `services` or `routers`; must use `snake_case` table names and explicit primary keys |
| **Schemas** | `apps/api/src/schemas/` | Pydantic v2 request/response DTOs & validation | Never import `services` or `routers` |
| **Services** | `apps/api/src/services/` | Pure domain & business logic | Never import FastAPI transport symbols (`APIRouter`, `Request`, `Response`, `HTTPException`) |
| **Routers** | `apps/api/src/routers/` | Thin HTTP controllers, status codes, dependency injection | Never import raw SQLAlchemy `engine`; always use `Depends(get_db)` and `AuthDep` |

## Automated Governance

These rules are not just documentation — they are enforced on every CI run by `apps/api/tests/architecture/`:

- **`test_layer_boundaries.py`** — AST-checks imports across layers and verifies the entire `src/` package forms a Directed Acyclic Graph (zero circular imports).
- **`test_code_metrics.py`** — Enforces maintainability caps: ≤80 lines/function, ≤150 lines & ≤20 methods/class, ≤800 lines/file, ≤15 files/directory.
- **`test_model_conventions.py`** — Verifies every ORM model declares a `snake_case` `__tablename__` and primary key.
- **`test_performance.py`** — Enforces latency SLA on `/health` and bounded SQL query counts on collection endpoints to prevent N+1 regressions.

## Frontend Structure

```text
apps/web/src/
├── api/        # Typed fetch wrapper (Bearer token, error normalization)
├── contexts/   # AuthContext (session bootstrap, login/register/logout)
├── pages/      # Route-level views (LoginPage, RegisterPage, DashboardPage)
└── test/       # Vitest + Testing Library setup
```

TanStack Query manages server state and cache invalidation; React Router 8 handles route protection via `ProtectedRoute`.
