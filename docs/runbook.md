# Hisab — Production Runbook

## 1. Server provisioning

- Provider: Hetzner Cloud
- Region: Helsinki (`hel1`)
- Instance: CPX21 or larger (3 vCPU, 4 GB RAM, 80 GB SSD)
- OS: Ubuntu 24.04 LTS
- IPv4 + IPv6 enabled
- Add an SSH key during provisioning

After provision, SSH in as root and run:

```bash
curl -fsSL https://raw.githubusercontent.com/executetyt/wallet/claude/hisab-miniapp-mvp-5K8zD/scripts/server-bootstrap.sh | \
  HISAB_USER=hisab SSH_PUBKEY="ssh-ed25519 AAAA... user@host" bash
```

(Or scp `scripts/server-bootstrap.sh` and run it locally.)

## 2. DNS

Create two A records pointing to the server IP:

| Host                  | Type | Value        |
|-----------------------|------|--------------|
| `api.hisab.app`       | A    | <server-ip>  |
| `app.hisab.app`       | A    | <server-ip>  |

Wait for propagation; verify with `dig +short api.hisab.app`.

## 3. Project setup

As `hisab` user:

```bash
cd /opt/hisab
git clone https://github.com/executetyt/wallet.git .
git checkout claude/hisab-miniapp-mvp-5K8zD
cp .env.example .env
chmod 600 .env
```

Fill secrets in `.env` (see TZ §15.1 / `.env.example`):

- `BOT_TOKEN` — from BotFather
- `BOT_USERNAME` — from BotFather
- `MINIAPP_URL=https://app.hisab.app`
- `POSTGRES_PASSWORD` — `openssl rand -hex 32`
- `INTEGRATION_ENC_KEY` — `openssl rand -base64 32` prefixed `base64:`
- `SECRET_KEY` — `openssl rand -hex 32`
- `AGE_RECIPIENT` — `age-keygen -o ~/.age-key.txt` (KEEP PRIVATE KEY ON LAPTOP, not on server)
- `B2_ACCOUNT_ID`, `B2_APPLICATION_KEY` — Backblaze B2 credentials

## 4. Caddy

```bash
sudo ln -s /opt/hisab/Caddyfile /etc/caddy/sites.d/hisab.caddy
sudo tee -a /etc/caddy/Caddyfile <<'EOF'
import /etc/caddy/sites.d/*.caddy
EOF
sudo systemctl reload caddy
```

Caddy will obtain Let's Encrypt certificates automatically on first request.

## 5. GHCR login & first deploy

Create a GitHub PAT with `read:packages` and store it locally:

```bash
echo "<PAT>" | docker login ghcr.io -u <github-username> --password-stdin
```

Then:

```bash
./scripts/deploy.sh
```

Watch for `health check ok` at the end. If it fails, `docker compose -f docker-compose.prod.yml logs api`.

## 6. Telegram bot wiring

In BotFather:

- `/newbot` → name "Hisab", username `hisab_finance_bot`
- `/setdomain` for the new bot → `app.hisab.app`
- `/setmenubutton` for the new bot → text "Открыть Hisab", URL `https://app.hisab.app`

Open the bot in Telegram, tap "Открыть Hisab", onboarding starts.

## 7. ЮKassa integration

In Mini App: Settings → Integrations → ЮKassa. Paste:

- Shop ID
- Secret Key

Backend encrypts and registers the webhook automatically.

## 8. Backups

Cron is installed by `server-bootstrap.sh`. Verify:

```bash
sudo crontab -l -u hisab
```

Run once manually to confirm: `/opt/hisab/scripts/backup.sh`. Check `b2:hisab-backups/` for the file.

## 9. Updates

```bash
cd /opt/hisab
git pull
./scripts/deploy.sh
```

CI tags `vX.Y.Z` automatically build & push new images; `deploy.sh pull` picks up the latest matching `TAG` (or `latest`).

## 10. Disaster recovery drill

See `docs/dr.md` (TODO, written end of Sprint 5).
