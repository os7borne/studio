#!/bin/sh
# One-step install for studio.
#   curl -fsSL https://raw.githubusercontent.com/os7borne/studio/main/install.sh | sh
# Needs Python 3.9 or newer. Installs the `studio` command for your user only (no sudo).
# STUDIO_SRC overrides where it installs from (default: studio-work on PyPI; a git URL or a local folder also work).
set -e
SRC="${STUDIO_SRC:-studio-work}"
say() { printf '%s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
[ -n "$PY" ] || die "Python 3.9 or newer is required. Install it from https://www.python.org/downloads/ and run this again."

if command -v pipx >/dev/null 2>&1; then
  say "Installing studio with pipx..."
  # before PyPI the package was registered as "studio"; remove that copy so the two do not collide
  if pipx list --short 2>/dev/null | grep -q '^studio 0\.[0-2]\.'; then pipx uninstall studio; fi
  pipx install --force "$SRC"
else
  HOME_DIR="${STUDIO_HOME:-$HOME/.studio}"
  say "Installing studio into $HOME_DIR ..."
  "$PY" -m venv "$HOME_DIR/venv" || die "could not create a virtual environment (on Debian or Ubuntu: apt install python3-venv)"
  "$HOME_DIR/venv/bin/python" -m pip install --quiet --upgrade pip
  "$HOME_DIR/venv/bin/python" -m pip uninstall --quiet --yes studio >/dev/null 2>&1 || true
  "$HOME_DIR/venv/bin/python" -m pip install --quiet --upgrade "$SRC"
  BIN="${STUDIO_BIN:-$HOME/.local/bin}"
  mkdir -p "$BIN"
  ln -sf "$HOME_DIR/venv/bin/studio" "$BIN/studio"
  case ":$PATH:" in *":$BIN:"*) ;; *) say "Add this to your shell profile so the command is found:  export PATH=\"$BIN:\$PATH\"" ;; esac
fi

say ""
say "Installed: $(studio --version 2>/dev/null || echo 'studio (open a new terminal if the command is not found yet)')"
# A Chrome-family browser draws PDF and PNG exports (everything else works without one).
HAVE_CHROME=""
[ -n "${STUDIO_CHROME:-}" ] && [ -x "$STUDIO_CHROME" ] && HAVE_CHROME=1
for c in google-chrome google-chrome-stable chromium chromium-browser chrome microsoft-edge; do command -v "$c" >/dev/null 2>&1 && HAVE_CHROME=1; done
for a in "/Applications/Google Chrome.app" "/Applications/Chromium.app" "/Applications/Microsoft Edge.app" "/Applications/Brave Browser.app"; do [ -d "$a" ] && HAVE_CHROME=1; done
[ -n "$HAVE_CHROME" ] || say "Note: no Chrome or Chromium found. PDF and PNG export need one (install Chrome, or set STUDIO_CHROME=/path/to/it); Word, Markdown, web page, Excel and CSV work without."

say ""
say "Next:"
say "  mkdir my-decks && cd my-decks"
say "  studio init      # workspace, agent instructions, sample deck"
say "  studio open      # opens your library in the browser"
say ""
say "To use an AI agent: start it inside that folder and ask it to build a deck from your brief."
say "It will find AGENTS.md and CLAUDE.md there."
