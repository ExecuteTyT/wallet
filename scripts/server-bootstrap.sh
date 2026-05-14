#!/usr/bin/env bash
# Idempotent server bootstrap for Hetzner Helsinki (Ubuntu 24.04 LTS).
# Run as root on a fresh VM.

set -euo pipefail

HISAB_USER="${HISAB_USER:-hisab}"
SSH_PUBKEY="${SSH_PUBKEY:-}"

log()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[!]\033[0m %s\n' "$*"; }

# --- 1. System update ---
log "apt update + base packages"
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg ufw age rclone fail2ban

# --- 2. hisab user ---
if ! id -u "$HISAB_USER" >/dev/null 2>&1; then
  log "creating user $HISAB_USER"
  useradd -m -s /bin/bash "$HISAB_USER"
  usermod -aG sudo "$HISAB_USER"
  if [ -n "$SSH_PUBKEY" ]; then
    install -d -m 700 -o "$HISAB_USER" -g "$HISAB_USER" "/home/$HISAB_USER/.ssh"
    echo "$SSH_PUBKEY" > "/home/$HISAB_USER/.ssh/authorized_keys"
    chown "$HISAB_USER:$HISAB_USER" "/home/$HISAB_USER/.ssh/authorized_keys"
    chmod 600 "/home/$HISAB_USER/.ssh/authorized_keys"
  else
    warn "SSH_PUBKEY env var not set; add key manually before disabling password login"
  fi
fi

# --- 3. Docker ---
if ! command -v docker >/dev/null 2>&1; then
  log "installing Docker CE"
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  usermod -aG docker "$HISAB_USER"
fi

# --- 4. Caddy ---
if ! command -v caddy >/dev/null 2>&1; then
  log "installing Caddy"
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq
  apt-get install -y -qq caddy
fi

# --- 5. Firewall ---
log "configuring ufw"
ufw --force reset >/dev/null
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# --- 6. Project directory ---
install -d -o "$HISAB_USER" -g "$HISAB_USER" -m 755 /opt/hisab
install -d -o "$HISAB_USER" -g "$HISAB_USER" -m 700 /opt/hisab/backups
install -d -o "$HISAB_USER" -g "$HISAB_USER" -m 700 /opt/hisab/secrets

# --- 7. Caddy sites dir ---
install -d -m 755 /etc/caddy/sites.d
log "remember to symlink /opt/hisab/Caddyfile into /etc/caddy/sites.d/hisab.caddy and reload"

log "Bootstrap complete. Next: clone repo into /opt/hisab, fill .env, run docker compose."
