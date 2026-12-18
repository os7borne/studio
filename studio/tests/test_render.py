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


# the deck viewer on a phone: one row bar that fits, a slide list, and comments as a bottom sheet (no editing)
import time as _t
from studio import workspace as _WS, build as _B
_w2 = tempfile.mkdtemp(); _WS.init(_w2)
_page = open(os.path.join(_w2, "decks", "quarterly-review", "deck.html"), "rb").read()
_srv = RN._serve(_page); _port = _srv.server_address[1]
_prof = tempfile.mkdtemp(prefix="studio-render-")
_ch = RN.Chrome(RN.browser(), _prof, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
_ch.allow = (f"http://127.0.0.1:{_port}/",)
try:
    def _open(w, h, hash_="#3"):
        pg = RN.Page(_ch, w, h, 1, _t.time() + 90)
        pg.send("Emulation.setTouchEmulationEnabled", {"enabled": True})
        pg.send("Emulation.setEmulatedMedia", {"features": [{"name": "pointer", "value": "coarse"}]})
        pg.send("Page.navigate", {"url": f"http://127.0.0.1:{_port}/page.html{hash_}"}); _t.sleep(2.5)
        return pg
    ph = _open(390, 844)
    m = json.loads(ph.eval("(()=>{const r=document.querySelector('.pbar').getBoundingClientRect();return JSON.stringify({l:r.left,r:r.right,h:r.height,trk:getComputedStyle(document.querySelector('.pbar .trk')).display,cm:getComputedStyle(document.querySelector('.pbar [data-p=\"cmt\"]')).display,tb:getComputedStyle(document.querySelector('.edtb')).display})})()"))
    check("on a 390px phone the bar fits the screen in one row", m["l"] >= 0 and m["r"] <= 390 and m["h"] == 52 and m["trk"] == "none" and m["cm"] != "none")
    check("the edit toolbar is not available on a phone", m["tb"] == "none")
    ph.eval("document.querySelector('.pbar .cur').click()"); _t.sleep(.3)
    check("the counter opens a slide list with every slide, the current one marked", ph.eval("document.querySelectorAll('.pms .pmr').length") == 5 and ph.eval("document.querySelector('.pms .pmr.cur').dataset.k") == "2")
    ph.eval("document.querySelector('.pms [data-k=\"3\"]').click()"); _t.sleep(.3)
    check("a row in the slide list jumps to that slide", ph.eval("location.hash") == "#4" and ph.eval("getComputedStyle(document.querySelector('.pms')).display") == "none")
    ph.eval("document.querySelector('.pbar [data-p=\"cmt\"]').click()"); _t.sleep(.3)
    check("comment mode shows a Done button and the tap hint", ph.eval("document.querySelector('.pbar [data-p=\"cmt\"]').classList.contains('on')") and ph.eval("getComputedStyle(document.querySelector('.pchint')).display") == "block")
    ph.eval("(()=>{const sl=document.querySelector('.slide.on').getBoundingClientRect(),x=sl.left+sl.width*.6,y=sl.top+sl.height*.5;document.elementFromPoint(x,y).dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:x,clientY:y}))})()"); _t.sleep(.4)
    sh = json.loads(ph.eval("(()=>{const p=document.querySelector('.cmpop');if(!p)return JSON.stringify({});const r=p.getBoundingClientRect();return JSON.stringify({l:r.left,r:r.right,b:r.bottom,chips:p.querySelectorAll('.chips button').length})})()"))
    check("tapping the slide opens a bottom sheet with the five kinds of change", sh.get("l") == 0 and sh.get("r") == 390 and sh.get("b") == 844 and sh.get("chips") == 5)
    ph.eval("document.querySelector('.cmpop .chips button:nth-child(4)').click();document.querySelector('.cmpop textarea').value='Show monthly figures';document.querySelector('.cmpop .pri').click()"); _t.sleep(.3)
    saved = json.loads(ph.eval("JSON.stringify(COMMENTS.map(c=>[c.text,c.type]))"))
    check("the comment saves with the chosen kind", saved == [["Show monthly figures", "Redesign this page"]] and ph.eval("document.querySelectorAll('.cpin').length") == 1)
    dk = _open(1440, 900)
    d = json.loads(dk.eval("(()=>{const r=document.querySelector('.pbar').getBoundingClientRect();return JSON.stringify({w:Math.round(r.width),trk:getComputedStyle(document.querySelector('.pbar .trk')).display,mo:getComputedStyle(document.querySelector('.pbar .mo')).display})})()"))
    check("on a desktop screen the bar keeps its track and has no phone buttons", d["trk"] != "none" and d["mo"] == "none" and d["w"] > 500)
finally:
    _ch.close(); _srv.shutdown()
    import shutil as _sh; _sh.rmtree(_prof, ignore_errors=True)


# docs and sheets share the phone bar: it fits, the counter opens Contents or Tabs, and a comment saves from a bottom sheet
def _phone_item(kind, name, flow):
    _p = os.path.join(_w2, "decks", name, kind + ".html")
    s2 = RN._serve(open(_p, "rb").read()); pt = s2.server_address[1]
    pr = tempfile.mkdtemp(prefix="studio-render-")
    c2 = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); c2.allow = (f"http://127.0.0.1:{pt}/",)
    try:
        pg = RN.Page(c2, 390, 844, 1, _t.time() + 90)
        pg.send("Emulation.setTouchEmulationEnabled", {"enabled": True})
        pg.send("Emulation.setEmulatedMedia", {"features": [{"name": "pointer", "value": "coarse"}]})
        pg.send("Page.navigate", {"url": f"http://127.0.0.1:{pt}/page.html"}); _t.sleep(3)
        return flow(pg)
    finally:
        c2.close(); s2.shutdown(); import shutil as _sh2; _sh2.rmtree(pr, ignore_errors=True)
def _flow(pick_js):
    def f(pg):
        m = json.loads(pg.eval("(()=>{const r=document.querySelector('.pbar').getBoundingClientRect();return JSON.stringify({l:r.left,r:r.right,h:r.height,trk:getComputedStyle(document.querySelector('.pbar .trk')).display})})()"))
        pg.eval("document.querySelector('.pbar .cur').click()"); _t.sleep(.3)
        rows = pg.eval("document.querySelectorAll('.pms .pmr').length")
        pg.eval("document.querySelector('.pmsx').click()"); _t.sleep(.2)
        pg.eval("document.querySelector('.pbar [data-p=\"cmt\"]').click()"); _t.sleep(.2)
        pg.eval(pick_js); _t.sleep(.4)
        chips = pg.eval("document.querySelectorAll('.cmpop .chips button').length")
        return m, rows, chips
    return f
m, rows, chips = _phone_item("doc", "product-memo", _flow("(()=>{const b=document.querySelector('.blk[data-type=\"paragraph\"]'),r=b.getBoundingClientRect();b.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:r.left+20,clientY:r.top+10}))})()"))
check("a doc on a phone: the bar fits in one row", m["l"] >= 0 and m["r"] <= 390 and m["h"] == 52 and m["trk"] == "none")
check("a doc on a phone: the counter opens Contents, and a block opens the comment sheet", rows >= 3 and chips == 5)
m, rows, chips = _phone_item("sheet", "runway-model", _flow("(()=>{const td=document.querySelector('#gr td:nth-child(3)');td.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}));td.dispatchEvent(new MouseEvent('click',{bubbles:true}))})()"))
check("a sheet on a phone: the bar fits in one row", m["l"] >= 0 and m["r"] <= 390 and m["h"] == 52 and m["trk"] == "none")
check("a sheet on a phone: the counter lists the tabs, and a cell opens the comment sheet", rows == 2 and chips == 5)


# Export shows only for people signed in to the library (a page served at /<name>/...), on every kind and every screen size
def _has_export(kind, name, path, w=1440, h=900):
    class _Any(RN._One):                      # test only: serve the page at any path, so it can pretend to live at /<name>/<kind>.html
        def do_GET(self):
            self.path = "/page.html"; super().do_GET()
    s3 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("H", (_Any,), {"page": open(os.path.join(_w2, "decks", name, kind + ".html"), "rb").read()}))
    threading.Thread(target=s3.serve_forever, daemon=True).start(); pt = s3.server_address[1]
    pr = tempfile.mkdtemp(prefix="studio-render-")
    c3 = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); c3.allow = (f"http://127.0.0.1:{pt}/",)
    try:
        pg = RN.Page(c3, w, h, 1, _t.time() + 90)
        pg.send("Page.navigate", {"url": f"http://127.0.0.1:{pt}{path}"}); _t.sleep(3)
        return bool(pg.eval("!!document.querySelector('.pbar [data-p=\"ex\"]')"))
    finally:
        c3.close(); s3.shutdown(); import shutil as _sh3; _sh3.rmtree(pr, ignore_errors=True)
for _k, _nm in (("deck", "quarterly-review"), ("doc", "product-memo"), ("sheet", "runway-model")):
    check(f"a {_k} opened outside the library has no Export button", not _has_export(_k, _nm, "/page.html"))
    check(f"a {_k} opened from the library has an Export button, on desktop and on a phone", _has_export(_k, _nm, f"/{_nm}/{_k}.html") and _has_export(_k, _nm, f"/{_nm}/{_k}.html", 390, 844))


# the library page on a phone: search and view toggle share one row, filters scroll in one row, nothing overflows sideways
from studio import library as _L
_s4 = RN._serve(_L.page_html().encode("utf-8")); _pt4 = _s4.server_address[1]
_pr4 = tempfile.mkdtemp(prefix="studio-render-")
_c4 = RN.Chrome(RN.browser(), _pr4, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); _c4.allow = (f"http://127.0.0.1:{_pt4}/",)
try:
    _pg4 = RN.Page(_c4, 390, 844, 1, _t.time() + 90)
    _pg4.send("Page.navigate", {"url": f"http://127.0.0.1:{_pt4}/page.html"}); _t.sleep(2)
    _m4 = json.loads(_pg4.eval("(()=>{const b=document.querySelector('.bar').getBoundingClientRect(),q=document.querySelector('#q').getBoundingClientRect(),v=document.querySelector('#vt').getBoundingClientRect();return JSON.stringify({bar:b.height,sameRow:v.top<q.bottom&&q.top<v.bottom,sw:document.documentElement.scrollWidth})})()"))
finally:
    _c4.close(); _s4.shutdown(); import shutil as _sh4; _sh4.rmtree(_pr4, ignore_errors=True)
check("the library on a phone keeps its search and filters in two short rows", _m4["bar"] <= 120 and _m4["sameRow"] and _m4["sw"] <= 390)


# sheets: typing a formula and clicking or dragging cells writes the references; the colour buttons open a titled palette
_sp = os.path.join(_w2, "decks", "runway-model", "sheet.html")
class _AnySheet(RN._One):
    def do_GET(self):
        self.path = "/page.html"; super().do_GET()
_s5 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("H", (_AnySheet,), {"page": open(_sp, "rb").read()}))
threading.Thread(target=_s5.serve_forever, daemon=True).start(); _pt5 = _s5.server_address[1]
_pr5 = tempfile.mkdtemp(prefix="studio-render-")
_c5 = RN.Chrome(RN.browser(), _pr5, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); _c5.allow = (f"http://127.0.0.1:{_pt5}/",)
try:
    _pg5 = RN.Page(_c5, 1440, 900, 1, _t.time() + 90)
    _pg5.send("Page.navigate", {"url": f"http://127.0.0.1:{_pt5}/lib/sheet.html"}); _t.sleep(3)
    _pg5.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))"); _t.sleep(.5)
    _M = "(r,c,t)=>{const td=document.querySelector('td[data-r=\"'+r+'\"][data-c=\"'+c+'\"]');td.dispatchEvent(new MouseEvent(t,{bubbles:true,cancelable:true}));}"
    _pg5.eval("(()=>{const td=document.querySelector('td[data-r=\"12\"][data-c=\"2\"]');td.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}));td.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));const e=document.querySelector('#ed');e.value='=SUM(';e.setSelectionRange(5,5);e.dispatchEvent(new Event('input',{bubbles:true}))})()")
    _a = _pg5.eval(f"(()=>{{const m={_M};m(2,2,'mousedown');m(2,2,'mouseup');return document.querySelector('#ed').value}})()")
    _b = _pg5.eval(f"(()=>{{const m={_M};m(2,2,'mousedown');m(5,2,'mouseover');m(5,2,'mouseup');window.dispatchEvent(new MouseEvent('mouseup'));return document.querySelector('#ed').value}})()")
    _open = _pg5.eval("document.querySelector('#ed').style.display!=='none'")
    _pal = json.loads(_pg5.eval("(()=>{document.querySelector('#bgc').click();const a=document.querySelector('.clrpop .cph').textContent,n=document.querySelectorAll('.clrpop .cps').length;document.querySelector('#tcc').click();return JSON.stringify({a:a,n:n,b:document.querySelector('.clrpop .cph').textContent,one:document.querySelectorAll('.clrpop').length})})()"))
finally:
    _c5.close(); _s5.shutdown(); import shutil as _sh5; _sh5.rmtree(_pr5, ignore_errors=True)
check("a formula being typed takes cell references from a click and a drag, and stays open", _a == "=SUM(B2" and _b == "=SUM(B2:B5" and _open)
check("the fill and text colour buttons open differently titled palettes, one at a time", _pal["a"] == "Fill colour" and _pal["b"] == "Text colour" and _pal["n"] >= 60 and _pal["one"] == 1)


# sheets: a frozen row keeps its row number while the rows below scroll, and the toolbar's Freeze control saves the change (real server)
from studio import serve as _SV
_s6 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _SV.make_handler(os.path.join(_w2, "decks"), library=True, quiet=True))
threading.Thread(target=_s6.serve_forever, daemon=True).start(); _pt6 = _s6.server_address[1]
_pr6 = tempfile.mkdtemp(prefix="studio-render-")
_c6 = RN.Chrome(RN.browser(), _pr6, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); _c6.allow = (f"http://127.0.0.1:{_pt6}/",)
_FZ = os.path.join(_w2, "decks", "runway-model", "sheet.json")
try:
    _pg6 = RN.Page(_c6, 1440, 900, 1, _t.time() + 90)
    _pg6.send("Page.navigate", {"url": f"http://127.0.0.1:{_pt6}/runway-model/sheet.html"}); _t.sleep(3.5)
    _pg6.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))"); _t.sleep(.5)
    _fr = int(_pg6.eval("document.querySelectorAll('#gr td.fzr').length>0?1:0"))
    _top = _pg6.eval("(()=>{const g=document.querySelector('#gr');g.scrollTop=400;const r=g.getBoundingClientRect(),th=document.elementFromPoint(r.left+20,r.top+24+12);return th.tagName+':'+th.textContent.trim()})()")
    _opts = json.loads(_pg6.eval("JSON.stringify([...document.querySelector('#fz').options].map(o=>o.value))"))
    _pg6.eval("(()=>{const z=document.querySelector('#fz');z.value='3,0';z.dispatchEvent(new Event('change',{bubbles:true}))})()"); _t.sleep(1.5)
    _rows3 = int(_pg6.eval("new Set([...document.querySelectorAll('#gr td.fzr')].map(t=>t.dataset.r)).size"))
    _lab = _pg6.eval("document.querySelector('#fz').options[document.querySelector('#fz').selectedIndex].text")
    _saved = json.load(open(_FZ))["tabs"][0]["freeze"]
    _pg6.eval("document.querySelector('#undo').click()"); _t.sleep(1.5)
    _back = json.load(open(_FZ))["tabs"][0]["freeze"]; _rows1 = int(_pg6.eval("new Set([...document.querySelectorAll('#gr td.fzr')].map(t=>t.dataset.r)).size"))
finally:
    _c6.close(); _s6.shutdown(); import shutil as _sh6; _sh6.rmtree(_pr6, ignore_errors=True)
check("a frozen row keeps its row number on top while the rows below scroll under it", _fr == 1 and _top == "TH:1")
check("the Freeze control offers presets, saves the change and redraws the grid", "0,0" in _opts and "1,0" in _opts and _saved["rows"] == 3 and _rows3 == 3 and _lab == "Freeze: 3 rows")
check("undo puts the frozen rows back, in the file and on screen", _back["rows"] == 1 and _rows1 == 1)

# the library card for a deck shows a real picture of its cover, kept next to the deck
import struct as _st
_deck_dir = os.path.join(_w2, "decks", "quarterly-review")
_png = RN.cover(_deck_dir)
_wh = _st.unpack(">II", _png[16:24])
check("a deck's cover is drawn as a 720 by 405 picture that is not blank", _png[:8] == b"\x89PNG\r\n\x1a\n" and _wh == (720, 405) and len(_png) > 8000)
_item = _L.scan(os.path.join(_w2, "decks"))["items"]
_dk = [i for i in _item if i["id"] == "quarterly-review"][0]
check("the library lists the cover file for every deck and keeps it beside the deck", _dk["thumb"] == "quarterly-review/thumb-cover-v2.png" and os.path.getsize(os.path.join(_deck_dir, "thumb-cover-v2.png")) > 8000)


# decks in edit mode: a left column of live slide thumbnails (click to go, toggle with the Slides button, gone in view mode)
_dp = os.path.join(_w2, "decks", "quarterly-review", "deck.html")
_s6 = RN._serve(open(_dp, "rb").read()); _pt6 = _s6.server_address[1]
_pr6 = tempfile.mkdtemp(prefix="studio-render-")
_c6 = RN.Chrome(RN.browser(), _pr6, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); _c6.allow = (f"http://127.0.0.1:{_pt6}/",)
try:
    _pg6 = RN.Page(_c6, 1440, 900, 1, _t.time() + 90)
    _pg6.send("Page.navigate", {"url": f"http://127.0.0.1:{_pt6}/page.html?mode=edit#1"}); _t.sleep(3)
    _r1 = json.loads(_pg6.eval("JSON.stringify({shown:getComputedStyle(document.querySelector('.rail')).display,items:document.querySelectorAll('.rit').length,slides:document.querySelectorAll('#stage .slide').length,filled:document.querySelectorAll('.rt .slide').length,left:parseFloat(document.getElementById('stage').style.left)})"))
    _pg6.eval("document.querySelector('.rit[data-k=\"2\"]').click()"); _t.sleep(.6)
    _r2 = _pg6.eval("[...document.querySelectorAll('#stage .slide')].findIndex(x=>x.classList.contains('on'))")
    _pg6.eval("document.getElementById('slbtn').click()"); _t.sleep(.3)
    _r3 = _pg6.eval("getComputedStyle(document.querySelector('.rail')).display")
    _pg6.eval("document.getElementById('slbtn').click()"); _pg6.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))"); _t.sleep(.3)
    _r4 = _pg6.eval("getComputedStyle(document.querySelector('.rail')).display")
finally:
    _c6.close(); _s6.shutdown(); import shutil as _sh6; _sh6.rmtree(_pr6, ignore_errors=True)
check("edit mode shows a thumbnail of every slide in a left column and moves the slide over", _r1["shown"] == "flex" and _r1["items"] == _r1["slides"] and _r1["filled"] == _r1["items"] and _r1["left"] > 208)
check("clicking a thumbnail goes to that slide; the Slides button hides the column; view mode removes it", _r2 == 2 and _r3 == "none" and _r4 == "none")


# docs and sheets get a real picture too: the first page, the first tab
_dm = os.path.join(_w2, "decks", "product-memo"); _sm = os.path.join(_w2, "decks", "runway-model")
_pd, _ps = RN.cover(_dm), RN.cover(_sm)
check("a doc's first page and a sheet's first tab are drawn as pictures that are not blank", all(x[:8] == b"\x89PNG\r\n\x1a\n" and len(x) > 8000 for x in (_pd, _ps)))
_its = {i["id"]: i for i in _L.scan(os.path.join(_w2, "decks"))["items"]}
check("the library lists a cover picture for a doc and a sheet", _its["product-memo"]["thumb"] == "product-memo/thumb-cover-v2.png" and _its["runway-model"]["thumb"] == "runway-model/thumb-cover-v2.png")


# library cards: the footer buttons never clip, whatever the card width (labels when there is room, icons with counts when not)
class _Lib(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] == "/api/library":
            d = _L.scan(os.path.join(_w2, "decks")); d["me"] = {}; d["templates"] = []
            body, ct = json.dumps(d).encode("utf-8"), "application/json"
        else:
            body, ct = _L.page_html().encode("utf-8"), "text/html; charset=utf-8"
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
_s7 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Lib)
threading.Thread(target=_s7.serve_forever, daemon=True).start(); _pt7 = _s7.server_address[1]
_pr7 = tempfile.mkdtemp(prefix="studio-render-")
_c7 = RN.Chrome(RN.browser(), _pr7, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1"); _c7.allow = (f"http://127.0.0.1:{_pt7}/",)
_JS7 = "(()=>{const r=[...document.querySelectorAll('.tile')].map(t=>{const q=t.querySelector('.qa').getBoundingClientRect(),bs=[...t.querySelectorAll('.qa .ghost')];return {n:bs.length,clip:bs.some(b=>{const x=b.getBoundingClientRect();return x.right>q.right+1||b.scrollWidth>b.clientWidth+1})}});return JSON.stringify(r)})()"
_res7 = {}
try:
    for _w in (1100, 1300, 1800, 2400, 390):
        _pg7 = RN.Page(_c7, _w, 900, 1, _t.time() + 90)
        _pg7.send("Page.navigate", {"url": f"http://127.0.0.1:{_pt7}/"}); _t.sleep(2.5)
        _res7[_w] = json.loads(_pg7.eval(_JS7))
finally:
    _c7.close(); _s7.shutdown(); import shutil as _sh7; _sh7.rmtree(_pr7, ignore_errors=True)
check("no library card footer button is clipped at any width", all(len(v) >= 3 and not any(x["clip"] for x in v) and all(x["n"] >= 2 for x in v) for v in _res7.values()))

# temp profiles are cleaned up
left = [d for d in os.listdir(tempfile.gettempdir()) if d.startswith("studio-render-")]
check("no browser profile is left behind", left == [])
print(f"all passed ({n})")
