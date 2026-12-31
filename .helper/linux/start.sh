#!/usr/bin/env bash
set -euo pipefail

if [ ! -f ".env" ]; then
  echo "Error: .env file not found. Copy .env.example to .env and set required variables first." >&2
  exit 1
fi

docker compose up -d
echo ""
docker compose ps
echo ""
echo "Services started (detached). Useful commands:"
echo "  Logs:    ./.helper/linux/logs.sh"
echo "  Stop:    ./.helper/linux/stop.sh"
echo "  Rebuild: ./.helper/linux/rebuild.sh"
