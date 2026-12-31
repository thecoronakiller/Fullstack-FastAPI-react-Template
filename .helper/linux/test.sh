#!/usr/bin/env bash
set -euo pipefail

# Run quality gates & test suites.
# Usage:
#   ./.helper/linux/test.sh        # run backend, frontend, and MCP checks
#   ./.helper/linux/test.sh api    # backend only (ruff + pytest + coverage gate)
#   ./.helper/linux/test.sh web    # frontend only (eslint + vitest + tsc/build)
#   ./.helper/linux/test.sh mcp    # MCP server only (ruff + pytest)

TARGET="${1:-all}"

run_api_tests() {
  echo "==> Running backend lint, tests & coverage gate..."
  if command -v docker >/dev/null 2>&1; then
    docker compose run --rm --no-deps \
      -v "$PWD/apps/api:/app:ro" \
      -e COVERAGE_FILE=/tmp/.coverage \
      api sh -c "ruff check --no-cache src tests && pytest -o cache_dir=/tmp/pytest_cache --cov=src --cov-branch --cov-fail-under=80 && python scripts/verify_coverage.py"
  elif command -v pytest >/dev/null 2>&1; then
    (cd apps/api && ruff check src tests && pytest --cov=src --cov-branch --cov-fail-under=80 && python scripts/verify_coverage.py)
  else
    echo "Error: Neither docker nor local pytest was found." >&2
    exit 1
  fi
}

run_web_tests() {
  echo "==> Running frontend lint, unit tests & build..."
  if [ -x "apps/web/node_modules/.bin/eslint" ]; then
    (cd apps/web && npm run lint && npm run test:run && npm run build)
  elif command -v docker >/dev/null 2>&1; then
    docker compose -f docker-compose.yml -f docker-compose.dev.yml run --rm --no-deps --build \
      web sh -c "npm run lint && npm run test:run && npm run build"
  else
    echo "Error: apps/web/node_modules not installed and docker is unavailable. Run 'cd apps/web && npm ci' first." >&2
    exit 1
  fi
}

run_mcp_tests() {
  echo "==> Running MCP server lint & tests..."
  if command -v docker >/dev/null 2>&1; then
    docker compose run --rm --no-deps --build \
      -v "$PWD/apps/mcp-server:/app:ro" \
      mcp sh -c "ruff check --no-cache src tests && pytest -o cache_dir=/tmp/pytest_cache"
  elif command -v pytest >/dev/null 2>&1; then
    (cd apps/mcp-server && ruff check src tests && pytest)
  else
    echo "Error: Neither docker nor local pytest was found." >&2
    exit 1
  fi
}

case "$TARGET" in
  api) run_api_tests ;;
  web) run_web_tests ;;
  mcp) run_mcp_tests ;;
  all)
    run_api_tests
    run_web_tests
    run_mcp_tests
    ;;
  *)
    echo "Usage: $0 [all|api|web|mcp]" >&2
    exit 1
    ;;
esac

echo "==> All requested checks passed!"
