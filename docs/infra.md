# Infrastructure & Deployment

## Docker Compose Modes

### Production-Like Default (`docker-compose.yml`)

```bash
docker compose up --build -d
```

- **Fail-fast env validation:** Compose aborts immediately if any required variable (`POSTGRES_*`, `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`) is missing or empty.
- **Web container:** Multi-stage build compiling static assets with Vite and serving them via `nginxinc/nginx-unprivileged:1.27-alpine` on port `8080` (mapped to `127.0.0.1:5173`).
- **API container:** Runs as non-root `appuser` (UID `10001`), applies `alembic upgrade head` on startup, and serves Uvicorn on `127.0.0.1:8000`.
- **Database container:** `postgres:16-alpine` attached only to the internal Docker network `internal` — **no ports published to the host**.

### Local Development Override (`docker-compose.dev.yml`)

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

- Mounts `./apps/api` and runs `uvicorn --reload`.
- Switches `web` to the `development` Dockerfile target (non-root `node` user running Vite HMR on port `5173`).

## Reverse Proxy (Caddy)

In production, place Caddy (or Nginx/Traefik) in front of `127.0.0.1:5173` and `127.0.0.1:8000` for automatic Let's Encrypt HTTPS. See `infra/Caddyfile.example`.

## Helper Scripts

Convenience wrappers live in `.helper/`:
- **Linux / macOS:** `./.helper/linux/{start,dev,stop,rebuild,logs}.sh`
- **Windows (PowerShell):** `.\.helper\windows\{start,dev,stop,rebuild,logs}.ps1`

## Database Access Without Host Port Exposure

```bash
# Interactive psql shell
docker compose exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"

# Logical backup
docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > backup.sql
```
