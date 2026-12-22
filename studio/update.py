"""Keeping a local studio up to date: `studio update`.

The experience is meant to go through the user's agent (AGENTS.md tells it when to check and what to ask), and this
module is the tool underneath. It never installs anything on its own: `check` only reads, `apply` runs when someone
(the user, or an agent the user agreed to) asks for it.

Source: the latest GitHub release of the public repository gives the version and notes; the package itself comes from
PyPI (studio-work). The check is one plain GET to GitHub's public API and, when that shows a newer version, one to PyPI to
see that it can be installed. Neither sends anything about the user or their files, runs more than once a day, and both
can be turned off.

State lives in <workspace>/.studio/update.json:  {"checked", "latest", "auto", "checks", "asked"}
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

from . import __version__

REPO = "os7borne/studio"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
DIST = "studio-work"          # the name on PyPI; the command and the import are both `studio`
OLD_DIST = "studio"          # what installs from before PyPI are registered as
PYPI = "https://pypi.org/pypi/" + DIST + "/{version}/json"
HERE = os.path.dirname(os.path.abspath(__file__))
DAY = 24 * 3600
ASK_AGAIN = 3 * DAY          # after "not now", the agent waits this long before asking again
# files copied into a workspace by `studio init` and refreshed by `studio update` (workspace-relative path -> packaged source)
MANAGED = {
    "AGENTS.md": ("AGENTS.md",),
    "CLAUDE.md": ("templates", "CLAUDE.md"),
    os.path.join(".claude", "skills", "studio", "SKILL.md"): ("templates", "SKILL.md"),
}


def parse(v):
    """'v0.2.10' -> (0, 2, 10, 1). A pre-release ('0.3.0-rc1') sorts before the same number without it."""
    v = str(v or "").strip().lstrip("vV")
    core, _, pre = v.partition("-")
    nums = tuple(int(x) for x in re.findall(r"\d+", core)[:4]) or (0,)
    return nums + ((0,) if pre else (1,))


def newer(a, b):
    return parse(a) > parse(b)


def _state_path(ws):
    return os.path.join(ws, ".studio", "update.json")


def load_state(ws):
    try:
        with open(_state_path(ws), encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(ws, d):
    os.makedirs(os.path.join(ws, ".studio"), exist_ok=True)
    tmp = _state_path(ws) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, _state_path(ws))


def _get(url, timeout=8):
    """The body of a URL, or None. urllib first; curl as a fallback, because some Python installs lack working certificates."""
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "studio-update-check"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        pass
    if url.startswith(("http://", "https://")):
        try:
            r = subprocess.run(["curl", "-fsSL", "--max-time", str(timeout), "-H", "Accept: application/vnd.github+json", "-A", "studio-update-check", url],
                               capture_output=True, text=True, timeout=timeout + 4)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout
        except Exception:  # noqa: BLE001
            pass
    return None


def fetch_latest():
    """{'version', 'tag', 'notes', 'url'} for the newest release, or None when it cannot be read or none is published yet."""
    body = _get(os.environ.get("STUDIO_UPDATE_URL") or API)
    if not body:
        return None
    try:
        d = json.loads(body)
    except ValueError:
        return None
    tag = d.get("tag_name") if isinstance(d, dict) else None
    if not tag:
        return None
    return {"version": str(tag).lstrip("vV"), "tag": tag, "notes": (d.get("body") or "").strip(), "url": d.get("html_url") or ""}


def published(version):
    """True when PyPI has this version, so that offering it cannot lead to a failed install."""
    if os.environ.get("STUDIO_SRC"):
        return True
    url = (os.environ.get("STUDIO_PYPI_URL") or PYPI).replace("{version}", str(version))
    return bool(_get(url))


def check(ws, force=False, now=None):
    """What an agent needs to decide what to say. Reads a cached answer for a day unless force. Never installs.

    status: current | available | unknown (could not reach GitHub, or no release yet) | disabled (checks are off)
    """
    now = time.time() if now is None else now
    st = load_state(ws)
    out = {"status": "current", "current": __version__, "latest": None, "notes": "", "url": "",
           "auto": st.get("auto", "ask"), "ask_due": False, "checked": st.get("checked")}
    if st.get("checks") == "off" and not force:
        out["status"] = "disabled"
        return out
    latest = st.get("latest")
    if force or not st.get("checked") or now - float(st.get("checked") or 0) >= DAY:
        got = fetch_latest()
        st["checked"] = now
        if got:
            st["latest"] = latest = got
        save_state(ws, st)
        out["checked"] = now
    if latest and newer(latest.get("version"), __version__) and not published(latest.get("version")):
        out["latest"] = __version__      # released on GitHub but not on PyPI yet: nothing to install
        st.pop("checked", None)          # so the next check looks again
        save_state(ws, st)
    elif latest and newer(latest.get("version"), __version__):
        out.update(status="available", latest=latest["version"], notes=latest.get("notes", ""), url=latest.get("url", ""))
        out["ask_due"] = st.get("auto", "ask") != "on" and now - float(st.get("asked") or 0) >= ASK_AGAIN
    elif latest:
        out["latest"] = latest.get("version")
    else:
        out["status"] = "unknown"
    return out


def set_option(ws, key, value=None):
    st = load_state(ws)
    if key == "snooze":
        st["asked"] = time.time()
    else:
        st[key] = value
    save_state(ws, st)


# ---- refreshing the files a workspace holds a copy of -------------------------------------------------------------------

def _sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _hashes_path(ws):
    return os.path.join(ws, ".studio", "files.json")


def _load_hashes(ws):
    try:
        with open(_hashes_path(ws), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def record_files(ws, rels=None):
    """Remember the hash of each managed file as it is now, so a later refresh can tell an unedited copy from an edited one."""
    h = _load_hashes(ws)
    for rel in (MANAGED if rels is None else rels):
        s = _sha(os.path.join(ws, rel))
        if s:
            h[rel] = s
    os.makedirs(os.path.join(ws, ".studio"), exist_ok=True)
    with open(_hashes_path(ws), "w", encoding="utf-8") as f:
        json.dump(h, f, indent=1)


def refresh_files(ws):
    """Bring the instruction files up to date without touching anyone's edits.

    -> {'updated': [...], 'kept': [...], 'same': [...], 'missing': [...]}
    An unedited copy (its hash is the one we recorded) is replaced. An edited copy, or an old one from before hashes were
    recorded that differs from the new version, is left alone and the new text is written beside it as <name>.new.
    A file that is not there is not created: `studio init` does that.
    """
    h = _load_hashes(ws)
    res = {"updated": [], "kept": [], "same": [], "missing": []}
    for rel, parts in MANAGED.items():
        dst = os.path.join(ws, rel)
        src = os.path.join(HERE, *parts)
        if not os.path.exists(dst):
            res["missing"].append(rel)
            continue
        cur, new = _sha(dst), _sha(src)
        if cur == new:
            res["same"].append(rel)
        elif cur == h.get(rel):
            with open(src, "rb") as a, open(dst, "wb") as b:
                b.write(a.read())
            res["updated"].append(rel)
        else:
            with open(src, "rb") as a, open(dst + ".new", "wb") as b:
                b.write(a.read())
            res["kept"].append(rel)
    record_files(ws, res["updated"] + res["same"])
    return res


def rebuild(ws):
    """Rebuild every deck, doc and sheet in <ws>/decks so old pages pick up the new interface. -> (built, failed)"""
    from . import build as B, docs as D, sheet as SH
    root = os.path.join(ws, "decks")
    built, failed = 0, []
    if not os.path.isdir(root):
        return 0, []
    for name in sorted(os.listdir(root)):
        folder = os.path.join(root, name)
        mod = next((m for fn, m in (("deck.json", B), ("doc.json", D), ("sheet.json", SH)) if os.path.isfile(os.path.join(folder, fn))), None)
        if not mod:
            continue
        try:
            mod.build(folder)
            built += 1
        except Exception as e:  # noqa: BLE001  (one broken item must not stop the rest)
            failed.append(f"{name}: {e}")
    return built, failed


# ---- what's new ----------------------------------------------------------------------------------------------------------

def changelog_since(old, path=None):
    """The CHANGELOG.md sections for versions newer than `old`, as text ('' when there are none)."""
    try:
        with open(path or os.path.join(HERE, "CHANGELOG.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    out = []
    for block in re.split(r"(?m)^(?=## )", text):
        m = re.match(r"## \[?v?([0-9][^\]\s]*)", block)
        if m and newer(m.group(1), old):
            out.append(block.strip())
    return "\n\n".join(out)


# ---- installing ----------------------------------------------------------------------------------------------------------

def _dist_infos(name, site):
    return glob.glob(os.path.join(site, name.replace("-", "_") + "-*.dist-info"))


def install_method(prefix=None, here=None):
    """How this copy was installed: 'npm', 'npx', 'brew', 'uvx', 'uv', 'pipx', 'pip', or 'source' (a checkout or an editable install)."""
    here = here or HERE
    site = os.path.dirname(here)
    folder = site.replace("\\", "/")
    if folder.endswith("/node_modules/studio-work"):
        return "npx" if "/_npx/" in folder else "npm"
    if not (_dist_infos(DIST, site) or _dist_infos(OLD_DIST, site)):
        return "source"
    p = (prefix or sys.prefix).replace("\\", "/")
    if "/Cellar/studio-work/" in p or "/opt/studio-work/libexec" in p:
        return "brew"
    if "/uv/tools/" in p:
        return "uv"
    if re.search(r"/(uv/|\.cache/uv/)?(archive|environments|builds)-v\d+/", p):
        return "uvx"
    if "/pipx/venvs/" in p:
        return "pipx"
    return "pip"


def old_tool_env(method, prefix=None):
    """True for a pipx or uv tool environment named after the old package, which cannot be upgraded in place."""
    p = (prefix or sys.prefix).replace("\\", "/").rstrip("/")
    return method in ("pipx", "uv") and p.rsplit("/", 1)[-1] == OLD_DIST


def upgrade_command(method, version=None):
    """(command to run, None) or (None, what to tell the user when studio must not install it itself)."""
    src = os.environ.get("STUDIO_SRC")
    spec = src or (f"{DIST}=={version}" if version else DIST)
    pip = [sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", spec]
    if method == "source":
        return None, "this studio runs from a source folder: update that folder (for example with git pull)."
    if method == "npm":
        return None, (f"studio was installed with npm. Run:  npm install -g {DIST}@latest\n"
                      f"then, to refresh this workspace:  studio update --finish {__version__}")
    if method == "npx":
        return None, f"you are running studio with npx; start it as `npx {DIST}@latest` to get the new version."
    if method == "brew":
        return None, (f"studio was installed with Homebrew. Run:  brew upgrade {DIST}\n"
                      f"then, to refresh this workspace:  studio update --finish {__version__}")
    if method == "uvx":
        return None, f"you are running studio with uvx; start it as `uvx {DIST}@latest` to get the new version."
    if old_tool_env(method):
        tool = "pipx" if method == "pipx" else "uv tool"
        return None, f"studio is now published as {DIST}. Run once:  {tool} uninstall {OLD_DIST} && {tool} install {DIST}"
    if method in ("pipx", "uv"):
        exe = shutil.which(method)
        if not exe:
            return None, f"{method} is not on PATH; run:  {method} {'tool ' if method == 'uv' else ''}upgrade {DIST}"
        return ([exe, "tool", "upgrade", DIST] if method == "uv" else [exe, "upgrade", DIST]), None
    return pip, None


def drop_old_record(here=None):
    """Remove the leftover `studio` package record once `studio-work` is installed over it.

    Only the record is deleted. `pip uninstall studio` would delete the files too, which the two records share.
    """
    site = os.path.dirname(here or HERE)
    if not _dist_infos(DIST, site):
        return False
    removed = False
    for info in _dist_infos(OLD_DIST, site):
        try:
            with open(os.path.join(info, "entry_points.txt"), encoding="utf-8") as f:
                ours = "studio.__main__:cli" in f.read()
        except OSError:
            continue          # not ours (PyPI has an unrelated package called studio)
        if ours:
            shutil.rmtree(info, ignore_errors=True)
            removed = True
    return removed


def apply(ws, say=print):
    """Install the newest release, refresh the workspace's instruction files and rebuild its pages. -> exit code"""
    info = check(ws, force=True)
    if info["status"] != "available":
        say("studio is up to date." if info["status"] == "current" else "could not find a newer release (offline, or none published yet).")
        return 0 if info["status"] == "current" else 1
    cmd, instead = upgrade_command(install_method(), info["latest"])
    if not cmd:
        say(f"studio {info['latest']} is available. {instead}")
        return 1
    say(f"updating studio {info['current']} -> {info['latest']} ...")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        say("the install failed; nothing was changed in your workspace.\n" + (r.stderr or r.stdout).strip()[-600:])
        return 1
    # the files on disk are new now but this process still runs the old code, so finish in a fresh one
    return subprocess.run([sys.executable, "-m", "studio", "update", "--finish", info["current"], "--workspace", ws]).returncode


def finish(ws, old, say=print):
    """Second half of an update, run by the new code: refresh files, rebuild pages, print what's new."""
    drop_old_record()
    if not newer(__version__, old):
        say(f"the install ran but studio is still {__version__}; try again later.")
        return 1
    files = refresh_files(ws)
    built, failed = rebuild(ws)
    st = load_state(ws)
    st["asked"] = 0
    save_state(ws, st)
    say(f"studio is now {__version__}.")
    if files["updated"]:
        say("refreshed: " + ", ".join(files["updated"]))
    for rel in files["kept"]:
        say(f"kept your edited {rel}; the new version is beside it as {rel}.new, so you can merge what you want")
    say(f"rebuilt {built} page(s)" + (f"; could not rebuild: {'; '.join(failed)}" if failed else ""))
    news = changelog_since(old)
    if news:
        say("\nWhat's new:\n" + news)
    say("\nRestart your agent so it picks up any new tools.")
    return 0
