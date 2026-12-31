# Fullstack FastAPI + React Template

[![CI](https://github.com/thecoronakiller/Fullstack-FastAPI-react-Template/actions/workflows/ci.yml/badge.svg)](https://github.com/thecoronakiller/Fullstack-FastAPI-react-Template/actions/workflows/ci.yml)

A security-first, production-ready fullstack application blueprint built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL 19**, **React 19**, **Vite**, **TypeScript**, and **Docker**.

Designed as a clean starting point for new web applications — including JWT authentication with token revocation, strict layer boundaries, automated architecture & N+1 tests, non-root containers, and CI quality gates out of the box.

## Architecture

```mermaid
flowchart LR
    Browser["Browser (HTTPS)"] --> Proxy["Reverse Proxy (Caddy)"]
    AI["AI Clients (MCP)"] --> Proxy
    Proxy --> Web["Web Container\n(Nginx non-root / Vite)"]
    Proxy --> API["API Container\n(FastAPI + Built-in MCP, non-root)"]
    API --> DB["PostgreSQL 19\n(internal network only)"]
```

### Backend Layering (Enforced by Automated Tests)

```text
models  ──▶  schemas  ──▶  services  ──▶  routers
```

- **Models** (`apps/api/src/models/`): SQLAlchemy 2.0 ORM definitions — never import services or routers.
- **Schemas** (`apps/api/src/schemas/`): Pydantic DTOs and input validation.
- **Services** (`apps/api/src/services/`): Pure business logic — decoupled from FastAPI HTTP transport (`Request`, `Response`, `APIRouter`).
- **Routers** (`apps/api/src/routers/`): Thin HTTP controllers using `Depends(get_db)` and `AuthDep`.

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | FastAPI (with built-in MCP via `fastapi[mcp]`), SQLAlchemy 2.0, Alembic, Pydantic v2, PyJWT, bcrypt, SlowAPI |
| **Frontend** | React 19, Vite 8, TypeScript 6, Tailwind CSS 4, React Router 8, TanStack Query |
| **MCP** | Built-in FastAPI `app.mcp()` (Streamable HTTP at `/mcp`, Bearer JWT verifier, DNS rebinding protection) |
| **Database** | PostgreSQL 19 (internal Docker network only) |
| **Testing** | Pytest, Coverage Gates (≥80% line / ≥70% branch), Architecture Tests, Vitest |
| **Linting** | Ruff (Python), ESLint + TypeScript strict mode (Web) |
| **Infra** | Multi-stage non-root Dockerfiles, Docker Compose, Caddy reverse proxy, GitHub Actions CI |

## Security Highlights

- **Fail-fast configuration:** `docker-compose.yml` uses `${VAR:?}` syntax with **zero default passwords or secrets**. Production mode rejects weak/short `SECRET_KEY` values and wildcard CORS origins.
- **Non-root containers with healthchecks:** Both `api` and `web` containers run as unprivileged users and expose container healthchecks.
- **Network isolation:** PostgreSQL has **no host port bindings** and is only reachable on the internal Docker network.
- **JWT authentication & revocation:** `bcrypt` password hashing, short-lived JWTs with `jti` denylist on logout, and automatic invalidation of tokens issued before a password change.
- **Hardened defaults:** Rate limiting on auth endpoints (with trusted-proxy IP resolution), HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), and OpenAPI `/docs` disabled in `production`.

See [docs/SECURITY.md](docs/SECURITY.md) for the full **Threat Model**, known trade-offs, and vulnerability reporting policy.

## Quick Start

### 1. Configure environment variables

```bash
cp .env.example .env
```

Generate a strong `SECRET_KEY` and set a strong `POSTGRES_PASSWORD` in `.env`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### 2. Start the stack

**Production-like build (static Nginx frontend, non-root containers):**

```bash
docker compose up --build -d
```

**Local development (with hot reload for both API and Web):**

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

**Or use the cross-platform helper scripts:**

| Action | Linux / macOS | Windows (PowerShell) |
| :--- | :--- | :--- |
| Start (detached) | `./.helper/linux/start.sh` | `.\.helper\windows\start.ps1` |
| Dev (hot reload) | `./.helper/linux/dev.sh` | `.\.helper\windows\dev.ps1` |
| Rebuild | `./.helper/linux/rebuild.sh` | `.\.helper\windows\rebuild.ps1` |
| Stop | `./.helper/linux/stop.sh` | `.\.helper\windows\stop.ps1` |
| Tail logs | `./.helper/linux/logs.sh` | `.\.helper\windows\logs.ps1` |
| Run all tests & quality gates | `./.helper/linux/test.sh` | `.\.helper\windows\test.ps1` |
| Run API or Web tests only | `./.helper/linux/test.sh api` / `web` | `.\.helper\windows\test.ps1 -Target api` / `web` |

| Service | Local URL (bound to `127.0.0.1`) |
| :--- | :--- |
| Frontend | http://127.0.0.1:5173 |
| API | http://127.0.0.1:8000 |
| API Docs (non-production only) | http://127.0.0.1:8000/docs |
| MCP Server (Streamable HTTP) | http://127.0.0.1:8000/mcp |

> **Note:** PostgreSQL is intentionally not exposed to the host. To open a `psql` shell, run:
> ```bash
> docker compose exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
> ```

## Running Tests & Quality Gates

### Backend (runs locally without Postgres via in-memory SQLite)

```bash
cd apps/api
pytest --cov=src --cov-branch --cov-fail-under=80
python scripts/verify_coverage.py
ruff check src tests
```

Included test suites:
- `tests/unit/` — Unit tests for core services (password hashing, JWT lifecycle)
- `tests/integration/` — End-to-end API tests (auth, revocation, CRUD, cross-user IDOR isolation)
- `tests/architecture/` — Automated governance checks:
  - Layer boundary enforcement & zero circular imports
  - Code metrics (≤80 lines/function, ≤150 lines/class, ≤800 lines/file, ≤15 files/folder)
  - SQLAlchemy model conventions (`snake_case` table names, primary keys)
  - Latency SLA & N+1 query prevention (bounded SQL query count on list endpoints)

### Frontend

```bash
cd apps/web
npm ci
npm run lint
npm run build
npm run test:run
```

## Database Migrations

Migrations run automatically on API container startup (`alembic upgrade head`). To create a new migration after modifying models:

```bash
docker compose exec api alembic revision --autogenerate -m "describe change"
docker compose exec api alembic upgrade head
```

## Project Structure

```text
.
├── .github/workflows/ci.yml   # Lint, typecheck, tests, coverage gate & Docker build
├── .helper/                   # Start, dev, stop, rebuild & log scripts (Linux/macOS & Windows)
├── apps/
│   ├── api/                   # FastAPI backend
│   │   ├── alembic/           # Database migrations (clean initial schema)
│   │   ├── scripts/           # Coverage threshold verifier
│   │   ├── src/
│   │   │   ├── db/            # SQLAlchemy Base & session management
│   │   │   ├── mcp/           # Built-in FastAPI app.mcp() server, JWT auth & tools
│   │   │   ├── models/        # ORM models (User, RevokedToken, Item)
│   │   │   ├── routers/       # Thin HTTP routers (/api/auth, /api/items)
│   │   │   ├── schemas/       # Pydantic request/response schemas
│   │   │   ├── security/      # Reusable security helpers (URL validation, etc.)
│   │   │   ├── services/      # Pure domain logic
│   │   │   ├── config.py      # Fail-fast pydantic-settings configuration
│   │   │   ├── dependencies.py# Auth, rate limiting, trusted-proxy IP resolution
│   │   │   └── main.py        # FastAPI app, CORS, security headers & MCP mount
│   │   └── tests/             # Unit, integration & architecture tests
│   └── web/                   # React 19 + Vite + TypeScript frontend
│       ├── nginx.conf         # Non-root Nginx SPA config for production image
│       └── src/               # Auth context, typed API client, minimal UI
├── docs/                      # Architecture, auth, self-hosting, testing & SECURITY.md
├── infra/
│   └── Caddyfile.example      # Reverse proxy template with automatic HTTPS
├── postman/                   # Ready-to-import Postman collection & local environment
├── AGENTS.md                  # AI coding agent rules & GitNexus/Context7 recommendations
├── CONTRIBUTING.md            # Code standards, PR checklist & Conventional Commits
├── docker-compose.yml         # Hardened default stack (fail-fast env, internal DB)
├── docker-compose.dev.yml     # Development hot-reload override
└── LICENSE                    # MIT License
```

## AI-Assisted Development & Maintenance

Every modern app benefits from both **exposing** an MCP endpoint (`apps/api/src/mcp/` via FastAPI's built-in `app.mcp()`) and **using** MCP servers during development. When developing or maintaining projects built from this template, we recommend enabling:

- **[GitNexus](https://github.com/abhigyanpatwari/GitNexus)** — Local code-graph intelligence for execution-flow exploration, blast-radius impact analysis before edits, and safe refactoring.
- **[Context7](https://context7.com/)** — Live, version-accurate documentation lookup for FastAPI, SQLAlchemy 2.0, React 19, Vite, Tailwind CSS 4, and FastMCP.

See [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for the full engineering workflow.

## Documentation & Postman

| Guide | Description |
| :--- | :--- |
| [docs/architecture.md](docs/architecture.md) | System topology, backend layers & automated governance |
| [docs/auth.md](docs/auth.md) | JWT lifecycle, revocation, rate limiting & IDOR prevention |
| [docs/how-to-add-endpoint.md](docs/how-to-add-endpoint.md) | Step-by-step guide to adding a new model, migration, service, router & UI |
| [docs/testing.md](docs/testing.md) | Pytest, coverage gates, Vitest & Postman workflow |
| [docs/infra.md](docs/infra.md) | Docker Compose modes, non-root containers & Caddy reverse proxy |
| [docs/self-hosting.md](docs/self-hosting.md) | Self-hosting on Oracle Cloud Free Tier behind Tailscale VPN + Cloudflare DNS-01 |
| [docs/ci-cd.md](docs/ci-cd.md) | Automated CI/CD pipeline (local dev → PR/main → GHCR → Tailscale auto-deploy) |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Common setup issues & fixes |
| [docs/SECURITY.md](docs/SECURITY.md) | Threat model, trade-offs & vulnerability disclosure |

A ready-to-import Postman collection and local environment live in `postman/` (automatically captures `{{token}}` on register/login and `{{itemId}}` on item creation).

## License

This project is licensed under the [MIT License](LICENSE).
