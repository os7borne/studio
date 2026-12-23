"""The docs top tool bar: styles, link, lists and block type, saved through the normal edit path. Run: python3 -m studio.tests.test_doc_toolbar"""
import http.server
import json
import os
import shutil
import tempfile
import threading
import time

from studio import docs, render as RN, serve as SV

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


root = tempfile.mkdtemp(prefix="studio-tbar-")
docs.scaffold("t1", "Toolbar test", root)
f = os.path.join(root, "t1")
spec = json.load(open(os.path.join(f, "doc.json")))
spec["blocks"] = [{"id": "p1", "type": "paragraph", "html": "Alpha beta gamma"}, {"id": "p2", "type": "paragraph", "html": "Second line"}]
json.dump(spec, open(os.path.join(f, "doc.json"), "w"))
docs.build(f)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (f"http://127.0.0.1:{port}/",)


def blocks():
    return {b["id"]: b for b in json.load(open(os.path.join(f, "doc.json")))["blocks"]}


def key(pg, k):
    pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true}))" % k)


def click(pg, sel):
    r = json.loads(pg.eval("(()=>{const b=document.querySelector('%s').getBoundingClientRect();return JSON.stringify([b.left+b.width/2,b.top+b.height/2])})()" % sel))
    pg.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": r[0], "y": r[1]})
    for t in ("mousePressed", "mouseReleased"):
        pg.send("Input.dispatchMouseEvent", {"type": t, "x": r[0], "y": r[1], "button": "left", "clickCount": 1})


def select(pg, bid, a=None, b=None):
    """Select characters a..b of a block's first text node, or all of its contents."""
    if a is None:
        js = "r.selectNodeContents(el)"
    else:
        js = "const t=el.firstChild;r.setStart(t,%d);r.setEnd(t,%d)" % (a, b)
    pg.eval("""(()=>{const el=document.querySelector('.blk[data-bid="%s"] [contenteditable="true"]');el.focus();const r=document.createRange();%s;const s=getSelection();s.removeAllRanges();s.addRange(r);})()""" % (bid, js))
    time.sleep(.25)


def cls(pg, t):
    return pg.eval("document.querySelector('#tbar [data-t=\"%s\"]').className" % t)


try:
    pg = RN.Page(c, 1280, 800, 1, time.time() + 150)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/t1/doc.html"})
    time.sleep(3.5)
    check("the tool bar is not shown in view mode", pg.eval("(()=>{const c=getComputedStyle(document.getElementById('tbar'));return c.display==='none'||c.visibility==='hidden'})()"))
    key(pg, "m"); time.sleep(.7)
    check("it appears in edit mode, quiet until you start editing", pg.eval("getComputedStyle(document.getElementById('tbar')).display") == "flex" and "idle" in pg.eval("document.getElementById('tbar').className"))
    key(pg, "e"); time.sleep(.7)
    check("pressing Edit turns the tools on and the hint off", "idle" not in pg.eval("document.getElementById('tbar').className"))
    select(pg, "p1", 0, 5)
    check("Bold, Italic, Underline and Link become usable with text selected", all("dis" not in cls(pg, t) for t in ("bold", "italic", "underline", "link")))
    click(pg, '#tbar [data-t="bold"]'); time.sleep(.3)
    check("Bold wraps the selection and lights up", "<b>Alpha</b>" in pg.eval("document.querySelector('.blk[data-bid=p1] [contenteditable]').innerHTML") and " on" in " " + cls(pg, "bold"))
    check("clicking a tool keeps the text selected and editing", pg.eval("getSelection().toString()") == "Alpha")
    pg.eval("document.querySelector('.blk[data-bid=p1] [contenteditable]').blur()"); time.sleep(1.5)
    check("the bold text is saved into the document", blocks()["p1"]["html"].startswith("<b>Alpha</b>"))
    # reload keeps editing mode (sessionStorage); wait for the page again
    time.sleep(1.0)
    check("the page shows the saved bold text", "<b>Alpha</b>" in pg.eval("document.querySelector('.blk[data-bid=p1]').innerHTML"))
    pg.eval("(()=>{const el=document.querySelector('.blk[data-bid=p1] [contenteditable=\"true\"]');if(!el)return;})()")
    # italic + underline + clear on the second paragraph
    select(pg, "p2", 0, 6)
    click(pg, '#tbar [data-t="italic"]'); click(pg, '#tbar [data-t="underline"]'); time.sleep(.3)
    h = pg.eval("document.querySelector('.blk[data-bid=p2] [contenteditable]').innerHTML")
    check("Italic and Underline add <i> and <u>", "<i>" in h and "<u>" in h)
    select(pg, "p2")
    click(pg, '#tbar [data-t="clear"]'); time.sleep(.3)
    h = pg.eval("document.querySelector('.blk[data-bid=p2] [contenteditable]').innerHTML")
    check("Clear formatting removes them again", "<i>" not in h and "<u>" not in h)
    # link
    select(pg, "p2")
    click(pg, '#tbar [data-t="link"]'); time.sleep(.4)
    check("Link opens a small box for the address", pg.eval("!!document.querySelector('.tbpop.tblink input')"))
    pg.eval("(()=>{const i=document.querySelector('.tbpop.tblink input');i.value='javascript:alert(1)';i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));})()"); time.sleep(.4)
    check("a javascript: link is refused", "javascript:" not in pg.eval("document.querySelector('.blk[data-bid=p2]').innerHTML"))
    pg.eval("(()=>{const i=document.querySelector('.tbpop.tblink input');if(i){i.value='example.com/page';i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));}})()"); time.sleep(.4)
    check("a normal link becomes an <a> with https added", 'href="https://example.com/page"' in pg.eval("document.querySelector('.blk[data-bid=p2]').innerHTML"))
    pg.eval("document.querySelector('.blk[data-bid=p2] [contenteditable]').blur()"); time.sleep(1.5)
    check("the link is saved", "https://example.com/page" in blocks()["p2"]["html"])
    # block type: paragraph -> Heading 2, then -> bulleted list
    time.sleep(1.0)
    select(pg, "p1")
    click(pg, '#tbar [data-t="type"]'); time.sleep(.4)
    check("the block type menu lists the choices", pg.eval("document.querySelectorAll('.tbpop.tbm button').length") == 7)
    click(pg, '.tbpop.tbm [data-k="h2"]'); time.sleep(2.5)
    b = blocks()["p1"]
    check("choosing Heading 2 turns the paragraph into a level 2 heading and keeps its text", b["type"] == "heading" and b["level"] == 2 and "Alpha" in b["html"])
    time.sleep(1.0)
    select(pg, "p2")
    click(pg, '#tbar [data-t="ul"]'); time.sleep(2.5)
    b = blocks()["p2"]
    check("the bulleted list button turns a paragraph into a list", b["type"] == "bullets" and len(b["items"]) == 1)
    css = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "engine", "style.css")).read()
    check("the shared stylesheet shows the bar only on wide screens and hides it when printing", "@media (min-width:701px){body.mode-edit.tbon #tbar{display:flex}" in css and "@media print{#tbar" in css)
finally:
    c.close()
    shutil.rmtree(pr, ignore_errors=True)
    srv.shutdown()
print(f"all passed ({ok})")
