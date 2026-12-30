"""Decks: autosave, adding text boxes and pictures, replacing a picture, and all of it in copies, undo and exports. Run: python3 -m studio.tests.test_deck_edit"""
import base64
import http.server
import io
import json
import os
import shutil
import struct
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib

from studio import exporter as EX, render as RN, scaffold, serve as SV, uploads

ok = 0


def check(name, cond, got=None):
    global ok
    assert cond, f"FAIL {name}: {got}"
    print("PASS", name)
    ok += 1


def png(w, h, rgb):
    row = b"\0" + bytes(rgb) * w
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(row * h)) + ch(b"IEND", b"")


root = tempfile.mkdtemp(prefix="studio-deckedit-")
scaffold.scaffold("d1", "Editing", ["Context", "Approach"], root=root)
f = os.path.join(root, "d1")
red, blue = uploads.save_image(f, "red.png", png(300, 200, (200, 30, 30))), uploads.save_image(f, "blue.png", png(300, 200, (30, 30, 200)))
# a slide with a picture of its own, to replace
spec = json.load(open(f + "/deck.json"))
spec["slides"][1]["layout"], spec["slides"][1]["props"] = "blocks", {"blocks": [{"type": "image", "src": red, "h": 200}]}
json.dump(spec, open(f + "/deck.json", "w"))
from studio import build as B  # noqa: E402
B.build(f)
sid = spec["slides"][1]["id"]
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/"
edits = lambda: json.load(open(f + "/edits.json", encoding="utf-8"))


def post(changes):
    r = urllib.request.Request(url + "d1/save-edits", json.dumps({"changes": changes}).encode(), {"Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(r).status
    except urllib.error.HTTPError as e:
        return e.code


check("a save merges with what is there", post({"x:1": {"o": "a", "h": "b"}}) == 200 and post({"x:2": {"o": "a", "h": "<b>c</b><script>1</script>"}}) == 200 and set(edits()) == {"x:1", "x:2"})
check("scripts are cleaned out", edits()["x:2"]["h"] == "<b>c</b>", edits())
check("null removes an edit", post({"x:1": None, "x:2": None}) == 200 and edits() == {})
check("a picture outside the assets folder is refused", post({"x:pz1": {"add": "image", "src": "../deck.json"}}) == 400 and post({"x:pz1": {"add": "image", "src": "https://a.b/c.png"}}) == 400 and edits() == {})

pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (url,)
SHOTS = os.environ.get("STUDIO_SHOTS")
status = lambda: pg.eval("document.querySelector('#tbar .svst').textContent")
tool = lambda t: pg.eval("document.querySelector('#tbar [data-t=%s]').click()" % t)
typ = lambda t: pg.send("Input.insertText", {"text": t})


def shot(name):
    if SHOTS:
        open(f"{SHOTS}/{name}.png", "wb").write(base64.b64decode(pg.send("Page.captureScreenshot", {"format": "png"})["data"]))


def go():
    pg.send("Page.navigate", {"url": url + "d1/deck.html?t=%f#3" % time.time()})
    time.sleep(2.5)
    pg.eval("mode==='edit'||setMode('edit');setEditing(true)")
    time.sleep(.6)


added = lambda kind: [(k, v) for k, v in edits().items() if v.get("add") == kind and k.startswith(sid + ":")]
try:
    pg = RN.Page(c, 1440, 900, 1, time.time() + 110)
    go()
    # autosave
    pg.eval("(()=>{const e=document.querySelector('.slide.on .title');e.focus();e.innerHTML='A better title';e.dispatchEvent(new Event('input',{bubbles:true}))})()")
    time.sleep(1.6)
    check("typing saves by itself", status() == "✓ Saved" and [v["h"] for v in edits().values()] == ["A better title"], edits())
    post({"other:9": {"o": "a", "h": "from another tab"}})
    # a text box
    tool("textbox")
    typ("Hello from a box")
    time.sleep(1.6)
    t = added("text")
    check("a text box is added and saved", len(t) == 1 and t[0][1]["h"] == "Hello from a box" and t[0][1]["w"] == 360, edits())
    check("another tab's edit is still there", "other:9" in edits())
    tool("textbox")
    pg.eval("document.activeElement.blur()")
    time.sleep(1.4)
    check("a box left empty goes away", len(added("text")) == 1 and pg.eval("[...document.querySelectorAll('#stage .slide.on .addb')].filter(e=>e.style.display!=='none').length") == 1)
    # a picture
    pg.eval("newPic('%s')" % blue)
    time.sleep(1.8)
    p = added("image")
    check("a picture is added and saved", len(p) == 1 and p[0][1]["src"] == blue and p[0][1]["iw"] == 300, edits())
    shot("deck-added")
    tool("undo")
    time.sleep(1.5)
    check("Undo takes the picture away", not added("image") and len(added("text")) == 1)
    tool("redo")
    time.sleep(1.5)
    check("Redo brings it back", len(added("image")) == 1 and pg.eval("getComputedStyle(document.querySelector('.slide.on img.addb')).display") != "none")
    # replace the slide's own picture
    pg.eval("(()=>{const m=document.querySelector('.slide.on .body img');rzPlace(m);StudioPill.toolbar.pickImage=o=>o.onDone('%s');document.querySelector('.etb .imgb').click()})()" % blue)
    time.sleep(1.6)
    rep = [v for v in edits().values() if v.get("src") == blue and not v.get("add")]
    check("a picture is replaced and saved", len(rep) == 1 and blue in pg.eval("document.querySelector('.slide.on .body img').src"), edits())
    # reload, then copy the slide
    pg.eval("window.onbeforeunload=null")
    go()
    BOXES = "(()=>{const s=document.querySelector('.slide.on');return JSON.stringify([s.querySelector('.title').textContent,s.querySelector('div.addb').textContent,s.querySelectorAll('img.addb').length,s.querySelector('.body img').getAttribute('src')])})()"
    want = json.dumps(["A better title", "Hello from a box", 1, "assets/" + blue], separators=(",", ":"))
    check("everything is there after a reload", pg.eval(BOXES) == want, pg.eval(BOXES))
    pg.eval("document.querySelector('.rail .rit.cur [data-a=dup]').click()")
    time.sleep(2.2)
    check("a copied slide keeps its edits, boxes and pictures", pg.eval("i") == 3 and pg.eval(BOXES) == want and f"{sid}-copy" in {k.split(":")[0] for k in edits()}, pg.eval(BOXES))
    pg.eval("window.confirm=()=>true;document.querySelector('.rail .rit.cur [data-a=del]').click()")
    time.sleep(2)
    # a slide change straight after typing waits for the save
    pg.eval("show(2);(()=>{const e=document.querySelector('.slide.on div.addb');e.focus();e.innerHTML='Changed';e.dispatchEvent(new Event('input',{bubbles:true}))})();document.querySelector('.rail .rit[data-k=\"2\"] [data-a=dup]').click()")
    time.sleep(2.8)
    check("copying right after typing takes the new text along", pg.eval("i") == 3 and pg.eval("document.querySelector('.slide.on div.addb').textContent") == "Changed", pg.eval("document.querySelector('.rmsg').textContent"))
    # exports
    page = EX.export(f, "html").data.decode()
    open(root + "/out.html", "w").write(page)
    pg.send("Page.navigate", {"url": url + "out.html#3"})
    time.sleep(2)
    got = json.loads(pg.eval("(()=>{const s=document.querySelector('.slide.on');return JSON.stringify([s.querySelector('div.addb').textContent,s.querySelector('img.addb').src.slice(0,22),s.querySelector('.body img').src===s.querySelector('img.addb').src])})()"))
    check("the web page export carries them inside the file", got == ["Changed", "data:image/png;base64,", True], got)
    md = EX.export(f, "md").data.decode()
    check("so does Markdown", "Changed" in md and f"assets/{blue}" in md)
    # a save that fails is sent again
    go()
    pg.eval("window.__f=fetch;window.fetch=(u,o)=>/save-edits/.test(u)?Promise.reject(new Error('offline')):window.__f(u,o);(()=>{const e=document.querySelector('.slide.on .title');e.focus();e.innerHTML='Kept';e.dispatchEvent(new Event('input',{bubbles:true}))})()")
    time.sleep(1.2)
    check("a failed save says so", status() == "Not saved", status())
    pg.eval("window.fetch=window.__f")
    time.sleep(4.2)
    check("and is sent again by itself", status() == "✓ Saved" and "Kept" in [v.get("h") for v in edits().values()])
    pg.eval("window.confirm=()=>true;document.getElementById('edreset').click()")
    time.sleep(1.2)
    check("Reset puts everything back", edits() == {} or set(edits()) == {"other:9"}, edits())
    tool("undo")
    time.sleep(1.4)
    check("and Undo brings the edits back", len(added("text")) == 1 and "Kept" in [v.get("h") for v in edits().values()], edits())
finally:
    c.close()
    shutil.rmtree(pr, ignore_errors=True)
px = EX.export(f, "pptx")
z = zipfile.ZipFile(io.BytesIO(px.data))
check("PowerPoint has the box and the picture", any("Changed" in z.read(n).decode() for n in z.namelist() if n.startswith("ppt/slides/slide")) and any("media/" in n for n in z.namelist()))
srv.shutdown()
shutil.rmtree(root, ignore_errors=True)
print(f"all passed ({ok})")
