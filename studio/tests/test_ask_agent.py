"""Decks and sheets: Ask agent leaves a comment on what is selected; every tool stays on the bar or in More. Run: python3 -m studio.tests.test_ask_agent"""
import base64
import http.server
import json
import os
import shutil
import tempfile
import threading
import time

from studio import build as B, docs, render as RN, serve as SV, sheet as SH

ok = 0


def check(name, cond, got=None):
    global ok
    assert cond, f"FAIL {name}: {got}"
    print("PASS", name)
    ok += 1


here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lib = tempfile.mkdtemp(prefix="studio-ask-")
for src, name in (("quarterly-review", "dk"), ("runway-model", "sh"), ("product-memo", "dc")):
    shutil.copytree(os.path.join(here, "examples", src), f"{lib}/{name}")
B.build(lib + "/dk")
SH.build(lib + "/sh")
docs.build(lib + "/dc")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(lib, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/"
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (url,)
SHOTS = os.environ.get("STUDIO_SHOTS")
key = lambda k: pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true}))" % k)
OFF = "(()=>{const t=document.getElementById('tbar').getBoundingClientRect();return [...document.querySelectorAll('#tbar>button,#tbar>select')].filter(b=>b.offsetWidth&&b.getBoundingClientRect().right>t.right).length})()"
ASK = "(()=>{document.querySelector('#tbar .ask').click();document.querySelector('.cmpop textarea').value='Check this';document.querySelector('.cmpop [data-a=s]').click()})()"


def go(path):
    pg.send("Page.navigate", {"url": url + path})
    time.sleep(3)
    key("m")
    time.sleep(.8)


def shot(name):
    if SHOTS:
        open(f"{SHOTS}/{name}.png", "wb").write(base64.b64decode(pg.send("Page.captureScreenshot", {"format": "png"})["data"]))


def comments(name):
    time.sleep(.8)
    return json.load(open(f"{lib}/{name}/comments.json", encoding="utf-8"))


try:
    pg = RN.Page(c, 1280, 800, 1, time.time() + 90)
    go("sh/sheet.html")
    check("sheets: nothing runs off the bar, and Fewer and More decimals are in More", pg.eval(OFF) == 0 and pg.eval("!!document.querySelector('#tbar .mpan #dm')"))
    pg.eval("(()=>{const d=(r,c,t)=>document.querySelector('td[data-r=\"'+r+'\"][data-c=\"'+c+'\"]').dispatchEvent(new MouseEvent(t,{bubbles:true}));d(2,1,'mousedown');d(4,2,'mouseover');dispatchEvent(new MouseEvent('mouseup'));})()")
    shot("sheet")
    pg.eval(ASK)
    k = comments("sh")
    check("sheets: Ask agent pins the request to the cells, with the whole range", k[0]["target"]["ref"] == "A2" and k[0]["target"]["range"] == "A2:B4" and k[0]["status"] == "open", k)
    go("dk/deck.html")
    pg.eval("document.body.classList.contains('editing')||document.dispatchEvent(new KeyboardEvent('keydown',{key:'e',bubbles:true}))")
    time.sleep(.5)
    pg.eval("(()=>{const e=document.querySelector('.slide.on [data-ed]');e.focus();const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r);window.__k=e.dataset.ed;window.__t=e.textContent.trim();})()")
    time.sleep(.4)
    check("decks: nothing runs off the bar", pg.eval(OFF) == 0)
    shot("deck")
    pg.eval(ASK)
    k = comments("dk")
    check("decks: Ask agent pins the request to the text box, with the words selected", k[0]["target"]["key"] == pg.eval("window.__k") and k[0]["target"]["selection"][:20] == pg.eval("window.__t")[:20], k)
    go("dc/doc.html")
    pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'e',bubbles:true}))")
    time.sleep(.6)
    pg.eval("(()=>{const e=document.querySelector('#pages [data-type=paragraph] [contenteditable]');e.scrollIntoView({block:'center'});e.focus();})()")
    time.sleep(.4)
    check("docs: nothing runs off the bar", pg.eval(OFF) == 0)
    pg.eval("document.querySelector('#tbar .mbtn').click()")
    time.sleep(.4)
    shot("doc")
finally:
    c.close()
    srv.shutdown()
    shutil.rmtree(pr, ignore_errors=True)
    shutil.rmtree(lib, ignore_errors=True)
print(f"all passed ({ok})")
