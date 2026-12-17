#!/bin/sh
# Install studio natively on a VPS: a systemd service on 127.0.0.1,
# fronted by the host Caddy, with Cloudflare Access in front of the hostname. Idempotent; run as root ON the VPS.
#   sh install-vps.sh /opt/studio/src            (the folder holding pyproject.toml and studio/)
# It does NOT start the service and does NOT touch Caddy: studio refuses to start until Access is configured.
set -eu
SRC="${1:-/opt/studio/src}"
PORT="${STUDIO_PORT:-3016}"
[ -f "$SRC/pyproject.toml" ] || { echo "no pyproject.toml in $SRC" >&2; exit 1; }

id studio >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/studio --shell /usr/sbin/nologin studio
mkdir -p /opt/studio /srv/studio /etc/studio
python3 -m venv /opt/studio/venv
/opt/studio/venv/bin/pip install --quiet --upgrade "$SRC"
[ -d /srv/studio/decks ] || /opt/studio/venv/bin/studio init /srv/studio >/dev/null
chown -R studio:studio /srv/studio
chmod 750 /srv/studio

if [ ! -f /etc/studio/studio.env ]; then
  cat > /etc/studio/studio.env <<EOF
# Cloudflare Zero Trust team name (the "myteam" in myteam.cloudflareaccess.com)
STUDIO_CF_TEAM=
# Application Audience (AUD) tag of the Access application for the studio hostname
STUDIO_CF_AUD=
STUDIO_WORKSPACE=/srv/studio
STUDIO_PORT=$PORT
EOF
fi
chmod 640 /etc/studio/studio.env && chown root:studio /etc/studio/studio.env

cat > /etc/systemd/system/studio.service <<EOF
[Unit]
Description=studio host (behind Cloudflare Access)
After=network-online.target

[Service]
User=studio
Group=studio
EnvironmentFile=/etc/studio/studio.env
ExecStart=/opt/studio/venv/bin/studio host --workspace /srv/studio --bind 127.0.0.1 --port $PORT
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/srv/studio
ProtectHome=true
PrivateTmp=true
MemoryMax=400M

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
echo "installed. Next: set STUDIO_CF_TEAM and STUDIO_CF_AUD in /etc/studio/studio.env, run"
echo "  sudo -u studio /opt/studio/venv/bin/studio token add <agent> --scope write --workspace /srv/studio"
echo "then: systemctl enable --now studio, and add the Caddy block (deploy/Caddyfile.snippet)."
