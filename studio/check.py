"""studio check: find problems in a deck before anyone else does.

Static checks (instant, no browser): structure, layouts and blocks, dead page links, missing and unused assets,
placeholder text, long titles, chart data, sources, saved edits and comments.
Rendered checks (headless Chrome): content overflowing the slide, titles over two lines, text outside the type scale,
images that fail to load, saved edits that no longer match their text.

Severity: error = fix before presenting; warn = probably wrong; info = worth a look.
"""
import glob
import html as H
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import threading

from . import build as B
from .serve import make_handler

SEV = {"error": 0, "warn": 1, "info": 2}
FIGURE = re.compile(r"(\$|&#8377;|₹)\s?\d|\d\s?(%|x\b|K\b|M\b|cr\b|L\b)|\b(19|20)\d\d\b")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|XXX|lorem ipsum|placeholder)\b|\?\?", re.I)
NO_SOURCE_NEEDED = {"cover", "summary", "section-index", "closing-ask"}


def _text(h):
    return H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


def _find(findings, slide, sev, rule, msg, via="static"):
    findings.append({"slide": slide, "severity": sev, "rule": rule, "message": msg, "via": via})


def _num_ok(v):
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def _check_spec(findings, sid, sp):
    k = sp.get("kind")
    bad = lambda m: _find(findings, sid, "error", "chart-data", f"{k}: {m}")
    if k in ("bar", "line", "area"):
        cats, ser = sp.get("categories", []), sp.get("series", [])
        if not cats or not ser:
            return bad("needs categories and at least one series")
        if len(set(map(str, cats))) != len(cats):
            _find(findings, sid, "warn", "chart-data", f"{k}: duplicate category names")
        for s in ser:
            if len(s.get("values", [])) != len(cats):
                bad(f"series '{s.get('name')}' has {len(s.get('values', []))} values for {len(cats)} categories")
            elif not all(_num_ok(v) for v in s["values"]):
                bad(f"series '{s.get('name')}' has a value that is not a number")
        if sp.get("mode") == "stack" and any(float(v) < 0 for s in ser for v in s.get("values", []) if _num_ok(v)):
            _find(findings, sid, "warn", "chart-data", "stacked bars with negative values read badly")
    elif k in ("pie", "donut"):
        sl = sp.get("slices", [])
        if len(sl) < 2:
            bad("needs at least two slices")
        elif not all(_num_ok(s.get("value")) for s in sl):
            bad("a slice value is not a number")
        elif any(float(s["value"]) < 0 for s in sl) or sum(float(s["value"]) for s in sl) <= 0:
            bad("slices must be positive")
        elif len(sl) > 6:
            _find(findings, sid, "info", "chart-data", f"{k} with {len(sl)} slices is hard to read; consider a bar chart")
    elif k == "funnel":
        st = sp.get("stages", [])
        vals = [float(s["value"]) for s in st if _num_ok(s.get("value"))]
        if len(vals) != len(st) or len(st) < 2:
            bad("needs two or more numeric stages")
        elif any(b > a for a, b in zip(vals, vals[1:])):
            _find(findings, sid, "warn", "chart-data", "funnel stages increase; a funnel should narrow")
    elif k == "waterfall":
        if not sp.get("steps") or not all(_num_ok(s.get("value")) for s in sp["steps"]):
            bad("needs numeric steps")
    elif k == "scatter":
        pts = [p for s in sp.get("series", []) for p in s.get("points", [])]
        if not pts or not all(_num_ok(p.get("x")) and _num_ok(p.get("y")) for p in pts):
            bad("needs points with numeric x and y")
    elif k == "matrix2x2":
        for it in sp.get("items", []):
            if not (_num_ok(it.get("x")) and _num_ok(it.get("y")) and 0 <= float(it["x"]) <= 1 and 0 <= float(it["y"]) <= 1):
                bad(f"item '{it.get('label')}' needs x and y between 0 and 1")
    elif k == "nested":
        vals = [float(l["value"]) for l in sp.get("levels", []) if _num_ok(l.get("value"))]
        if len(vals) != len(sp.get("levels", [])):
            bad("every level needs a numeric value")
        elif any(b > a for a, b in zip(vals, vals[1:])) and not sp.get("equal"):
            _find(findings, sid, "warn", "chart-data", "nested levels should run largest to smallest")
    elif k in ("process", "cycle", "hub", "venn", "timeline", "tree", "matrix"):
        key = {"process": "steps", "cycle": "nodes", "hub": "spokes", "venn": "sets", "timeline": "events", "tree": "root", "matrix": "rows"}[k]
        if not sp.get(key):
            bad(f"needs '{key}'")
        elif k == "venn" and len(sp["sets"]) not in (2, 3):
            bad("a Venn diagram needs 2 or 3 sets")
        elif k in ("process", "cycle") and len(sp[key]) < 2:
            bad("needs at least two items")


def static_checks(deck_dir, r, findings, inline_scale=True):
    spec, deck = r.spec, r.deck
    ids = ["cover"] + [s["id"] for s in deck.slides]
    n_pages = len(ids)
    for sid, msg in r.errors:
        _find(findings, sid, "error", "render-error", msg)
    for w in deck.warnings:
        m = re.search(r"slide '([^']+)'", w)
        _find(findings, m.group(1) if m else "*", "warn", "chart-source", w)
    home = spec["meta"].get("home")
    if home not in ids:
        _find(findings, "*", "error", "structure", f"meta.home '{home}' is not a slide id")
    used = set()
    parts = [("cover", r.html.split("<section", 2)[1] if "<section" in r.html else "")] + [(p["id"], p["body"]) for p in r.slides]
    for sid, body in parts:
        for m in re.findall(r'data-go="(\d+)"', body):
            if not 1 <= int(m) <= n_pages:
                _find(findings, sid, "error", "dead-link", f"link to page {m}, but the deck has {n_pages} pages")
    markup = re.sub(r"<style>.*?</style>", "", r.html, flags=re.S)
    css = "".join(re.findall(r"<style>(.*?)</style>", r.html, flags=re.S))
    refs = re.findall(r"assets/([^\"')\s<>]+)", markup)
    for cls, m in re.findall(r"\.([\w-]+)\{[^}]*url\(assets/([^)\"']+)\)", css):  # backgrounds named in the CSS count only if a slide uses the class
        if re.search(r'class="[^"]*\b' + re.escape(cls) + r'\b', markup):
            refs.append(m)
    for m in dict.fromkeys(refs):
        used.add(m)
        if not os.path.exists(os.path.join(deck_dir, "assets", m)):
            owner = next((p["id"] for p in r.slides if f"assets/{m}" in p["body"]), "*")
            _find(findings, owner, "error", "missing-asset", f"assets/{m} does not exist")
    adir = os.path.join(deck_dir, "assets")
    if os.path.isdir(adir):
        unused = sorted(f for f in os.listdir(adir) if f not in used and not f.startswith("."))
        if unused:
            _find(findings, "*", "info", "unused-asset", f"{len(unused)} asset file(s) are not used: " + ", ".join(unused[:8]) + (" ..." if len(unused) > 8 else ""))
    cover_hits = PLACEHOLDER.findall(_text(parts[0][1]))
    if cover_hits:
        _find(findings, "cover", "warn", "placeholder", f"{len(cover_hits)} piece(s) of placeholder text left in the cover")
    for p in r.slides:
        sid, body, title = p["id"], p["body"], p["title"]
        t = _text(title)
        if not t:
            _find(findings, sid, "error", "title", "slide has no title")
        elif len(t) > 120:
            _find(findings, sid, "warn", "long-title", f"title is {len(t)} characters; aim for under 120 so it fits two lines")
        hits = PLACEHOLDER.findall(_text(body) + " " + t)
        if hits:
            _find(findings, sid, "warn", "placeholder", f"{len(hits)} piece(s) of placeholder text left in (e.g. '{hits[0] if isinstance(hits[0], str) else hits[0][0]}')")
        for attr in re.findall(r'data-spec="([^"]*)"', body):
            try:
                _check_spec(findings, sid, json.loads(H.unescape(attr)))
            except ValueError:
                _find(findings, sid, "error", "chart-data", "chart data is not valid JSON")
        if (p["layout"] not in NO_SOURCE_NEEDED and p["spec"].get("sources") is not False
                and FIGURE.search(_text(body)) and 'class="note"' not in body and "ource" not in _text(body)):
            _find(findings, sid, "info", "no-source", "slide shows figures but has no source or note line (set \"sources\": false on the slide to silence)")
        if inline_scale:
            scale = set(r.theme.get("type_scale", {}).get("scale", []))
            bad = sorted({float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", body)} - scale) if scale else []
            bad = [b for b in bad if b not in r.theme.get("type_scale", {}).get("exceptions", {}).get(sid, [])]
            if bad:
                _find(findings, sid, "warn", "type-scale", "inline font size(s) outside the type scale: " + ", ".join(f"{b:g}px" for b in bad))
    ep = os.path.join(deck_dir, "edits.json")
    if os.path.exists(ep):
        for k in json.load(open(ep)):
            if k.split(":")[0] not in ids:
                _find(findings, k.split(":")[0], "warn", "stale-edit", f"saved edit '{k}' belongs to a slide that no longer exists")
    cp = os.path.join(deck_dir, "comments.json")
    if os.path.exists(cp):
        cm = json.load(open(cp))
        openc = [c for c in cm if c.get("status") != "done"]
        for c in cm:
            if c.get("orphan") or c.get("slideId") not in ids:
                _find(findings, c.get("slideId") or "*", "warn", "orphan-comment", f"comment {c.get('id')} points at a slide that no longer exists: \"{(c.get('text') or '')[:60]}\"")
        if openc:
            where = sorted({c.get("slideId", "?") for c in openc})
            _find(findings, "*", "info", "open-comments", f"{len(openc)} open comment(s) on: " + ", ".join(where[:8]))


# ---------------------------------------------------------------- rendered checks
def find_browser():
    env = os.environ.get("STUDIO_CHROME")
    if env and os.path.exists(env):
        return env
    for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"):
        if os.path.exists(p):
            return p
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge"):
        if shutil.which(n):
            return shutil.which(n)
    home = os.path.expanduser("~")
    for pat in (f"{home}/Library/Caches/ms-playwright/chromium*/*/chrome-headless-shell", f"{home}/Library/Caches/ms-playwright/chromium*/*/*/*/MacOS/Chromium",
                f"{home}/.cache/ms-playwright/chromium*/chrome-linux/chrome", f"{home}/.cache/ms-playwright/chromium_headless_shell*/chrome-linux/headless_shell"):
        hit = sorted(glob.glob(pat))
        if hit:
            return hit[-1]
    return None


def render_checks(deck_dir, r, findings, browser):
    handler = make_handler(os.path.abspath(deck_dir), overrides={"/deck.html": r.html.encode("utf-8")}, quiet=True)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/deck.html?check=1&mode=present"
    try:
        out = subprocess.run([browser, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--window-size=1440,900",
                              "--virtual-time-budget=20000", "--dump-dom", url], capture_output=True, timeout=120, text=True).stdout
    finally:
        srv.shutdown()
    m = re.search(r'<pre id="deckcheck-result"[^>]*>(.*?)</pre>', out, re.S)
    if not m:
        _find(findings, "*", "warn", "render-skipped", "the browser ran but produced no check result; rendered checks were skipped", "render")
        return False
    known = {p["id"] for p in r.slides} | {"cover"}
    for f in json.loads(H.unescape(m.group(1))):
        if f["rule"] == "stale-edit" and f["slide"] not in known:
            continue  # the static check already says the slide is gone
        f["via"] = "render"
        findings.append(f)

    return True


def run(deck_dir, mode="auto"):
    """mode: auto (render if a browser is found), static, render (browser required)."""
    findings = []
    try:
        r = B.render(deck_dir, collect_errors=True)
    except Exception as e:  # noqa: BLE001
        return [{"slide": "*", "severity": "error", "rule": "structure", "message": f"{type(e).__name__}: {e}", "via": "static"}], None, "static"
    did_render = False
    note = ""
    if mode != "static":
        browser = find_browser()
        if browser:
            try:
                did_render = render_checks(deck_dir, r, findings, browser)
            except Exception as e:  # noqa: BLE001
                note = f"rendered checks failed: {e}"
        elif mode == "render":
            findings.append({"slide": "*", "severity": "error", "rule": "no-browser", "message": "no Chrome or Chromium found; set STUDIO_CHROME to its path", "via": "render"})
        else:
            note = "rendered checks skipped: no Chrome or Chromium found (set STUDIO_CHROME)"
    static_checks(deck_dir, r, findings, inline_scale=not did_render)
    seen = {(f["slide"], f["message"].split("assets/")[-1].split(" ")[0]) for f in findings if f["rule"] == "missing-asset"}
    findings[:] = [f for f in findings if not (f["rule"] == "broken-image" and (f["slide"], f["message"].split("assets/")[-1]) in seen)]
    return findings, r, ("static + rendered" if did_render else "static") + (f" ({note})" if note else "")


def report(findings, r, how, as_json=False):
    order = {"cover": 1, "*": 0}
    if r:
        order.update({p["id"]: p["page"] for p in r.slides})
    findings.sort(key=lambda f: (order.get(f["slide"], 999), SEV[f["severity"]], f["rule"]))
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEV}
    if as_json:
        return json.dumps({"checks": how, "counts": counts, "findings": findings}, indent=1, ensure_ascii=False)
    lines = [f"studio check: {how}"]
    last = None
    for f in findings:
        if f["slide"] != last:
            last = f["slide"]
            pg = order.get(last)
            lines.append("")
            lines.append("deck-wide" if last == "*" else f"page {pg}  {last}")
        tag = {"error": "ERROR", "warn": "warn ", "info": "info "}[f["severity"]]
        lines.append(f"  {tag}  [{f['rule']}] {f['message']}")
    lines.append("")
    lines.append(f"{counts['error']} error(s), {counts['warn']} warning(s), {counts['info']} note(s)")
    return "\n".join(lines)
