"""Slide changes in a deck update the open page in place: no reload, edit mode and the rail stay. Run: python3 -m studio.tests.test_deck_inplace"""
import http.server
import json
import os
import tempfile
import threading
import time

from studio import scaffold, structure, render as RN, serve as SV

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


root = tempfile.mkdtemp(prefix="studio-deckinplace-")
scaffold.scaffold("d1", "In place", ["Context", "Approach", "Next steps"], root=root)
f = os.path.join(root, "d1")
r = structure.apply(f, [{"op": "dup", "id": "approach"}])
check("the server answers with only the slides that changed", "context" not in r["slide_html"] and "approach-copy" in r["slide_html"] and "contents" in r["slide_html"] and "cover" not in r["slide_html"])
check("and the sections' page ranges", r["secs"][1][0] == "Approach")
structure.apply(f, [{"op": "delete", "id": "approach-copy"}])

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (f"http://127.0.0.1:{port}/",)
ids = lambda: [s["id"] for s in json.load(open(os.path.join(f, "deck.json")))["slides"]]
try:
    pg = RN.Page(c, 1440, 900, 1, time.time() + 150)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/d1/deck.html#3"})
    time.sleep(3.5)
    pg.eval("window.__same=1;document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))"); time.sleep(.8)
    pg.eval("setEditing(true)")
    n0 = pg.eval("slides.length")
    check("edit mode shows the slide rail", pg.eval("document.querySelectorAll('.rail .rit').length") == n0)
    pg.eval("document.querySelector('.rail .rit[data-k=\"2\"] [data-a=dup]').click()"); time.sleep(2.5)
    check("a duplicate adds a slide without reloading", pg.eval("window.__same") == 1 and pg.eval("slides.length") == n0 + 1 and len(ids()) == n0)
    check("the page has the new slide and the server's order", pg.eval("JSON.stringify(slides.slice(1).map(s=>s.dataset.sid))") == json.dumps(ids(), separators=(",", ":")))
    check("the rail has it too, and edit mode is still on", pg.eval("document.querySelectorAll('.rail .rit').length") == n0 + 1 and pg.eval("document.body.classList.contains('mode-edit')"))
    check("it moves to the copy", pg.eval("i") == 3 and pg.eval("location.hash") == "#4")
    check("page numbers on later slides moved", pg.eval("slides[slides.length-1].querySelector('.pn').textContent.replace(/[^0-9]/g,'')") == str(n0 + 1))
    check("the new slide's text is editable", pg.eval("!!slides[3].querySelector('[data-ed][contenteditable=true]')"))
    pg.eval("window.confirm=()=>true;document.querySelector('.rail .rit[data-k=\"3\"] [data-a=del]').click()"); time.sleep(2.5)
    check("a delete also updates in place", pg.eval("window.__same") == 1 and pg.eval("slides.length") == n0 and len(ids()) == n0 - 1)
    check("the contents slide lists the right pages again", pg.eval("slides[1].querySelectorAll('.pn').length") == 1)
finally:
    c.close() if hasattr(c, "close") else None
print("all passed (%d)" % ok)
