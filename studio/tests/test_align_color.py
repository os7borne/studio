"""Docs and decks: Align and Text colour in the top bar. Run: python3 -m studio.tests.test_align_color"""
import http.server
import io
import json
import os
import shutil
import tempfile
import threading
import time
import urllib.request
import zipfile

from studio import build as B, docs, render as RN, serve as SV

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
lib = tempfile.mkdtemp(prefix="studio-alc-")
shutil.copytree(os.path.join(here, "demo", "library", "demo-memo"), lib + "/memo")
shutil.copytree(os.path.join(here, "demo", "library", "demo-deck"), lib + "/dk")
for f in ("memo/doc.html", "dk/deck.html"):
    if os.path.exists(os.path.join(lib, f)):
        os.remove(os.path.join(lib, f))
docs.build(lib + "/memo")
B.build(lib + "/dk")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(lib, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (f"http://127.0.0.1:{port}/",)
KEY = "document.dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true}))"


def editing(pg):
    pg.eval("document.body.classList.contains('mode-edit')||" + KEY % "m")
    time.sleep(.7)
    pg.eval("document.body.classList.contains('editing')||" + KEY % "e")
    time.sleep(.6)


def select_all_in(pg, sel):
    pg.eval("""(()=>{const p=document.querySelector(%s);p.focus();const r=document.createRange();r.selectNodeContents(p);const s=getSelection();s.removeAllRanges();s.addRange(r);window.__p=p;})()""" % json.dumps(sel))
    time.sleep(.4)


def doc_blocks():
    return json.load(open(lib + "/memo/doc.json"))["blocks"]


def docx_xml():
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(f"http://127.0.0.1:{port}/memo/export.docx", timeout=60).read()))
    return z.read("word/document.xml").decode("utf8")


try:
    pg = RN.Page(c, 1280, 800, 1, time.time() + 240)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/memo/doc.html"})
    time.sleep(3)
    editing(pg)
    check("docs: Text colour and Align are in the bar", pg.eval("!!document.querySelector('#tbar [data-t=tcolor]')&&!!document.querySelector('#tbar select[data-t=align]')"))
    check("docs: both are off until you are in some text", pg.eval("document.querySelector('#tbar select[data-t=align]').disabled&&document.querySelector('#tbar [data-t=tcolor]').classList.contains('dis')"))
    sel = ".blk[data-bid=p-why] [contenteditable][data-f=html]"
    select_all_in(pg, sel)
    check("docs: they switch on with text selected", not pg.eval("document.querySelector('#tbar select[data-t=align]').disabled") and not pg.eval("document.querySelector('#tbar [data-t=tcolor]').classList.contains('dis')"))
    pg.eval("(()=>{const a=document.querySelector('#tbar select[data-t=align]');a.value='center';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(2.5)
    b = next(x for x in doc_blocks() if x["id"] == "p-why")
    check("docs: Centre is saved on the block", b.get("align") == "center")
    check("docs: the page shows the paragraph centred", pg.eval("getComputedStyle(document.querySelector('.blk[data-bid=p-why] p.dp')).textAlign") == "center")
    check("docs: the Word file centres it too", 'w:jc w:val="center"' in docx_xml())
    editing(pg)
    select_all_in(pg, sel)
    pg.eval("document.querySelector('#tbar [data-t=type]').click()")
    time.sleep(.4)
    pg.eval("document.querySelector('.tbpop.tbm [data-k=h3]').click()")
    time.sleep(2.5)
    b = next(x for x in doc_blocks() if x["id"] == "p-why")
    check("docs: turning the block into a heading keeps its alignment", b["type"] == "heading" and b.get("align") == "center")
    editing(pg)
    pg.eval("document.querySelector('#tbar [data-t=undo]').click()")
    time.sleep(2.5)
    check("docs: Undo puts the paragraph back", next(x for x in doc_blocks() if x["id"] == "p-why")["type"] == "paragraph")
    editing(pg)
    select_all_in(pg, sel)
    pg.eval("document.querySelector('#tbar [data-t=tcolor]').click()")
    time.sleep(.4)
    check("docs: Text colour opens the colour chooser", pg.eval("!!document.querySelector('.clrpop')"))
    pg.eval("document.querySelector('.clrpop .cps[data-c]').click()")
    time.sleep(.4)
    html = pg.eval("window.__p.innerHTML")
    check("docs: the selection is wrapped in a span with a hex colour", "color:#" in html.replace(" ", "").lower())
    pg.eval("window.__p.blur()")
    time.sleep(1.6)
    saved = next(x for x in doc_blocks() if x["id"] == "p-why")["html"]
    check("docs: the colour is saved with the text", "color:#" in saved.replace(" ", "").lower())
    check("docs: the Word file carries the colour", "<w:color " in docx_xml())
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/dk/deck.html"})
    time.sleep(3.5)
    pg.eval(KEY % "m")
    time.sleep(.9)
    pg.eval("document.body.classList.contains('editing')||" + KEY % "e")
    time.sleep(.5)
    check("decks: Text colour and Align are in the bar", pg.eval("!!document.querySelector('#tbar [data-t=tcolor]')&&!!document.querySelector('#tbar select[data-t=align]')"))
    select_all_in(pg, ".slide.on [data-ed]")
    pg.eval("(()=>{const a=document.querySelector('#tbar select[data-t=align]');a.value='center';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(.5)
    check("decks: Centre centres the text box's text", "text-align" in pg.eval("window.__p.innerHTML") and "center" in pg.eval("window.__p.innerHTML"))
    check("decks: the change counts as unsaved", pg.eval("document.querySelector('#tbar .svst').textContent") == "● Unsaved changes")
    select_all_in(pg, ".slide.on [data-ed]")
    pg.eval("document.querySelector('#tbar [data-t=tcolor]').click()")
    time.sleep(.4)
    pg.eval("document.querySelectorAll('.clrpop .cps[data-c]')[12].click()")   # not white: the slide text is already white
    time.sleep(.4)
    check("decks: the chosen colour is a hex span", "color:#" in pg.eval("window.__p.innerHTML").replace(" ", "").lower())
finally:
    c.close()
    shutil.rmtree(pr, ignore_errors=True)
    srv.shutdown()
    shutil.rmtree(lib, ignore_errors=True)
print(f"all passed ({ok})")
