# CI/CD Pipeline Setup (Local Dev → PR/Main → Auto-Deploy)

This template ships with a clean **CI** workflow (`.github/workflows/ci.yml`) that lints, typechecks, runs unit/integration/architecture tests with coverage gates, and verifies Docker builds on every pull request and push to `main`.

This guide explains how to extend it into a full **CD (Continuous Deployment)** pipeline so that merging a PR or pushing to `main` automatically deploys to your private **Oracle Cloud + Tailscale** VM — **without opening public SSH port `22`**.

## Workflow Overview

```mermaid
flowchart LR
    Local["Local Dev\n(feature branch)"] -->|PR / Push| GH["GitHub Actions CI\nLint · Tests · Coverage"]
    GH -->|main only| GHCR["Push Docker Images\nto GHCR (ghcr.io)"]
    GHCR -->|Ephemeral Tailscale Node| VM["Oracle VM (100.x.y.z)\ndocker compose pull && up -d"]
```

### Security Principles
- **PRs never access deploy secrets:** The `deploy` job runs strictly on `github.event_name == 'push' && github.ref == 'refs/heads/main'`.
- **Zero public SSH ports:** GitHub Actions joins your Tailscale network temporarily using a scoped **OAuth Client** (`tag:ci`) and disconnects automatically when the job finishes.
- **No script injection:** Never interpolate `${{ github.event.* }}` directly inside `run:` shell commands — pass values via `env:` if needed.
- **Pin third-party Actions in production:** The starter workflows use major version tags (`@v7`, `@v6`) for readability and pair with `.github/dependabot.yml` for automated updates. Before deploying a security-critical app, pin external actions to immutable 40-character commit SHAs (e.g., via `pinact` or Dependabot).
- **Immutable image tags:** Tag images with both `latest` and `${{ github.sha }}` for easy rollbacks.

---

## Step 1: Configure Tailscale OAuth for GitHub Actions

1. In the **Tailscale Admin Console → Access Controls (ACL)**, define a tag `tag:ci` and allow it to reach **only** your server on TCP port `22`:
   ```json
   {
     "tagOwners": {
       "tag:ci": ["autogroup:admin"],
       "tag:server": ["autogroup:admin"]
     },
     "acls": [
       {
         "action": "accept",
         "src": ["tag:ci"],
         "dst": ["tag:server:22"]
       }
     ]
   }
   ```
2. Tag your Oracle VM with `tag:server`.
3. Create a **Tailscale OAuth Client** (*Settings → OAuth clients → Generate OAuth client*) with scope `auth_keys:write` and tag `tag:ci`.
4. Save the **Client ID** and **Client Secret** for Step 3.

---

## Step 2: Create a Dedicated Deploy SSH Key on the VM

Generate a dedicated key pair (never reuse your personal SSH key):

```bash
ssh-keygen -t ed25519 -C "github-actions-deploy" -f ~/.ssh/deploy_key -N ""
```

- Append `~/.ssh/deploy_key.pub` to `~/.ssh/authorized_keys` on the Oracle VM.
- Copy the private key (`~/.ssh/deploy_key`) for GitHub Secrets, then delete the local private copy if you don't need it.

---

## Step 3: Add GitHub Repository Secrets & Variables

In your GitHub repository go to **Settings → Secrets and variables → Actions**:

| Kind | Name | Value |
| :--- | :--- | :--- |
| **Secret** | `TS_OAUTH_CLIENT_ID` | Tailscale OAuth Client ID |
| **Secret** | `TS_OAUTH_SECRET` | Tailscale OAuth Client Secret |
| **Secret** | `SSH_PRIVATE_KEY` | Contents of the dedicated `deploy_key` |
| **Variable** | `SSH_HOST` | VM Tailscale IP (`100.x.y.z`) or MagicDNS hostname |
| **Variable** | `SSH_USER` | VM Linux user (e.g. `ubuntu`) |
| **Variable** | `SSH_KNOWN_HOSTS` | Pinned host key line from `ssh-keyscan "$SSH_HOST"` |
| **Variable** | `APP_DIR` | Deployment path on the VM (e.g. `/home/ubuntu/app`) |

> **Tip:** Keep application runtime secrets (`.env` with `POSTGRES_PASSWORD`, `SECRET_KEY`, `DATABASE_URL`) directly on the VM (`chmod 600 .env`) rather than pushing them from CI on every deploy.

---

## Step 4: Add a `docker-compose.prod.yml` Overlay on the VM

So the VM pulls pre-built images from GHCR instead of compiling on the server, add a small `docker-compose.prod.yml`:

```yaml
services:
  api:
    image: ghcr.io/<your-github-user>/<your-repo>-api:latest
  web:
    image: ghcr.io/<your-github-user>/<your-repo>-web:latest
```

---

## Step 5: Extend `.github/workflows/ci.yml` with Build & Deploy Jobs

Add these two jobs after `api-quality` and `web-quality` in `.github/workflows/ci.yml`:

```yaml
  publish:
    name: Build & Push Images (GHCR)
    needs: [api-quality, web-quality]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v7

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - uses: docker/build-push-action@v6
        with:
          context: ./apps/api
          push: true
          tags: |
            ghcr.io/${{ github.repository }}-api:latest
            ghcr.io/${{ github.repository }}-api:${{ github.sha }}

      - uses: docker/build-push-action@v6
        with:
          context: ./apps/web
          target: production
          push: true
          tags: |
            ghcr.io/${{ github.repository }}-web:latest
            ghcr.io/${{ github.repository }}-web:${{ github.sha }}

  deploy:
    name: Deploy to VM via Tailscale
    needs: [publish]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Connect to Tailscale
        uses: tailscale/github-action@v3
        with:
          oauth-client-id: ${{ secrets.TS_OAUTH_CLIENT_ID }}
          oauth-secret: ${{ secrets.TS_OAUTH_SECRET }}
          tags: tag:ci

      - name: Deploy updated containers
        env:
          SSH_HOST: ${{ vars.SSH_HOST }}
          SSH_USER: ${{ vars.SSH_USER }}
          SSH_KNOWN_HOSTS: ${{ vars.SSH_KNOWN_HOSTS }}
          APP_DIR: ${{ vars.APP_DIR }}
          SSH_PRIVATE_KEY: ${{ secrets.SSH_PRIVATE_KEY }}
        run: |
          set -euo pipefail
          KEY_FILE="$(mktemp)"
          KNOWN_HOSTS_FILE="$(mktemp)"
          trap 'rm -f "$KEY_FILE" "$KNOWN_HOSTS_FILE"' EXIT
          chmod 600 "$KEY_FILE" "$KNOWN_HOSTS_FILE"
          printf '%s\n' "$SSH_PRIVATE_KEY" > "$KEY_FILE"
          printf '%s\n' "$SSH_KNOWN_HOSTS" > "$KNOWN_HOSTS_FILE"
          ssh -i "$KEY_FILE" \
            -o StrictHostKeyChecking=yes \
            -o UserKnownHostsFile="$KNOWN_HOSTS_FILE" \
            "$SSH_USER@$SSH_HOST" \
            bash -s -- "$APP_DIR" <<'EOF'
          set -euo pipefail
          cd "$1"
          docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
          docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --remove-orphans
          EOF
```

> **Preferred alternative:** Enable **Tailscale SSH** with ACL checks (`ssh` block targeting `tag:server`) to eliminate static SSH private keys entirely. If using key-based SSH as shown above, pin `SSH_KNOWN_HOSTS` and keep `StrictHostKeyChecking=yes`.

*(If your GHCR packages are private, log in once on the VM with a read-only `read:packages` Personal Access Token via `docker login ghcr.io`.)*

---

## Day-to-Day Developer Workflow

1. Create a feature branch locally and run `./.helper/linux/dev.sh` (or `.\.helper\windows\dev.ps1`).
2. Run `./.helper/linux/test.sh` before committing.
3. Open a Pull Request targeting `main` — CI verifies linting, typechecks, unit/integration/architecture tests, and coverage gates.
4. Merge the PR into `main` — GitHub Actions builds fresh non-root images, pushes them to GHCR, connects briefly over Tailscale, and updates the running containers (including automatic Alembic migrations on API startup).
