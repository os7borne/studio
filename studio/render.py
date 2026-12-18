"""PDF and PNG exports, drawn by a headless Chrome or Chromium so they match what the browser shows.

    available()            -> True when a browser is found (STUDIO_CHROME, or the usual places)
    render(folder, fmt)    -> exporter.Result for fmt "pdf" or "png"

How it stays safe on a shared server (the page being drawn is the item's own self-contained HTML export, which an editor can fill with raw HTML):
  - the browser only sees one page, served from a throwaway server on 127.0.0.1 that holds that one file, never a folder or the library;
  - every outside address is refused (host rules) except Google Fonts for the typefaces, so a page cannot reach the network around the server;
  - it runs with a new empty profile that is deleted afterwards, one render at a time, with a hard time limit and page limits;
  - Chrome's own sandbox stays on unless the operator sets STUDIO_CHROME_NO_SANDBOX=1 (needed in a container or where the host blocks it).
Control is over Chrome's DevTools pipe (--remote-debugging-pipe), so no network port is opened for it and nothing outside the standard library is needed.
"""
import base64
import http.server
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

from . import exporter as EX

LOCK = threading.Lock()
LOCK_WAIT = 150           # seconds to wait for another render to finish
TOTAL_LIMIT = 170         # seconds for one render
MAX_PAGES = {"doc": 150, "deck": 250, "sheet": 40}
ALLOWED_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com")


class RenderError(EX.ExportError):
    pass


def browser():
    from . import check
    return check.find_browser()


def available():
    return bool(browser())


# ------------------------------------------------------------------ a minimal DevTools client over Chrome's pipe
class Chrome:
    def __init__(self, exe, profile, no_sandbox):
        cmd_r, cmd_w = os.pipe()
        evt_r, evt_w = os.pipe()
        hosts = ", ".join(f"EXCLUDE {h}" for h in ("127.0.0.1", "localhost") + ALLOWED_HOSTS + tuple(h for h in os.environ.get("STUDIO_RENDER_ALLOW_HOSTS", "").split(",") if h.strip()))
        args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking",
                "--disable-sync", "--disable-component-update", "--disable-default-apps", "--mute-audio", "--hide-scrollbars", "--disable-dev-shm-usage",
                "--disable-features=Translate,MediaRouter", "--js-flags=--max-old-space-size=384", f"--user-data-dir={profile}",
                f"--host-resolver-rules=MAP * ~NOTFOUND, {hosts}", "--remote-debugging-pipe"]
        if no_sandbox:
            args.append("--no-sandbox")
        # Chrome reads commands from file descriptor 3 and writes answers to 4
        self.proc = subprocess.Popen(["sh", "-c", 'exec "$0" "$@" 3<&%d 4>&%d' % (cmd_r, evt_w), *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, pass_fds=(cmd_r, evt_w), start_new_session=True,
                                     env=dict(os.environ, HOME=profile, XDG_CONFIG_HOME=profile, XDG_CACHE_HOME=profile))  # a service may have no writable home
        os.close(cmd_r)
        os.close(evt_w)
        self.w = os.fdopen(cmd_w, "wb", 0)
        self.r = os.fdopen(evt_r, "rb", 0)
        self.allow = ()          # URL prefixes the page may load; everything else is refused (set by render)
        self.refused = []
        self.cond = threading.Condition()
        self.resp, self.n, self.dead = {}, 0, False
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buf = b""
        try:
            while True:
                chunk = self.r.read(65536)
                if not chunk:
                    break
                buf += chunk
                while b"\0" in buf:
                    raw, buf = buf.split(b"\0", 1)
                    try:
                        m = json.loads(raw)
                    except ValueError:
                        continue
                    if m.get("method") == "Fetch.requestPaused":
                        self._gate(m)
                    elif "id" in m:
                        with self.cond:
                            self.resp[m["id"]] = m
                            self.cond.notify_all()
        except (OSError, ValueError):
            pass
        with self.cond:
            self.dead = True
            self.cond.notify_all()

    def _gate(self, m):
        """Every request the page makes passes here: only the item's own page server, data/blob URLs and the font hosts go through."""
        p = m.get("params", {})
        url = p.get("request", {}).get("url", "")
        ok = url.startswith(("data:", "blob:")) or any(url.startswith(a) for a in self.allow)
        if not ok:
            self.refused.append(url[:80])
        with self.cond:
            self.n += 1
            i = self.n
        msg = {"id": i, "method": "Fetch.continueRequest" if ok else "Fetch.failRequest",
               "params": {"requestId": p.get("requestId")} if ok else {"requestId": p.get("requestId"), "errorReason": "BlockedByClient"}}
        if m.get("sessionId"):
            msg["sessionId"] = m["sessionId"]
        try:
            self.w.write(json.dumps(msg).encode() + b"\0")
        except (OSError, ValueError):
            pass

    def send(self, method, params=None, session=None, timeout=30, deadline=None):
        with self.cond:
            self.n += 1
            i = self.n
        msg = {"id": i, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        try:
            self.w.write(json.dumps(msg).encode() + b"\0")
        except (OSError, ValueError):
            raise RenderError("the browser stopped unexpectedly")
        end = time.time() + timeout
        if deadline:
            end = min(end, deadline)
        with self.cond:
            while i not in self.resp:
                if self.dead:
                    raise RenderError("the browser stopped unexpectedly (it may have run out of memory)")
                left = end - time.time()
                if left <= 0:
                    raise RenderError(f"the browser took too long ({method})")
                self.cond.wait(min(left, 1.0))
            m = self.resp.pop(i)
        if "error" in m:
            raise RenderError(f"the browser refused {method}: {m['error'].get('message', '')}")
        return m.get("result", {})

    def close(self):
        for f in (self.w, self.r):
            try:
                f.close()
            except OSError:
                pass
        try:
            os.killpg(self.proc.pid, 9)
        except (OSError, ProcessLookupError):
            pass
        try:
            self.proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            pass


class Page:
    def __init__(self, chrome, width, height, scale, deadline):
        self.c, self.deadline = chrome, deadline
        t = chrome.send("Target.createTarget", {"url": "about:blank"}, deadline=deadline)["targetId"]
        self.sid = chrome.send("Target.attachToTarget", {"targetId": t, "flatten": True}, deadline=deadline)["sessionId"]
        self.send("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
        self.send("Page.enable")
        self.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})

    def send(self, method, params=None, timeout=30):
        return self.c.send(method, params, session=self.sid, timeout=timeout, deadline=self.deadline)

    def eval(self, expr, wait=False, timeout=30):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": wait}, timeout=timeout)
        if r.get("exceptionDetails"):
            d = r["exceptionDetails"]
            raise RenderError("the page failed while drawing: " + str((d.get("exception") or {}).get("description") or d.get("text"))[:200])
        return (r.get("result") or {}).get("value")

    def wait_for(self, expr, timeout=30, what="the page"):
        end = time.time() + timeout
        while time.time() < end:
            if self.deadline and time.time() > self.deadline:
                break
            if self.eval(expr):
                return
            time.sleep(0.1)
        raise RenderError(f"{what} did not finish loading in time")

    def shot(self, x, y, w, h, scale=1):
        r = self.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True, "clip": {"x": x, "y": y, "width": w, "height": h, "scale": scale}}, timeout=60)
        return base64.b64decode(r["data"])

    def pdf(self, landscape=False):
        p = {"preferCSSPageSize": True, "printBackground": True, "landscape": landscape}
        if landscape:                          # A4 landscape (a doc and a deck set their own page size in CSS)
            p.update(paperWidth=11.69, paperHeight=8.27, marginTop=0.4, marginBottom=0.4, marginLeft=0.4, marginRight=0.4)
        r = self.send("Page.printToPDF", p, timeout=120)
        return base64.b64decode(r["data"])


# ------------------------------------------------------------------ one throwaway server holding one page
class _One(http.server.BaseHTTPRequestHandler):
    page = b""

    def do_GET(self):
        if self.path.split("?")[0] in ("/page.html", "/"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(self.page)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                             "font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: blob:; media-src data: blob:; connect-src 'none'; frame-src data: blob:; form-action 'none'")
            self.end_headers()
            self.wfile.write(self.page)
        else:
            self.send_error(404)

    def log_message(self, *a):
        pass


def _serve(page_bytes):
    handler = type("H", (_One,), {"page": page_bytes})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ------------------------------------------------------------------ what to draw, per kind
READY = "document.readyState==='complete'"
FONTS = "document.fonts&&document.fonts.ready?document.fonts.ready.then(()=>new Promise(r=>setTimeout(r,500))):new Promise(r=>setTimeout(r,500))"
HIDE_BARS = ("(()=>{const s=document.createElement('style');s.textContent='.pbar,.pmenu,.edtb,.xmenu,.nav,#toast,.cmpop,.back{display:none!important}';document.head.appendChild(s);return 1})()")


def _doc(pg, fmt, name, notes):
    pg.wait_for(READY, what="the doc")
    pg.eval("document.documentElement.style.setProperty('--z','1')")
    pg.eval(FONTS, wait=True, timeout=40)
    pg.wait_for("document.querySelectorAll('#pages .sheet').length>0", what="the doc's pages")
    n = pg.eval("document.querySelectorAll('#pages .sheet').length")
    if n > MAX_PAGES["doc"]:
        raise RenderError(f"this doc has {n} pages; PDF and PNG export is limited to {MAX_PAGES['doc']}")
    if fmt == "pdf":
        return [pg.pdf()], n
    pg.eval(HIDE_BARS)
    out = []
    for i in range(n):
        r = pg.eval(f"(()=>{{const s=document.querySelectorAll('#pages .sheet')[{i}],b=s.getBoundingClientRect();return [b.left+scrollX,b.top+scrollY,b.width,b.height]}})()")
        out.append(pg.shot(r[0], r[1], r[2], r[3], 1.5))
    return out, n


def _deck(pg, fmt, name, notes):
    pg.wait_for(READY, what="the deck")
    pg.eval(FONTS, wait=True, timeout=40)
    n = pg.eval("document.querySelectorAll('.slide').length")
    if not n:
        raise RenderError("the deck has no slides to draw")
    if n > MAX_PAGES["deck"]:
        raise RenderError(f"this deck has {n} slides; PDF and PNG export is limited to {MAX_PAGES['deck']}")
    if fmt == "pdf":
        return [pg.pdf()], n
    out = []
    for i in range(1, n + 1):
        pg.eval(f"location.hash='#{i}'")
        pg.wait_for(f"(()=>{{const s=[...document.querySelectorAll('.slide')];return s.findIndex(x=>x.classList.contains('on'))==={i - 1}}})()", timeout=10, what=f"slide {i}")
        pg.eval("new Promise(r=>setTimeout(r,250))", wait=True)
        out.append(pg.shot(0, 0, 1440, 810, 2))
    return out, n


def _sheet(pg, fmt, name, notes):
    pg.wait_for(READY, what="the sheet")
    pg.eval(FONTS, wait=True, timeout=40)
    pg.wait_for("!!document.querySelector('#gr td')", what="the grid")
    n = pg.eval(f"window.__printAll?window.__printAll({'true' if fmt == 'pdf' else 'false'}):0")
    if not n:
        raise RenderError("the sheet could not be laid out for printing")
    if n > MAX_PAGES["sheet"]:
        raise RenderError(f"this sheet has {n} tabs; PDF and PNG export is limited to {MAX_PAGES['sheet']}")
    pg.eval(FONTS, wait=True, timeout=20)
    if fmt == "pdf":
        return [pg.pdf(landscape=True)], n
    out = []
    for i in range(n):
        r = pg.eval(f"(()=>{{const s=document.querySelectorAll('#pa section')[{i}],b=s.getBoundingClientRect();return [b.left+scrollX,b.top+scrollY,Math.min(b.width,4000),Math.min(b.height,6000)]}})()")
        out.append(pg.shot(r[0], r[1], r[2], r[3], 1.5))
    return out, n


DRAW = {"doc": (_doc, (1300, 1800, 1)), "deck": (_deck, (1440, 810, 1)), "sheet": (_sheet, (1300, 900, 1))}


import contextlib


@contextlib.contextmanager
def session(folder, limit=TOTAL_LIMIT, hash_="", extra_notes=None, lock_wait=None):
    """One locked, throwaway browser with the item's page loaded: yields (page, notes, kind). Used by render() and the PowerPoint export."""
    kind = EX.kind_of(folder)
    if kind not in DRAW:
        raise EX.ExportError("not a deck, doc or sheet")
    exe = browser()
    if not exe:
        raise RenderError("this export needs Chrome or Chromium on the server (install one, or set STUDIO_CHROME to its path)")
    page, notes = EX.html_page(folder)
    if not LOCK.acquire(timeout=lock_wait or LOCK_WAIT):
        raise RenderError("another export is being drawn; try again in a minute")
    profile = tempfile.mkdtemp(prefix="studio-render-")
    srv = chrome = None
    no_sandbox = os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"
    try:
        deadline = time.time() + limit
        srv = _serve(page.encode("utf-8"))
        chrome = Chrome(exe, profile, no_sandbox)
        chrome.allow = (f"http://127.0.0.1:{srv.server_address[1]}/", "https://fonts.googleapis.com/", "https://fonts.gstatic.com/") + tuple(
            "https://" + h.strip() + "/" for h in os.environ.get("STUDIO_RENDER_ALLOW_HOSTS", "").split(",") if h.strip())
        w, h, sc = DRAW[kind][1]
        pg = Page(chrome, w, h, sc, deadline)
        pg.send("Page.navigate", {"url": f"http://127.0.0.1:{srv.server_address[1]}/page.html" + ("?thumb" if kind == "deck" else "") + (hash_ or ("#1" if kind == "deck" else ""))}, timeout=40)
        yield pg, notes, kind
    except RenderError as e:
        if chrome and chrome.dead and not no_sandbox:
            raise RenderError(f"{e}. If Chrome cannot start here, set STUDIO_CHROME_NO_SANDBOX=1 (only where this server is already isolated).")
        raise
    finally:
        if chrome:
            chrome.close()
        if srv:
            srv.shutdown()
            srv.server_close()
        shutil.rmtree(profile, ignore_errors=True)
        LOCK.release()


def cover(folder, lock_wait=5):
    """A picture (PNG) of the first slide of a deck, the first page of a doc or the first tab of a sheet, for its card in the library.
    Raises RenderError if it cannot be drawn."""
    with session(folder, limit=45, lock_wait=lock_wait) as (pg, notes, kind):
        pg.wait_for(READY, what="the page")
        if kind == "doc":
            pg.eval("document.documentElement.style.setProperty('--z','1')")
        pg.eval(FONTS, wait=True, timeout=30)
        if kind == "deck":
            pg.wait_for("document.querySelectorAll('.slide').length>0", what="the first slide")
            pg.eval("new Promise(r=>setTimeout(r,300))", wait=True)
            return pg.shot(0, 0, 1440, 810, 0.5)
        if kind == "doc":
            pg.wait_for("document.querySelectorAll('#pages .sheet').length>0", what="the doc's first page")
            pg.eval(HIDE_BARS)
            r = pg.eval("(()=>{const b=document.querySelector('#pages .sheet').getBoundingClientRect();return [b.left+scrollX,b.top+scrollY,b.width,b.height]})()")
            return pg.shot(r[0], r[1], r[2], r[3], 1)
        pg.wait_for("!!document.querySelector('#gr td')", what="the grid")
        pg.eval(HIDE_BARS)
        r = pg.eval("(()=>{const b=document.querySelector('#gr').getBoundingClientRect();return [b.left+scrollX,b.top+scrollY,Math.min(b.width,1100),Math.min(b.height,620)]})()")
        return pg.shot(r[0], r[1], r[2], r[3], 1)


def render(folder, fmt):
    fmt = fmt.lower()
    name = os.path.basename(os.path.abspath(folder))
    with session(folder) as (pg, notes, kind):
        parts, count = DRAW[kind][0](pg, fmt, name, notes)
    notes = [n for n in notes if "web fonts" not in n] + ["fonts: the display typeface loads from Google Fonts; if the server cannot reach it, a similar font is used"]
    if fmt == "pdf":
        notes.append(f"{count} {'page' if kind == 'doc' else 'slide' if kind == 'deck' else 'tab'}{'s' if count != 1 else ''}")
        return EX.Result(parts[0], "application/pdf", name + ".pdf", notes)
    if len(parts) == 1:
        return EX.Result(parts[0], "image/png", name + ".png", notes)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for i, b in enumerate(parts, 1):
            z.writestr(f"{name}-{i:02d}.png", b)
    return EX.Result(buf.getvalue(), "application/zip", name + "-png.zip", notes + [f"{len(parts)} images in the zip"])
