# Testing & Quality Gates

Both backend and frontend ship with fast, self-contained test suites that run locally and in GitHub Actions CI.

## Backend Tests (`apps/api`)

Tests run against an **in-memory SQLite database** (configured in `apps/api/tests/conftest.py`), so no running PostgreSQL instance is needed.

### Running Tests

```bash
# Inside Docker
docker compose exec api pytest

# With line & branch coverage
docker compose exec api pytest --cov=src --cov-branch --cov-fail-under=80
docker compose exec api python scripts/verify_coverage.py

# Specific suites
docker compose exec api pytest tests/unit/
docker compose exec api pytest tests/integration/
docker compose exec api pytest tests/architecture/

# Linter
docker compose exec api ruff check src tests
```

### Coverage Thresholds

`apps/api/scripts/verify_coverage.py` enforces:
- **Line (statement) coverage:** ≥ 80%
- **Branch coverage:** ≥ 70%

## Frontend Tests (`apps/web`)

Frontend tests use **Vitest** + **React Testing Library** + **jsdom**.

```bash
cd apps/web
npm run lint        # ESLint
npm run test:run    # Single-run unit/component tests
npm run test        # Watch mode
npm run build       # TypeScript strict check (tsc) + Vite production bundle
```

## Manual API Testing with Postman

Import both files from `postman/` into Postman:
1. `postman/Fullstack Template API.postman_collection.json`
2. `postman/Fullstack Template — Local.postman_environment.json`

Select the **Fullstack Template — Local** environment and run requests in order:
1. `Health Check`
2. `Auth → Register` (auto-saves `{{token}}`)
3. `Auth → Get Current User`
4. `Items → Create Item` (auto-saves `{{itemId}}`)
5. `Items → List / Get / Update / Delete`
