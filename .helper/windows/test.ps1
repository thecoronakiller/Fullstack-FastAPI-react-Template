param(
    [ValidateSet("all", "api", "web", "mcp")]
    [string]$Target = "all"
)

$ErrorActionPreference = "Stop"

function Invoke-ApiTests {
    Write-Host "==> Running backend lint, tests & coverage gate..."
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        $apiPath = (Resolve-Path "apps/api").Path
        docker compose run --rm --no-deps `
            -v "${apiPath}:/app:ro" `
            -e COVERAGE_FILE=/tmp/.coverage `
            api sh -c "ruff check --no-cache src tests && pytest -o cache_dir=/tmp/pytest_cache --cov=src --cov-branch --cov-fail-under=80 && python scripts/verify_coverage.py"
    }
    elseif (Get-Command pytest -ErrorAction SilentlyContinue) {
        Push-Location apps/api
        try {
            ruff check src tests
            pytest --cov=src --cov-branch --cov-fail-under=80
            python scripts/verify_coverage.py
        }
        finally {
            Pop-Location
        }
    }
    else {
        Write-Error "Neither docker nor local pytest was found."
        exit 1
    }
}

function Invoke-WebTests {
    Write-Host "==> Running frontend lint, unit tests & build..."
    if (Test-Path "apps/web/node_modules/.bin/eslint") {
        Push-Location apps/web
        try {
            npm run lint
            npm run test:run
            npm run build
        }
        finally {
            Pop-Location
        }
    }
    elseif (Get-Command docker -ErrorAction SilentlyContinue) {
        docker compose -f docker-compose.yml -f docker-compose.dev.yml run --rm --no-deps --build `
            web sh -c "npm run lint && npm run test:run && npm run build"
    }
    else {
        Write-Error "apps/web/node_modules not installed and docker is unavailable. Run 'cd apps/web && npm ci' first."
        exit 1
    }
}

function Invoke-McpTests {
    Write-Host "==> Running MCP server lint & tests..."
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        $mcpPath = (Resolve-Path "apps/mcp-server").Path
        docker compose run --rm --no-deps --build `
            -v "${mcpPath}:/app:ro" `
            mcp sh -c "ruff check --no-cache src tests && pytest -o cache_dir=/tmp/pytest_cache"
    }
    elseif (Get-Command pytest -ErrorAction SilentlyContinue) {
        Push-Location apps/mcp-server
        try {
            ruff check src tests
            pytest
        }
        finally {
            Pop-Location
        }
    }
    else {
        Write-Error "Neither docker nor local pytest was found."
        exit 1
    }
}

switch ($Target) {
    "api" { Invoke-ApiTests }
    "web" { Invoke-WebTests }
    "mcp" { Invoke-McpTests }
    "all" {
        Invoke-ApiTests
        Invoke-WebTests
        Invoke-McpTests
    }
}

Write-Host "==> All requested checks passed!"
