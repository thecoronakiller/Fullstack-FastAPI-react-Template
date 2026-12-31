#!/usr/bin/env bash
set -euo pipefail

if [ ! -f ".env" ]; then
  echo "Error: .env file not found. Copy .env.example to .env and set required variables first." >&2
  exit 1
fi

echo "Stopping containers..."
docker compose down

echo "Rebuilding images and starting services (detached)..."
docker compose up --build -d

echo ""
docker compose ps
echo ""
echo "Done. Follow logs with: ./.helper/linux/logs.sh"
