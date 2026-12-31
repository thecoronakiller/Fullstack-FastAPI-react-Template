#!/usr/bin/env bash
set -euo pipefail

if [ ! -f ".env" ]; then
  echo "Error: .env file not found. Copy .env.example to .env and set required variables first." >&2
  exit 1
fi

echo "Starting local development stack (API --reload + Vite HMR)..."
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
