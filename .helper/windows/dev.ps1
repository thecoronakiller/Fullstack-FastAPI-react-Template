$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Write-Error ".env file not found. Copy .env.example to .env and set required variables first."
    exit 1
}

Write-Host "Starting local development stack (API --reload + Vite HMR)..."
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
