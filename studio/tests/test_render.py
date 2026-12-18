"""PDF and PNG export: drawn by a real browser. Skips (and says so) when no Chrome or Chromium is found."""
import json, os, sys, tempfile, threading, http.server, zipfile
from studio import docs, render as RN, exporter as EX

n = 0
def check(name, cond):
    global n
    assert cond, "FAIL " + name
    n += 1
    print("PASS", name)

if not RN.available():
    print("SKIP no Chrome or Chromium found (set STUDIO_CHROME)")
    sys.exit(0)

items = tempfile.mkdtemp()
f = docs.scaffold("memo", "Memo", items)
sp = json.load(open(os.path.join(f, "doc.json")))
sp["blocks"] = [{"type": "heading", "level": 1, "html": "Hello"}, {"type": "paragraph", "html": "World"}]
json.dump(sp, open(os.path.join(f, "doc.json"), "w"))
r = EX.export(f, "pdf")
check("a doc becomes a PDF", r.data[:5] == b"%PDF-" and r.filename == "memo.pdf" and r.content_type == "application/pdf")
import re
check("the PDF is A4", re.search(rb"/MediaBox\s*\[\s*0\s+0\s+(59[45]|595)[.\d]*\s+(84[12])", r.data) is not None)
r = EX.export(f, "png")
check("a one-page doc becomes one PNG image", r.data[:8] == b"\x89PNG\r\n\x1a\n" and r.filename == "memo.png")

# a page that tries to reach the outside never gets a request through
hits = []
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        hits.append(s.path); s.send_response(200); s.send_header("Content-Length", "0"); s.end_headers()
    def log_message(s, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
sp["blocks"] = [{"type": "html", "html": f'<img src="http://127.0.0.1:{port}/a"><img src="http://localhost:{port}/b"><script>fetch("http://127.0.0.1:{port}/c");new Image().src="http://localhost:{port}/d"</script><p>x</p>'}]
json.dump(sp, open(os.path.join(f, "doc.json"), "w"))
EX.export(f, "pdf")
srv.shutdown()
check("a page cannot make the browser reach the network (img, fetch, beacon)", hits == [])

# no browser: a clear error, not a crash
old = os.environ.get("STUDIO_CHROME"); os.environ["STUDIO_CHROME"] = "/nonexistent"
saved = RN.browser; RN.browser = lambda: None
try:
    EX.export(f, "pdf"); check("no browser is reported", False)
except EX.ExportError as e:
    check("no browser is reported clearly", "Chrome" in str(e))
RN.browser = saved
if old is None: os.environ.pop("STUDIO_CHROME")
else: os.environ["STUDIO_CHROME"] = old


# a sheet draws every tab, each with only its data
from studio import sheet as SH
import io as _io
sf = SH.scaffold("books", "Books", items)
spx = SH.load(sf)
SH.set_cells(spx, "Sheet1", {"A1": {"v": "Alpha"}, "B2": {"v": 5}})
SH.add_tab(spx, "Second")
SH.set_cells(spx, "Second", {"A1": {"v": "Beta"}})
SH.save(sf, spx) if hasattr(SH, "save") else json.dump(spx, open(os.path.join(sf, "sheet.json"), "w"))
r = EX.export(sf, "pdf")
pages = len(re.findall(rb"/Type\s*/Page[^s]", r.data))
check("a sheet's PDF has a page per tab, not the first tab only", pages == 2 and any("2 tabs" in x for x in r.notes))
r = EX.export(sf, "png")
zi = zipfile.ZipFile(_io.BytesIO(r.data))
check("a sheet's PNG is a zip with one image per tab", r.content_type == "application/zip" and len(zi.namelist()) == 2 and all(zi.read(x)[:4] == b"\x89PNG" for x in zi.namelist()))


# studio init ships one fictional sample each of a deck, a doc and a sheet, built and with no personal names
import tempfile as _tf
from studio import workspace as WS
_w = _tf.mkdtemp()
WS.init(_w)
_ok = all(os.path.isfile(os.path.join(_w, "decks", n, f)) for n, f in (("quarterly-review", "deck.html"), ("product-memo", "doc.html"), ("runway-model", "sheet.html")))
check("init creates a built sample deck, doc and sheet", _ok)
_txt = "".join(open(os.path.join(dp, f), errors="ignore").read().lower() for dp, _, fs in os.walk(os.path.join(os.path.dirname(WS.__file__), "examples")) for f in fs if f.endswith(".json"))
_private = ("bill" + "ions", "osborne")   # the private deck and its owner must not appear in shipped samples
check("the shipped samples name no private deck or person", not any(w in _txt for w in _private))
check("no private theme ships in the package", not any(n.startswith("bill") for n in os.listdir(os.path.join(os.path.dirname(WS.__file__), "themes"))))

# temp profiles are cleaned up
left = [d for d in os.listdir(tempfile.gettempdir()) if d.startswith("studio-render-")]
check("no browser profile is left behind", left == [])
print(f"all passed ({n})")
