"""Block changes in a doc update the open page in place: no reload, the scroll position stays. Run: python3 -m studio.tests.test_doc_inplace"""
import http.server
import json
import os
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


root = tempfile.mkdtemp(prefix="studio-inplace-")
docs.scaffold("t1", "In place", root)
f = os.path.join(root, "t1")
spec = json.load(open(os.path.join(f, "doc.json")))
spec["blocks"] = [{"id": f"p{i}", "type": "paragraph", "html": f"Paragraph number {i}. " + "Lorem ipsum dolor sit amet. " * 60} for i in range(1, 31)]
json.dump(spec, open(os.path.join(f, "doc.json"), "w"))
docs.build(f)

# the server answer: only changed blocks carry markup
r = docs.apply(f, [{"op": "move", "id": "p3", "after": "p4"}])
check("a move changes order but re-renders nothing", [b["id"] for b in r["spec_blocks"]][2:4] == ["p4", "p3"] and r["html"] == {})
nb = dict(next(b for b in r["spec_blocks"] if b["id"] == "p5"), html="Changed")
r = docs.apply(f, [{"op": "replace", "id": "p5", "block": nb}])
check("a replace returns the markup of that block only", list(r["html"]) == ["p5"] and "Changed" in r["html"]["p5"])
r = docs.apply(f, [{"op": "dup", "id": "p6"}])
check("a duplicate returns the new block's markup", len(r["html"]) == 1 and len(r["spec_blocks"]) == 31)
docs.apply(f, [{"op": "blocks", "blocks": [b for b in json.load(open(os.path.join(f, "doc.json")))["blocks"] if b["id"] != next(iter(r["html"]))]}])

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (f"http://127.0.0.1:{port}/",)
order = lambda: [b["id"] for b in json.load(open(os.path.join(f, "doc.json")))["blocks"]]
try:
    pg = RN.Page(c, 1280, 800, 1, time.time() + 150)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/t1/doc.html"})
    time.sleep(3.5)
    pg.eval("window.__same=1;document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))"); time.sleep(.6)
    pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'e',bubbles:true}))"); time.sleep(.6)
    pg.eval("window.scrollTo(0,document.querySelector('.blk[data-bid=p15]').getBoundingClientRect().top+scrollY-120)"); time.sleep(.4)
    y0 = pg.eval("scrollY")
    check("the page is scrolled down the document", y0 > 1000)
    top0 = pg.eval("document.querySelector('.blk[data-bid=p15]').getBoundingClientRect().top")
    pg.eval("document.querySelector('.blk[data-bid=p15]').classList.add('hot');document.querySelector('.blk[data-bid=p15] .ctl [data-a=down]').click()"); time.sleep(2)
    o = order()
    check("the server moved the block", o.index("p15") == o.index("p16") + 1)
    check("the page did not reload", pg.eval("window.__same") == 1)
    check("the page shows the new order", pg.eval("JSON.stringify([...document.querySelectorAll('#pages .blk[data-bid]')].map(b=>b.dataset.bid))") == json.dumps(o, separators=(",", ":")))
    top1 = pg.eval("document.querySelector('.blk[data-bid=p15]').getBoundingClientRect().top")
    check("the moved block stays where the reader's eye was", abs(top1 - top0) < 3)
    y1 = pg.eval("scrollY")
    pg.eval("document.querySelector('.blk[data-bid=p20] .ctl [data-a=del]') && (window.confirm=()=>true,document.querySelector('.blk[data-bid=p20] .ctl [data-a=del]').click())"); time.sleep(2)
    check("a delete also updates in place", pg.eval("window.__same") == 1 and "p20" not in order() and pg.eval("!document.querySelector('.blk[data-bid=p20]')"))
    check("the scroll position is kept after the delete", abs(pg.eval("scrollY") - y1) < 2 and y1 > 500)
    check("edit mode is still on and new blocks are editable", pg.eval("document.body.classList.contains('editing')") and pg.eval("!!document.querySelector('.blk[data-bid=p15] [contenteditable=true]')"))
    pg.eval("document.querySelector('.blk[data-bid=p10] .ctl [data-a=dup]').click()"); time.sleep(2)
    check("a duplicate adds one block, in place, with its controls", pg.eval("window.__same") == 1 and len(order()) == 30 and pg.eval("document.querySelectorAll('#pages .blk[data-bid] .ctl').length") == 30)
    # switching view <-> edit eases rather than snapping
    key = lambda k: pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true}))" % k)
    bar = lambda: pg.eval("(()=>{const c=getComputedStyle(document.getElementById('tbar'));return [+c.opacity,c.visibility]})()")
    key("m"); time.sleep(.12)
    mid = pg.eval("+getComputedStyle(document.body).paddingTop.replace('px','')")
    time.sleep(.8)
    check("leaving edit mode: the page's top padding eases away and the tool bar is gone", 0 < mid < 62 and pg.eval("getComputedStyle(document.body).paddingTop") == "0px" and bar()[1] == "hidden")
    key("m"); time.sleep(.15)
    o1 = pg.eval("+getComputedStyle(document.getElementById('tbar')).opacity")
    time.sleep(.8)
    check("entering edit mode: the tool bar fades in rather than appearing", 0 <= o1 < 1 and bar() == [1, "visible"])
finally:
    c.close() if hasattr(c, "close") else None
print("all passed (%d)" % ok)
