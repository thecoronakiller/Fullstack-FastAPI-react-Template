# Self-Hosting Guide (Oracle Cloud Free Tier + Tailscale + Cloudflare)

This guide shows how to self-host the stack for **€0/month** on an **Oracle Cloud Always Free VM**, reachable **exclusively over your private Tailscale VPN** with **valid HTTPS certificates** for your own domain — without opening a single public port (`22`, `80`, or `443`) to the internet.

## Target Architecture

```mermaid
flowchart LR
    Device["Your Devices\n(Laptop / Phone + Tailscale)"] -->|Encrypted WireGuard\n100.x.y.z| VM["Oracle Free Tier VM\n(0 public inbound ports)"]
    DNS["Cloudflare DNS\napp.example.com -> 100.x.y.z"] -.->|DNS-01 ACME Challenge| Caddy
    subgraph VM
        Caddy["Caddy (Cloudflare DNS plugin)\nAuto Let's Encrypt HTTPS"] --> Web["Web (127.0.0.1:5173)"]
        Caddy --> API["API (127.0.0.1:8000)"]
        API --> DB["PostgreSQL 16\n(Docker internal network)"]
    end
```

### Why This Pattern?
- **Zero public attack surface:** No SSH, HTTP, or PostgreSQL ports are exposed on the public internet.
- **Real HTTPS (`https://app.example.com`):** No self-signed certificate warnings on mobile or desktop.
- **Free infrastructure:** Oracle Always Free ARM/AMD VM + Tailscale Personal Free + Cloudflare Free DNS.

---

## Step 1: Provision an Oracle Cloud Always Free VM

1. Create an [Oracle Cloud](https://www.oracle.com/cloud/free/) account and open **Compute → Instances → Create Instance**.
2. Choose an **Always Free-eligible** shape:
   - Recommended: **VM.Standard.A1.Flex** (ARM64, up to 4 OCPUs / 24 GB RAM free) or **VM.Standard.E2.1.Micro** (AMD).
3. Select **Ubuntu 24.04 Minimal / Standard**.
4. Upload your SSH public key (disable password authentication).
5. Create the instance and connect initially via SSH:

```bash
ssh ubuntu@<public-ip>
sudo apt update && sudo apt upgrade -y
```

---

## Step 2: Install Docker & Tailscale

### Install Docker Engine + Compose Plugin

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker
docker compose version
```

### Install Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --ssh
```

Note the VM's private Tailscale IPv4 address (`100.x.y.z`):

```bash
tailscale ip -4
```

### Lock Down the Firewall (Zero Public Ports)

1. Verify you can connect via Tailscale first:
   ```bash
   ssh ubuntu@<tailscale-ip>
   ```
2. Configure `ufw` on the VM to allow traffic **only** over `tailscale0`:
   ```bash
   sudo ufw default deny incoming
   sudo ufw default allow outgoing
   sudo ufw allow in on tailscale0
   sudo ufw enable
   ```
3. In the **Oracle Cloud Console → VCN → Security Lists**, remove all public ingress rules (including TCP `22`, `80`, and `443`). Your VM is now completely invisible to public internet scanners.

---

## Step 3: Buy a Domain & Connect Cloudflare

1. Register a domain (e.g. `example.com`) at any registrar (Cloudflare Registrar, Porkbun, INWX, Namecheap, etc.).
2. Add the domain to a free [Cloudflare](https://dash.cloudflare.com/) account and update your registrar's nameservers to the two nameservers Cloudflare provides.
3. Wait until Cloudflare shows the domain status as **Active**.

---

## Step 4: Configure Private DNS Records & API Token

### DNS Records (Cloudflare → DNS → Records)

Create two `A` records pointing to your VM's **Tailscale IP (`100.x.y.z`)** with **Proxy status = DNS only (grey cloud)**:

| Type | Name | Content | Proxy Status |
| :--- | :--- | :--- | :--- |
| `A` | `app` | `100.x.y.z` | DNS only (grey) |
| `A` | `api` | `100.x.y.z` | DNS only (grey) |

> Because `100.64.0.0/10` is a private CGNAT/Tailscale range, devices outside your Tailscale network cannot route to it even if they resolve the DNS name.

### Scoped Cloudflare API Token (for Let's Encrypt DNS-01)

1. Go to **Cloudflare → My Profile → API Tokens → Create Token**.
2. Use the **Edit zone DNS** template.
3. Restrict **Zone Resources** strictly to **Include → Specific zone → `example.com`** (principle of least privilege).
4. Copy the generated token — you will give it to Caddy in the next step.

---

## Step 5: Configure Caddy with Cloudflare DNS-01 TLS

Because port `80` and `443` are closed to the public internet, Caddy uses the **DNS-01 challenge** via Cloudflare to prove domain ownership and auto-renew Let's Encrypt certificates.

1. Install a Caddy build with the `cloudflare` DNS module (via [caddyserver.com/download](https://caddyserver.com/download) or `xcaddy build --with github.com/caddy-dns/cloudflare`).
2. Store your Cloudflare API token securely in `/etc/caddy/caddy.env` (`chmod 600`):
   ```ini
   CLOUDFLARE_API_TOKEN=<your-scoped-cloudflare-token>
   ```
   Reference `EnvironmentFile=/etc/caddy/caddy.env` in the `caddy.service` systemd override (`sudo systemctl edit caddy`).
3. Create `/etc/caddy/Caddyfile`:

```caddyfile
app.example.com {
    tls {
        dns cloudflare {env.CLOUDFLARE_API_TOKEN}
    }
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }
    reverse_proxy 127.0.0.1:5173
}

api.example.com {
    tls {
        dns cloudflare {env.CLOUDFLARE_API_TOKEN}
    }
    # FastAPI sets CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy,
    # and Permissions-Policy; Caddy adds HSTS at the TLS layer to avoid duplicates.
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }
    reverse_proxy 127.0.0.1:8000
}
```

4. Reload Caddy:
   ```bash
   sudo systemctl reload caddy
   ```

---

## Step 6: Deploy the Application

1. Clone your repository on the VM:
   ```bash
   git clone <your-repo-url> ~/app
   cd ~/app
   ```
2. Create `.env` from `.env.example` and lock down permissions:
   ```bash
   cp .env.example .env
   chmod 600 .env
   ```
   Set strong production values:
   - `POSTGRES_PASSWORD`: strong random password
   - `DATABASE_URL`: `postgresql://app_user:<POSTGRES_PASSWORD>@db:5432/app_db`
   - `SECRET_KEY`: output of `python3 -c "import secrets; print(secrets.token_hex(32))"`
   - `ENVIRONMENT=production`
   - `CORS_ORIGINS=https://app.example.com`
3. Start the hardened stack:
   ```bash
   docker compose up --build -d
   docker compose ps
   ```
4. Open `https://app.example.com` from any device connected to your Tailscale network.

---

## Maintenance, CI/CD & Backups

### Automated Deployments via GitHub Actions (CI/CD)

Instead of pulling and rebuilding manually on the VM, follow [docs/ci-cd.md](ci-cd.md) to set up automated deployments: develop locally, open a PR / push to `main`, and let GitHub Actions run all quality gates, push images to GHCR, and update the VM securely over Tailscale without opening public SSH ports.

### Automated Nightly PostgreSQL Backups

Add a cron job on the VM (`crontab -e`) to dump and compress PostgreSQL daily:

```cron
0 3 * * * cd /home/ubuntu/app && set -a && . ./.env && set +a && docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > "/home/ubuntu/backups/db-$(date +\%F).sql.gz" && find /home/ubuntu/backups -name "db-*.sql.gz" -mtime +14 -delete
```

### Need Public Access Instead of VPN-Only?

If you want to expose an app built from this template to public users without opening VM firewall ports, replace the Tailscale-only DNS records with a **Cloudflare Tunnel (`cloudflared`)** pointing to `http://127.0.0.1:5173` and `http://127.0.0.1:8000`, while keeping SSH locked strictly to Tailscale.
