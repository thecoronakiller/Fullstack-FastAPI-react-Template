$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Write-Error ".env file not found. Copy .env.example to .env and set required variables first."
    exit 1
}

Write-Host "Stopping containers..."
docker compose down

Write-Host "Rebuilding images and starting services (detached)..."
docker compose up --build -d

Write-Host ""
docker compose ps
Write-Host ""
Write-Host "Done. Follow logs with: .\.helper\windows\logs.ps1"
