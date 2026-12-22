"""The top bar shows when changes are saved. Run: python3 -m studio.tests.test_save_status"""
import os,time,json,tempfile,shutil,threading,http.server
from studio import render as R, serve as SV, docs, build as B, sheet as S
ok=0
def check(n,c):
    global ok
    assert c,"FAIL "+n
    print("PASS",n); ok+=1
here=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
lib=tempfile.mkdtemp(prefix="studio-sv-")
for n in ("demo-memo","demo-model","demo-deck"): shutil.copytree(os.path.join(here,"demo","library",n),lib+"/"+n)
for n,f in (("demo-memo","doc.html"),("demo-model","sheet.html"),("demo-deck","deck.html")):
    p=f"{lib}/{n}/{f}"; os.path.exists(p) and os.remove(p)
docs.build(lib+"/demo-memo"); S.build(lib+"/demo-model"); B.build(lib+"/demo-deck")
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),SV.make_handler(lib,library=True,quiet=True)); threading.Thread(target=srv.serve_forever,daemon=True).start(); port=srv.server_address[1]
pr=tempfile.mkdtemp(prefix="studio-render-"); c=R.Chrome(R.browser(),pr,os.environ.get("STUDIO_CHROME_NO_SANDBOX")=="1"); c.allow=(f"http://127.0.0.1:{port}/",)
K="document.dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true}))"
st=lambda pg:pg.eval("document.querySelector('#tbar .svst').textContent")
try:
    pg=R.Page(c,1280,800,1,time.time()+200)
    go=lambda u:(pg.send("Page.navigate",{"url":f"http://127.0.0.1:{port}/{u}"}),time.sleep(3.3))
    go("demo-memo/doc.html"); pg.eval(K%'m'); time.sleep(.6); pg.eval(K%'e'); time.sleep(.6)
    check("docs: nothing shown before an edit",st(pg)=="")
    pg.eval("""(()=>{const p=document.querySelector('.blk [contenteditable][data-f=html]');p.focus();p.innerHTML+=' more';p.blur();})()"""); time.sleep(.4)
    check("docs: Saved appears after an edit",st(pg)=="✓ Saved")
    time.sleep(3.5); check("docs: it fades after a moment",pg.eval("document.querySelector('#tbar .svst').classList.contains('fade')"))
    go("demo-model/sheet.html"); pg.eval(K%'m'); time.sleep(.8)
    m=json.loads(pg.eval("(()=>{const b=document.querySelector('td[data-r=\"2\"][data-c=\"2\"]').getBoundingClientRect();return JSON.stringify([b.left+9,b.top+9])})()"))
    for t in ("mouseMoved","mousePressed","mouseReleased"): pg.send("Input.dispatchMouseEvent",{"type":t,"x":m[0],"y":m[1],"button":"left","clickCount":1})
    pg.eval("document.getElementById('bb').click()"); time.sleep(1)
    check("sheets: Saved appears after Bold",st(pg)=="✓ Saved")
    go("demo-deck/deck.html"); pg.eval(K%'m'); time.sleep(.9); pg.eval("document.body.classList.contains('editing')||"+K%'e'); time.sleep(.5)
    check("decks: nothing shown before an edit",st(pg)=="")
    pg.eval("""(()=>{const e=document.querySelector('.slide.on [data-ed]');e.focus();e.innerHTML+=' x';e.dispatchEvent(new Event('input',{bubbles:true}));})()"""); time.sleep(.4)
    check("decks: Unsaved changes shows after an edit",st(pg)=="● Unsaved changes")
    pg.eval("document.getElementById('edsave').click()"); time.sleep(.8)
    check("decks: Saved appears after Save",st(pg)=="✓ Saved")
finally:
    c.close(); shutil.rmtree(pr,ignore_errors=True); srv.shutdown(); shutil.rmtree(lib,ignore_errors=True)
print(f"all passed ({ok})")
