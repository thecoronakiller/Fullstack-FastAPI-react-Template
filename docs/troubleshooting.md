# Troubleshooting

## `docker compose` fails with `required variable ... is missing a value`

This is intentional fail-fast behavior. Copy `.env.example` to `.env` and fill in `POSTGRES_PASSWORD`, `DATABASE_URL`, and a 32+ character `SECRET_KEY`:

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## API container exits immediately with `SECRET_KEY must be a strong custom value`

`apps/api/src/config.py` rejects empty, common placeholder, or `< 32`-character keys. Generate a random 64-character hex string and update `SECRET_KEY` in `.env`.

## `/docs` returns `404 Not Found`

OpenAPI documentation (`/docs`, `/redoc`, `/openapi.json`) is automatically disabled when `ENVIRONMENT=production`. Set `ENVIRONMENT=development` in `.env` (or use `docker-compose.dev.yml`) during local development.

## `npm ci` fails during Docker build

Ensure `apps/web/package-lock.json` is up to date with `apps/web/package.json`:

```bash
cd apps/web && npm install
```

## Resetting the Local Database

To wipe the PostgreSQL volume and re-run migrations from scratch:

```bash
docker compose down -v
docker compose up --build -d
```

## CORS Errors in the Browser

Check `CORS_ORIGINS` in `.env` — it must include the exact scheme, host, and port of your frontend (e.g., `http://localhost:5173,http://127.0.0.1:5173`). Wildcard `*` is rejected in `production`.
