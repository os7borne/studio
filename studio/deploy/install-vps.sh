#!/bin/sh
# Install studio natively on a VPS: a systemd service on 127.0.0.1,
# fronted by the host Caddy, with Cloudflare Access in front of the hostname. Idempotent; run as root ON the VPS.
#   sh install-vps.sh /opt/studio/src            (the folder holding pyproject.toml and studio/)
# It does NOT start the service and does NOT touch Caddy: studio refuses to start until Access is configured.
set -eu
SRC="${1:-/opt/studio/src}"
PORT="${STUDIO_PORT:-3016}"
[ -f "$SRC/pyproject.toml" ] || { echo "no pyproject.toml in $SRC" >&2; exit 1; }

# A Chrome-family browser draws PDF and PNG exports (and the layout checks). Use one that is there; else try to install one; else carry on
# without it (every other export still works) and say so. Set STUDIO_CHROME in /etc/studio/studio.env to point at a different one.
CHROME=""
for c in google-chrome google-chrome-stable chromium chromium-browser chrome microsoft-edge; do
  p="$(command -v "$c" 2>/dev/null || true)"; [ -n "$p" ] && { CHROME="$p"; break; }
done
if [ -z "$CHROME" ] && command -v apt-get >/dev/null 2>&1; then
  echo "No Chrome or Chromium found; installing chromium for PDF and PNG export..."
  (apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends chromium) >/dev/null 2>&1 || true
  CHROME="$(command -v chromium 2>/dev/null || command -v chromium-browser 2>/dev/null || true)"
  # On Ubuntu the chromium package is a snap launcher, which a system service cannot run: treat that as not installed.
  case "$(readlink -f "$CHROME" 2>/dev/null)" in */snap*) CHROME="";; esac
fi
# fonts the themes use (Calibri's metric-compatible Carlito, and a sans and serif fallback); the display font loads from Google Fonts when online
command -v apt-get >/dev/null 2>&1 && (DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends fonts-crosextra-carlito fonts-liberation fonts-dejavu-core) >/dev/null 2>&1 || true
if [ -n "$CHROME" ]; then echo "PDF and PNG export will use $CHROME"; else echo "WARNING: no Chrome or Chromium found, so PDF and PNG export is off (Word, Markdown, web page, Excel and CSV still work). Install one, then set STUDIO_CHROME=/path/to/it in /etc/studio/studio.env." >&2; fi

id studio >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/studio --shell /usr/sbin/nologin studio
mkdir -p /opt/studio /srv/studio /etc/studio
python3 -m venv /opt/studio/venv
/opt/studio/venv/bin/pip uninstall --quiet --yes studio >/dev/null 2>&1 || true   # the package's name before studio-work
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
# an existing install gains the setting without losing anything it has
if [ -n "$CHROME" ] && ! grep -q '^STUDIO_CHROME=' /etc/studio/studio.env; then echo "STUDIO_CHROME=$CHROME" >> /etc/studio/studio.env; fi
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
# a browser render needs room of its own on top of the server (about 500 MB); renders run one at a time
MemoryMax=800M

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
echo "installed. Next: set STUDIO_CF_TEAM and STUDIO_CF_AUD in /etc/studio/studio.env, run"
echo "  sudo -u studio /opt/studio/venv/bin/studio token add <agent> --scope write --workspace /srv/studio"
echo "then: systemctl enable --now studio, and add the Caddy block (deploy/Caddyfile.snippet)."
