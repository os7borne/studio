"""Docs: one block bar at a time, no boxes until hover, Undo/Redo, paste-a-link. Decks: the top tool bar. Run: python3 -m studio.tests.test_toolbar_more"""
import http.server
import json
import os
import shutil
import tempfile
import threading
import time

from studio import build as B, docs, render as RN, serve as SV

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
lib = tempfile.mkdtemp(prefix="studio-tbmore-")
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


def move(pg, x, y, click=False):
    pg.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    if click:
        for t in ("mousePressed", "mouseReleased"):
            pg.send("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1})


def centre(pg, sel, i=0):
    return json.loads(pg.eval("(()=>{const b=document.querySelectorAll('%s')[%d].getBoundingClientRect();return JSON.stringify([b.left+b.width/2,b.top+b.height/2])})()" % (sel, i)))


def editing(pg):
    pg.eval("document.body.classList.contains('mode-edit')||" + KEY % "m")
    time.sleep(.6)
    pg.eval("document.body.classList.contains('editing')||" + KEY % "e")
    time.sleep(.6)


def nblocks():
    return len(json.load(open(lib + "/memo/doc.json"))["blocks"])


try:
    pg = RN.Page(c, 1280, 800, 1, time.time() + 220)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/memo/doc.html"})
    time.sleep(3)
    editing(pg)
    check("no boxes are drawn around blocks until you point at one", pg.eval("[...document.querySelectorAll('.blk,[data-ed],[contenteditable]')].filter(b=>getComputedStyle(b).outlineStyle!=='none').length") == 0)
    most = 0
    for i in range(1, 7):
        x, y = centre(pg, ".blk", i)
        move(pg, x, y)
        time.sleep(.05)
        most = max(most, pg.eval("[...document.querySelectorAll('.blk>.ctl')].filter(c=>getComputedStyle(c).visibility==='visible').length"))
    check("moving across blocks never shows more than one block bar", most == 1)
    move(pg, 5, 5)
    time.sleep(.6)
    check("the bar goes away once the pointer leaves", pg.eval("[...document.querySelectorAll('.blk>.ctl')].filter(c=>getComputedStyle(c).visibility==='visible').length") == 0)
    tools = pg.eval("[...document.querySelectorAll('#tbar [data-t]')].map(b=>b.dataset.t).slice(0,2).join(',')")
    check("docs: the edit bar has Export, like sheets", pg.eval("!!document.querySelector('.edtb #dl')"))
    check("Undo and Redo lead the docs tool bar", tools == "undo,redo")
    check("Undo starts switched off", pg.eval("document.querySelector('#tbar [data-t=undo]').classList.contains('dis')"))
    n0 = nblocks()
    pg.eval("window.confirm=()=>true;document.querySelectorAll('.blk')[3].scrollIntoView({block:'center'})")
    time.sleep(.4)
    x, y = centre(pg, ".blk", 3)
    move(pg, x, y)
    time.sleep(.2)
    bx, by = centre(pg, ".blk.hot>.ctl button[data-a=del]")
    move(pg, bx, by, True)
    time.sleep(2.2)
    check("deleting a block removes it", nblocks() == n0 - 1)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/memo/doc.html"})
    time.sleep(3)
    editing(pg)
    check("Undo is on after a change, even after the page reloads", not pg.eval("document.querySelector('#tbar [data-t=undo]').classList.contains('dis')"))
    pg.eval("document.querySelector('#tbar [data-t=undo]').click()")
    time.sleep(2.5)
    check("Undo brings the block back", nblocks() == n0)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/memo/doc.html"})
    time.sleep(3)
    editing(pg)
    check("Redo is on after an Undo", not pg.eval("document.querySelector('#tbar [data-t=redo]').classList.contains('dis')"))
    pg.eval("document.querySelector('#tbar [data-t=redo]').click()")
    time.sleep(2.5)
    check("Redo applies it again", nblocks() == n0 - 1)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/memo/doc.html"})
    time.sleep(3)
    editing(pg)
    pg.eval("""(()=>{const p=document.querySelector('.blk [contenteditable][data-f=html]');p.focus();const r=document.createRange();r.selectNodeContents(p);const s=getSelection();s.removeAllRanges();s.addRange(r);
      const dt=new DataTransfer();dt.setData('text/plain','https://example.com/x');p.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));window.__p=p;})()""")
    time.sleep(.3)
    check("pasting a web address over selected text makes it a link", pg.eval("window.__p.querySelector('a')&&window.__p.querySelector('a').getAttribute('href')") == "https://example.com/x")
    pg.eval("""(()=>{const p=window.__p;const r=document.createRange();r.selectNodeContents(p);const s=getSelection();s.removeAllRanges();s.addRange(r);
      const dt=new DataTransfer();dt.setData('text/plain','just some words');window.__ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true});p.dispatchEvent(window.__ev);})()""")
    check("pasting ordinary words is left alone", pg.eval("window.__ev.defaultPrevented") is False)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/dk/deck.html"})
    time.sleep(3.5)
    check("the deck has no tool bar in view mode", pg.eval("getComputedStyle(document.getElementById('tbar')).display") == "none")
    pg.eval(KEY % "m")
    time.sleep(.9)
    check("the deck shows the tool bar in edit mode", pg.eval("getComputedStyle(document.getElementById('tbar')).display") == "flex")
    check("the slide stays inside the frame, below the bar", pg.eval("(()=>{const r=document.getElementById('stage').getBoundingClientRect();return r.top>=61&&r.bottom<=innerHeight-13})()"))
    pg.eval("document.body.classList.contains('editing')||" + (KEY % "e"))
    time.sleep(.5)
    pg.eval("""(()=>{const e=document.querySelector('.slide.on [data-ed]');e.focus();const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r);window.__e=e;})()""")
    time.sleep(.4)
    check("Bold, Italic, Underline and Link switch on with text selected", pg.eval("[...document.querySelectorAll('#tbar [data-t=bold],#tbar [data-t=italic],#tbar [data-t=underline],#tbar [data-t=link]')].filter(b=>b.classList.contains('dis')).length") == 0)
    pg.eval("document.querySelector('#tbar [data-t=bold]').click()")
    time.sleep(.3)
    check("Bold works on a deck text box", pg.eval("!!window.__e.querySelector('b,strong')"))
    pg.eval("""(()=>{const e=window.__e;const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r);
      const dt=new DataTransfer();dt.setData('text/plain','https://example.org');e.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));})()""")
    time.sleep(.3)
    check("pasting an address over selected deck text makes a link", pg.eval("(window.__e.querySelector('a')||{getAttribute(){}}).getAttribute('href')") == "https://example.org")
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/dk/deck.html"})
    time.sleep(3.5)
    pg.eval("document.body.classList.contains('mode-edit')||" + (KEY % "m"))
    time.sleep(.9)
    pg.eval("document.body.classList.contains('editing')||" + (KEY % "e"))
    time.sleep(.5)
    check("deck: Undo and Redo lead the bar, both off before any change", pg.eval("[...document.querySelectorAll('#tbar [data-t]')].slice(0,2).map(b=>b.dataset.t+(b.classList.contains('dis')?'-off':'')).join(',')") == "undo-off,redo-off")
    pg.eval("(()=>{const e=document.querySelector('.slide.on [data-ed]');window.__k=e.dataset.ed;window.__h0=e.innerHTML;window.__e=e;})()")
    for tag in ("AAA", "BBB"):
        pg.eval("(()=>{const e=window.__e;e.innerHTML+=' %s';e.dispatchEvent(new Event('input',{bubbles:true}));})()" % tag)
        time.sleep(.9)
    check("deck: Undo turns on after edits", not pg.eval("document.querySelector('#tbar [data-t=undo]').classList.contains('dis')"))
    pg.eval("document.querySelector('#tbar [data-t=undo]').click()")
    time.sleep(.4)
    check("deck: Undo takes back the last edit only", pg.eval("window.__e.innerHTML.includes('AAA')&&!window.__e.innerHTML.includes('BBB')"))
    pg.eval("document.querySelector('#tbar [data-t=undo]').click()")
    time.sleep(.4)
    check("deck: a second Undo returns to the original text", pg.eval("window.__e.innerHTML===window.__h0"))
    pg.eval("document.querySelector('#tbar [data-t=redo]').click()")
    time.sleep(.4)
    check("deck: Redo puts the edit back", pg.eval("window.__e.innerHTML.includes('AAA')"))
    check("deck: the way back to viewing is called View, like docs and sheets", pg.eval("document.getElementById('pmbtn').textContent.trim()") == "View")
    check("deck: Save and Reset edits live in the top bar, not the pill", pg.eval("!!document.querySelector('#tbar #edsave')&&!!document.querySelector('#tbar #edreset')&&!document.querySelector('.edtb #edsave')&&!document.getElementById('edundo')"))
    check("deck: Save shows up once there is something to save", pg.eval("getComputedStyle(document.getElementById('edsave')).display") != "none")
    check("deck: the edit bar has Export, like sheets", pg.eval("!!document.querySelector('.edtb #exbtn')"))
    check("deck: an undone change still shows as unsaved", pg.eval("document.querySelector('#tbar .svst').textContent") == "● Unsaved changes")
finally:
    c.close()
    shutil.rmtree(pr, ignore_errors=True)
    srv.shutdown()
    shutil.rmtree(lib, ignore_errors=True)
print(f"all passed ({ok})")
