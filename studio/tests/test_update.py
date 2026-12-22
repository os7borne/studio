"""studio update: version order, the daily check and its cache, the options, refreshing instruction files, what's new."""
import json, os, sys, tempfile, shutil, time
from studio import update as U, __version__ as V

n = 0
def check(name, ok):
    global n
    if not ok:
        print("FAIL", name); sys.exit(1)
    n += 1; print("PASS", name)

check("versions compare as numbers, not text", U.newer("0.10.0", "0.9.9") and U.newer("v1.0.0", "0.99") and not U.newer("0.2.0", "0.2.0") and U.newer("0.3.0", "0.3.0-rc1"))
check("the package version is the one in pyproject", f'version = "{V}"' in open(os.path.join(os.path.dirname(U.HERE), "pyproject.toml")).read() if os.path.exists(os.path.join(os.path.dirname(U.HERE), "pyproject.toml")) else True)

tmp = tempfile.mkdtemp(prefix="studio-upd-")
try:
    rel = os.path.join(tmp, "release.json")
    def release(tag, body="- a new thing"):
        json.dump({"tag_name": tag, "body": body, "html_url": "https://example.invalid/r"}, open(rel, "w"))
    os.environ["STUDIO_UPDATE_URL"] = "file://" + rel
    os.environ["STUDIO_PYPI_URL"] = "file://" + rel          # any readable file means "that version is on PyPI"
    os.environ.pop("STUDIO_SRC", None)
    ws = os.path.join(tmp, "ws"); os.makedirs(ws)

    release("v99.0.0", "- fast\n- shiny")
    r = U.check(ws)
    check("a newer release is reported with its notes and a question is due", r["status"] == "available" and r["latest"] == "99.0.0" and "shiny" in r["notes"] and r["ask_due"] and r["auto"] == "ask")
    release("v0.0.1")
    check("the answer is cached for a day, so a second check does not look again", U.check(ws)["latest"] == "99.0.0")
    check("--force looks again", U.check(ws, force=True)["status"] == "current")
    release("v99.0.0")
    check("after a day it looks again by itself", U.check(ws, now=time.time() + 90000)["status"] == "available")

    U.set_option(ws, "snooze")
    check("'not now' stops the question for a while", U.check(ws)["ask_due"] is False and U.check(ws, now=time.time() + 4 * 86400)["ask_due"] is True)
    U.set_option(ws, "auto", "on")
    r = U.check(ws)
    check("with automatic updates on the agent is not asked", r["auto"] == "on" and r["ask_due"] is False and r["status"] == "available")
    U.set_option(ws, "checks", "off")
    check("checks can be turned off", U.check(ws)["status"] == "disabled")
    U.set_option(ws, "checks", "on")

    ws2 = os.path.join(tmp, "ws2"); os.makedirs(ws2)
    os.environ["STUDIO_UPDATE_URL"] = "file://" + os.path.join(tmp, "nothing.json")
    check("no release or no network is 'unknown', never an error", U.check(ws2)["status"] == "unknown")

    # instruction files
    from studio.workspace import init
    w3 = os.path.join(tmp, "w3"); init(w3)
    ag = os.path.join(w3, "AGENTS.md")
    check("a fresh workspace has nothing to refresh", U.refresh_files(w3)["same"] and not U.refresh_files(w3)["kept"])
    open(ag, "a").write("\nmy own rule\n")
    res = U.refresh_files(w3)
    check("an edited instruction file is kept and the new text is written beside it", "AGENTS.md" in res["kept"] and os.path.exists(ag + ".new") and "my own rule" in open(ag).read())
    stale = os.path.join(w3, "CLAUDE.md"); old = open(stale).read()
    open(stale, "w").write("old text from an earlier version\n"); U.record_files(w3, ["CLAUDE.md"])
    res = U.refresh_files(w3)
    check("an unedited old copy is replaced with the new one", "CLAUDE.md" in res["updated"] and open(stale).read() == old and not os.path.exists(stale + ".new"))
    os.remove(os.path.join(w3, ".claude", "skills", "studio", "SKILL.md"))
    check("a file that is missing is not created behind your back", ".claude/skills/studio/SKILL.md" in [m.replace(os.sep, "/") for m in U.refresh_files(w3)["missing"]])

    built, failed = U.rebuild(w3)
    check("every deck, doc and sheet is rebuilt", built >= 4 and not failed)

    cl = os.path.join(tmp, "CHANGELOG.md")
    open(cl, "w").write("# Changelog\n\n## 0.3.0\n- c\n\n## 0.2.0\n- b\n\n## 0.1.0\n- a\n")
    s = U.changelog_since("0.1.0", cl)
    check("what's new lists only versions newer than yours", "0.3.0" in s and "0.2.0" in s and "0.1.0" not in s and U.changelog_since("0.3.0", cl) == "")
    check("the packaged changelog has an entry for this version", f"## {V}" in open(os.path.join(U.HERE, "CHANGELOG.md")).read())
    cmd = U.upgrade_command("pip", "1.2.3")[0]
    check("a pip install is upgraded from PyPI at the released version", cmd[1:3] == ["-m", "pip"] and cmd[-1] == "studio-work==1.2.3")
    check("uvx and source folders are told what to do, not installed over", all(U.upgrade_command(m)[0] is None and U.upgrade_command(m)[1] for m in ("uvx", "source")))
    site = os.path.join(tmp, "site"); here = os.path.join(site, "studio"); os.makedirs(here)
    check("no package record means a source folder", U.install_method("/x", here) == "source")
    new_info, old_info = os.path.join(site, "studio_work-9.dist-info"), os.path.join(site, "studio-0.2.5.dist-info")
    os.makedirs(new_info); os.makedirs(old_info)
    check("the install method is read from the environment's path",
          [U.install_method(p, here) for p in ("/h/.local/share/uv/tools/studio-work", "/h/.local/share/pipx/venvs/studio-work", "/h/.cache/uv/archive-v0/ab12", "/usr")] == ["uv", "pipx", "uvx", "pip"])
    check("npm and npx installs are told what to do", [U.install_method("/usr", h) for h in ("/n/lib/node_modules/studio-work/studio", "/h/.npm/_npx/ab/node_modules/studio-work/studio")] == ["npm", "npx"]
          and all(U.upgrade_command(m)[0] is None and "studio-work@latest" in U.upgrade_command(m)[1] for m in ("npm", "npx")))
    pkg = os.path.join(os.path.dirname(U.HERE), "npm", "package.json")
    check("the npm package has the same version", not os.path.exists(pkg) or json.load(open(pkg))["version"] == V)
    check("a Homebrew install is told to use brew", all(U.install_method(p, here) == "brew" for p in ("/opt/homebrew/Cellar/studio-work/1.0/libexec", "/opt/homebrew/opt/studio-work/libexec"))
          and U.upgrade_command("brew")[0] is None and "brew upgrade studio-work" in U.upgrade_command("brew")[1])
    check("a tool environment under the old name asks for one reinstall", U.old_tool_env("pipx", "/h/pipx/venvs/studio") and not U.old_tool_env("pipx", "/h/pipx/venvs/studio-work"))
    check("someone else's package called studio is left alone", U.drop_old_record(here) is False and os.path.isdir(old_info))
    open(os.path.join(old_info, "entry_points.txt"), "w").write("[console_scripts]\nstudio = studio.__main__:cli\n")
    check("our old package record is removed, the files stay", U.drop_old_record(here) is True and not os.path.exists(old_info) and os.path.isdir(here) and os.path.isdir(new_info))
    os.environ["STUDIO_PYPI_URL"] = "file://" + os.path.join(tmp, "nothing.json")
    check("a release that is not on PyPI yet is not offered", U.check(ws, force=True)["status"] == "current")
    os.environ["STUDIO_PYPI_URL"] = "file://" + rel
    ag_text = open(os.path.join(U.HERE, "AGENTS.md")).read()
    check("the agent instructions say when to check, what to ask and never to install without a yes", "studio update --check --json" in ag_text and "update automatically" in ag_text and "Never install an update without the user's yes" in ag_text)

    import subprocess
    os.environ["STUDIO_UPDATE_URL"] = "file://" + rel
    out = subprocess.run([sys.executable, "-m", "studio", "update", "--check", "--json", "--workspace", ws2], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=os.path.dirname(U.HERE)))
    check("the command prints JSON an agent can read", json.loads(out.stdout)["status"] in ("available", "unknown"))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f"all passed ({n})")
