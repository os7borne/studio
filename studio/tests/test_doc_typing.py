"""Docs typing with real key presses: Enter, Backspace, arrows, lists, tables, paste, pictures, More and Ask agent. Run: python3 -m studio.tests.test_doc_typing"""
import base64
import http.server
import json
import os
import shutil
import tempfile
import threading
import time

from studio import docs, render as RN, serve as SV

ok = 0


def check(name, cond, got=None):
    global ok
    assert cond, f"FAIL {name}: {got}"
    print("PASS", name)
    ok += 1


root = tempfile.mkdtemp(prefix="studio-typing-")
docs.scaffold("t", "Typing", root)
f = os.path.join(root, "t")
START = [{"id": "h", "type": "heading", "level": 2, "html": "Heading"}, {"id": "a", "type": "paragraph", "html": "Hello <b>bold</b> world"}, {"id": "l", "type": "bullets", "items": ["one", "two"]},
         {"id": "t", "type": "table", "columns": ["Item", "Value"], "rows": [["First", 1], ["Second", 2]], "cols": "2fr 1fr", "highlight_row": 1}, {"id": "z", "type": "paragraph", "html": "Last"}]
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
url = f"http://127.0.0.1:{srv.server_address[1]}/"
c.allow = (url,)
CODES = {"Enter": 13, "Backspace": 8, "Tab": 9, "ArrowUp": 38, "ArrowDown": 40, "ArrowLeft": 37, "ArrowRight": 39}


def saved():
    return json.load(open(f + "/doc.json", encoding="utf-8"))["blocks"]


def until(fn, secs=6):
    end = time.time() + secs
    while time.time() < end:
        try:
            if fn():
                return True
        except (ValueError, OSError, KeyError, IndexError):
            pass
        time.sleep(.05)
    return False


def press(k):
    for t in ("keyDown", "keyUp"):
        pg.send("Input.dispatchKeyEvent", {"type": t, "key": k, "code": k, "windowsVirtualKeyCode": CODES[k], **({"text": "\r"} if k == "Enter" and t == "keyDown" else {})})


def typ(s):
    pg.send("Input.insertText", {"text": s})


def caret(sel, end=True, nth=0):
    pg.eval("(()=>{const e=document.querySelectorAll('#pages %s')[%d];e.focus();const r=document.createRange();r.selectNodeContents(e);r.collapse(%s);const s=getSelection();s.removeAllRanges();s.addRange(r);})()" % (sel, nth, "false" if end else "true"))


def fresh(blocks=None):
    if pg.eval("!!document.querySelector('#tbar .svst')"):   # leaving while a save is on its way would (rightly) ask first
        pg.eval("document.activeElement&&document.activeElement.blur()")
        assert until(lambda: pg.eval("document.querySelector('#tbar .svst').textContent") != "Saving…")
    spec = json.load(open(f + "/doc.json", encoding="utf-8"))
    spec["blocks"] = json.loads(json.dumps(blocks or START))
    json.dump(spec, open(f + "/doc.json", "w", encoding="utf-8"))
    docs.build(f)
    pg.send("Page.navigate", {"url": url + "t/doc.html"})
    assert until(lambda: pg.eval("!window.__same&&document.readyState==='complete'&&!!document.querySelector('#pages .blk')"))
    time.sleep(1)
    pg.eval("sessionStorage.clear();window.__same=1;document.body.classList.contains('mode-edit')||document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))")
    pg.eval("document.body.classList.contains('editing')||document.dispatchEvent(new KeyboardEvent('keydown',{key:'e',bubbles:true}))")
    assert until(lambda: pg.eval("!!document.querySelector('#pages [contenteditable=true]')"))


def paste(html=None, text=""):
    pg.eval("(()=>{const d=new DataTransfer();%sd.setData('text/plain',%s);document.activeElement.dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}));})()" % (f"d.setData('text/html',{json.dumps(html)});" if html else "", json.dumps(text)))


A = '[data-bid="a"] [contenteditable]'
shape = lambda: [(b["type"], b.get("html", b.get("items"))) for b in saved()]
try:
    pg = RN.Page(c, 1280, 800, 1, time.time() + 170)
    fresh()
    # typing straight on: every key lands in the right place even though saving happens behind it
    caret(A)
    for w in ("Two", "Three", "Four"):
        press("Enter")
        typ(w)
    pg.eval("document.activeElement.blur()")
    check("Enter starts a new paragraph and typing carries on in it", until(lambda: shape()[1:5] == [("paragraph", "Hello <b>bold</b> world"), ("paragraph", "Two"), ("paragraph", "Three"), ("paragraph", "Four")]), shape())
    check("the page did not reload and shows the saved order", pg.eval("window.__same") == 1 and json.loads(pg.eval("JSON.stringify([...document.querySelectorAll('#pages .blk[data-bid]')].map(b=>b.dataset.bid))")) == [b["id"] for b in saved()])
    caret(A)
    for _ in range(len(" world") + 2):
        press("ArrowLeft")
    press("Enter")
    check("Enter in the middle splits the paragraph and keeps the bold on both sides", until(lambda: shape()[1:3] == [("paragraph", "Hello <b>bo</b>"), ("paragraph", "<b>ld</b> world")]), shape())
    press("Backspace")
    check("Backspace at the start joins it back", until(lambda: len(saved()) == 8 and docs.re.sub("<[^>]+>", "", shape()[1][1]) == "Hello bold world"), shape())
    typ("X")
    pg.eval("document.activeElement.blur()")
    check("and leaves the caret at the join", until(lambda: docs.re.sub("<[^>]+>", "", shape()[1][1]) == "Hello boXld world"), shape())
    pg.eval("document.querySelector('#tbar [data-t=undo]').click()")
    check("Undo takes back the last change", until(lambda: "X" not in str(shape()[1][1])), shape())

    fresh()
    caret('[data-bid="h"] [contenteditable]')
    press("Enter")
    typ("Body")
    pg.eval("document.activeElement.blur()")
    check("Enter after a heading gives a normal paragraph", until(lambda: shape()[:2] == [("heading", "Heading"), ("paragraph", "Body")]), shape())
    caret('[data-bid="h"] [contenteditable]', end=False)
    press("Enter")
    check("Enter at the start of a heading puts an empty line above it", until(lambda: shape()[:2] == [("paragraph", ""), ("heading", "Heading")]), shape())

    fresh()
    caret('[data-bid="l"] li', nth=1)
    press("Enter")
    typ("three")
    press("Enter")
    check("Enter in a list adds a bullet", until(lambda: shape()[2] == ("bullets", ["one", "two", "three"])), shape())
    press("Enter")
    typ("after")
    pg.eval("document.activeElement.blur()")
    check("Enter on an empty bullet leaves the list", until(lambda: shape()[2:4] == [("bullets", ["one", "two", "three"]), ("paragraph", "after")]), shape())
    caret('[data-bid="l"] li', end=False, nth=1)
    press("Backspace")
    check("Backspace joins a bullet to the one above", until(lambda: shape()[2] == ("bullets", ["onetwo", "three"])), shape())
    caret('[data-bid="l"] li', end=False)
    press("Backspace")
    check("Backspace in the first bullet turns it into a paragraph", until(lambda: shape()[2:4] == [("paragraph", "onetwo"), ("bullets", ["three"])]), shape())

    fresh()
    caret(A)
    press("ArrowDown")
    check("Down moves into the next block", pg.eval("document.activeElement.closest('.blk').dataset.bid") == "l")
    press("ArrowUp")
    check("Up moves back", pg.eval("document.activeElement.closest('.blk').dataset.bid") == "a")

    # table
    caret('[data-bid="t"] .tr .c')
    typ("!")
    press("Tab")
    check("Tab goes to the next cell and the text is saved; untouched numbers stay numbers", until(lambda: saved()[3]["rows"] == [["First!", 1], ["Second", 2]]), saved()[3])
    pick = lambda v: pg.eval("(()=>{const s=document.querySelector('#tbar [data-t=table]');s.value='%s';s.dispatchEvent(new Event('change',{bubbles:true}));})()" % v)
    pick("ra")
    check("a row can be added, and the highlighted row moves with its text", until(lambda: saved()[3]["rows"][0] == ["", ""] and saved()[3]["highlight_row"] == 2), saved()[3])
    time.sleep(.3)
    pick("cb")
    check("a column can be added", until(lambda: saved()[3]["columns"] == ["Item", "Value", ""] and saved()[3]["cols"] == "2fr 1fr 1fr" and len(saved()[3]["align"]) == 3), saved()[3])
    time.sleep(.3)
    pick("cd")
    check("a column can be deleted", until(lambda: saved()[3]["columns"] == ["Item", "Value"]), saved()[3])
    time.sleep(.3)
    pick("rd")
    check("a row can be deleted", until(lambda: saved()[3]["rows"] == [["First!", 1], ["Second", 2]] and saved()[3]["highlight_row"] == 1), saved()[3])
    caret('[data-bid="t"] .tr .c', nth=3)
    press("Tab")
    check("Tab in the last cell adds a row", until(lambda: len(saved()[3]["rows"]) == 3), saved()[3])

    # paste
    fresh()
    caret(A)
    paste('<b style="font-weight:normal" id="docs-internal-guid-1"><h1 style="color:red">Big</h1><p><span style="font-family:Arial;font-weight:700">Strong</span> and <a href="https://x.example/">link</a><script>window.__bad=1</script></p><ul><li><p>p1</p></li><li><p>p2</p></li></ul><table><tr><td>A</td><td>B</td></tr><tr><td>1</td><td>2</td></tr></table></b>', "x")
    want = [("heading", "Heading"), ("paragraph", "Hello <b>bold</b> world"), ("heading", "Big"), ("paragraph", '<b>Strong</b> and <a href="https://x.example/">link</a>'), ("bullets", ["p1", "p2"])]
    check("a paste from another app keeps headings, bold, links and lists, without its fonts and colours", until(lambda: shape()[:5] == want), shape())
    check("and its table", saved()[5]["type"] == "table" and saved()[5]["columns"] == ["A", "B"] and saved()[5]["rows"] == [["1", "2"]], saved()[5])
    time.sleep(.4)
    caret('[data-bid="z"] [contenteditable]')
    paste(None, "\nl1\n\nl2 <i>\n")
    check("pasted plain lines become paragraphs, and stay plain", until(lambda: shape()[-2:] == [("paragraph", "Lastl1"), ("paragraph", "l2 &lt;i&gt;")]), shape()[-2:])

    # pictures
    fresh()
    caret(A)
    pg.eval("""(async()=>{const k=document.createElement('canvas');k.width=300;k.height=200;k.getContext('2d').fillRect(0,0,300,200);const b=await new Promise(r=>k.toBlob(r,'image/webp'));
      const d=new DataTransfer();d.items.add(new File([b],'Shot One.webp',{type:'image/webp'}));document.activeElement.dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}));})()""")
    check("a pasted picture is uploaded as a PNG and placed after the block", until(lambda: saved()[2]["type"] == "image" and saved()[2]["src"].startswith("shot-one-") and saved()[2]["src"].endswith(".png")), saved()[2])
    check("and shows on the page", until(lambda: pg.eval("(()=>{const i=document.querySelector('#pages .blk[data-type=image] img');return !!i&&i.naturalWidth===300})()")))
    pg.eval("document.querySelector('#pages .blk[data-type=image] [data-a=size]').click()")
    pg.eval("document.querySelector('.tbpop [data-k=\"250\"]').click()")
    check("its size can be changed", until(lambda: saved()[2]["max_h"] == 250), saved()[2])

    # a save that fails is not lost
    caret('[data-bid="z"] [contenteditable]')
    pg.eval("window.__f=window.fetch;window.fetch=()=>Promise.reject(new Error('offline'))")
    press("Enter")
    typ("offline text")
    press("Enter")
    time.sleep(.4)
    check("a failed save says so", pg.eval("document.querySelector('#tbar .svst').textContent") == "Not saved")
    pg.eval("window.fetch=window.__f")
    typ("back")
    pg.eval("document.activeElement.blur()")
    check("and is sent again with the next change", until(lambda: [x[1] for x in shape()[-3:]] == ["Last", "offline text", "back"]), shape()[-3:])

    # More and Ask agent
    fresh()
    vis = "(()=>{const t=document.getElementById('tbar').getBoundingClientRect();return [...document.querySelectorAll('#tbar>button,#tbar>select')].filter(b=>b.offsetWidth&&b.getBoundingClientRect().right>t.right).length})()"
    check("rarely used tools sit in More, closed", pg.eval("!!document.querySelector('#tbar .mpan [data-t=sup]')&&getComputedStyle(document.querySelector('#tbar .mpan')).display") == "none")
    pg.eval("document.querySelector('#tbar .mbtn').click()")
    check("More opens", pg.eval("getComputedStyle(document.querySelector('#tbar .mpan')).display") == "flex")
    n = pg.eval("document.querySelectorAll('#tbar .mpan [data-t]').length")
    pg.send("Emulation.setDeviceMetricsOverride", {"width": 760, "height": 800, "deviceScaleFactor": 1, "mobile": False})
    check("on a narrow window more tools move there and nothing runs off the bar", until(lambda: pg.eval("document.querySelectorAll('#tbar .mpan [data-t]').length") > n) and pg.eval(vis) == 0)
    pg.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False})
    check("and come back when there is room", until(lambda: pg.eval("document.querySelectorAll('#tbar .mpan [data-t]').length") == n))
    pg.eval("(()=>{const e=document.querySelector('#pages [data-bid=a] b');e.parentNode.focus();const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r);})()")
    pg.eval("document.querySelector('#tbar .ask').click()")
    pg.eval("document.querySelector('.cmpop textarea').value='Make this stronger';document.querySelector('.cmpop [data-a=s]').click()")
    cm = lambda: json.load(open(f + "/comments.json", encoding="utf-8"))
    check("Ask agent leaves an open comment on the block with the selected words", until(lambda: cm()[0]["blockId"] == "a" and cm()[0]["target"]["selection"] == "bold" and cm()[0]["status"] == "open"), cm())
    check("without leaving edit mode", pg.eval("document.body.classList.contains('editing')"))
finally:
    c.close()
    srv.shutdown()
    shutil.rmtree(pr, ignore_errors=True)
    shutil.rmtree(root, ignore_errors=True)
print(f"all passed ({ok})")
