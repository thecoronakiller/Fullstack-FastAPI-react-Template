$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Write-Error ".env file not found. Copy .env.example to .env and set required variables first."
    exit 1
}

docker compose up -d
Write-Host ""
docker compose ps
Write-Host ""
Write-Host "Services started (detached). Useful commands:"
Write-Host "  Logs:    .\.helper\windows\logs.ps1"
Write-Host "  Stop:    .\.helper\windows\stop.ps1"
Write-Host "  Rebuild: .\.helper\windows\rebuild.ps1"
