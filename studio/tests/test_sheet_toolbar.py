"""The sheet's formatting tools live in the shared top tool bar, not the bottom pill. Run: python3 -m studio.tests.test_sheet_toolbar"""
import http.server
import json
import os
import shutil
import tempfile
import threading
import time

from studio import render as RN, serve as SV, sheet

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


root = tempfile.mkdtemp(prefix="studio-shtbar-")
sheet.scaffold("s1", "Toolbar sheet", root)
f = os.path.join(root, "s1")
spec = sheet.load(f)
tab = spec["tabs"][0]["name"]
sheet.set_cells(spec, tab, {"A1": "Item", "B1": 10, "B2": 20})
sheet.save(f, spec)
sheet.build(f)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(root, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
pr = tempfile.mkdtemp(prefix="studio-render-")
c = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
c.allow = (f"http://127.0.0.1:{port}/",)


def saved_cell(ref):
    return json.load(open(os.path.join(f, "sheet.json")))["tabs"][0]["cells"].get(ref, {})


def click(pg, sel):
    r = json.loads(pg.eval("(()=>{const b=document.querySelector('%s').getBoundingClientRect();return JSON.stringify([b.left+b.width/2,b.top+b.height/2])})()" % sel))
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        pg.send("Input.dispatchMouseEvent", {"type": t, "x": r[0], "y": r[1], "button": "left", "clickCount": 1})


try:
    pg = RN.Page(c, 1280, 760, 1, time.time() + 150)
    pg.send("Page.navigate", {"url": f"http://127.0.0.1:{port}/s1/sheet.html"})
    time.sleep(3.5)
    check("the tool bar is not shown in view mode", pg.eval("getComputedStyle(document.getElementById('tbar')).display") == "none")
    pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))")
    time.sleep(.9)
    check("it appears in edit mode, under the title bar", pg.eval("getComputedStyle(document.getElementById('tbar')).display") == "flex" and pg.eval("Math.round(document.getElementById('tbar').getBoundingClientRect().top)") == 60)
    check("the formula bar and grid move down to make room", pg.eval("Math.round(document.querySelector('.fbar').getBoundingClientRect().top)") == 104 and pg.eval("Math.round(document.getElementById('gr').getBoundingClientRect().top)") == 136)
    tools = pg.eval("[...document.querySelectorAll('#tbar button, #tbar select')].map(b=>b.id).join(',')")
    check("the bar holds undo, redo, B, I, U, colours, Align, wrap, borders, Freeze, Number format and the decimal buttons", [t for t in tools.split(",") if t] == "undo,redo,pf,bb,bi,bu,bgc,tcc,fm,al,bw,bd,rc,so,fl,fz,nof,dm,dp".split(","))
    check("Undo and Redo are both off before any change", pg.eval("document.getElementById('undo').disabled&&document.getElementById('redo').disabled"))
    pill = pg.eval("[...document.querySelectorAll('.edtb button, .edtb a')].map(b=>b.id||b.className).join(',')")
    check("the bottom pill keeps only Studio, Comment, Export and View", "bb" not in pill and "al" not in pill and "cm" in pill and "vwbtn" in pill)
    click(pg, 'td[data-r="2"][data-c="2"]')
    time.sleep(.3)
    click(pg, "#bb")
    time.sleep(1.6)
    check("Bold from the top bar is saved on the selected cell", saved_cell("B2").get("s", {}).get("b") is True)
    click(pg, "#undo")
    time.sleep(1.6)
    check("Undo from the top bar takes it back", not saved_cell("B2").get("s", {}).get("b"))
    click(pg, "#redo")
    time.sleep(1.6)
    check("Redo from the top bar puts it back", saved_cell("B2").get("s", {}).get("b") is True)
    click(pg, "#undo")
    time.sleep(1.6)
    click(pg, "#bu")
    time.sleep(1.6)
    check("Underline from the top bar is saved", saved_cell("B2").get("s", {}).get("u") is True)
    check("the cell is drawn underlined", pg.eval("getComputedStyle(document.querySelector('td[data-r=\"2\"][data-c=\"2\"]')).textDecorationLine") == "underline")
    click(pg, "#bw")
    time.sleep(1.6)
    check("Wrap text is saved", saved_cell("B2").get("s", {}).get("wrap") is True)
    pg.eval("(()=>{const a=document.getElementById('bd');a.value='all';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(1.6)
    check("All borders are saved on the cell", saved_cell("B2").get("s", {}).get("bd") == "lrtb")
    check("the cell is drawn with a border", pg.eval("getComputedStyle(document.querySelector('td[data-r=\"2\"][data-c=\"2\"]')).borderTopStyle") == "solid")
    pg.eval("(()=>{const a=document.getElementById('bd');a.value='none';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(1.6)
    check("No borders takes them away", not saved_cell("B2").get("s", {}).get("bd"))
    pg.eval("document.querySelector('#tbar .mpan').classList.contains('open')||document.querySelector('#tbar .mbtn').click()")   # the decimal buttons are under More
    time.sleep(.2)
    click(pg, "#dp")
    time.sleep(1.6)
    check("More decimals adds a decimal place to the number format", saved_cell("B2").get("fmt", "").endswith("0.0") or ".0" in saved_cell("B2").get("fmt", ""))
    pg.eval("(()=>{const z=document.getElementById('fz');z.value='1,0';z.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(1.6)
    check("the Freeze menu in the top bar freezes a row", json.load(open(os.path.join(f, "sheet.json")))["tabs"][0]["freeze"]["rows"] == 1)
    pg.eval("(()=>{const a=document.getElementById('al');a.value='center';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(1.6)
    check("the Align menu in the top bar aligns the selected cell", saved_cell("B2").get("s", {}).get("al") == "center")
    # rows and columns from the bar
    click(pg, 'td[data-r="2"][data-c="2"]')
    time.sleep(.3)
    b2_before = saved_cell("B2").get("v")
    pg.eval("(()=>{const a=document.getElementById('rc');a.value='ir';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(1.8)
    check("Insert row above moves the selected cell's content down", saved_cell("B3").get("v") == b2_before and "B2" not in json.load(open(os.path.join(f, "sheet.json")))["tabs"][0]["cells"])
    click(pg, "#undo")
    time.sleep(1.8)
    check("Undo takes the inserted row away again", saved_cell("B2").get("v") == b2_before and "B3" not in json.load(open(os.path.join(f, "sheet.json")))["tabs"][0]["cells"])
    click(pg, "#redo")
    time.sleep(1.8)
    check("Redo puts the row back in", saved_cell("B3").get("v") == b2_before)
    click(pg, "#undo")
    time.sleep(1.8)
    pg.eval("(()=>{const a=document.getElementById('rc');a.value='dc';a.dispatchEvent(new Event('change',{bubbles:true}))})()")
    time.sleep(1.8)
    check("Delete column removes the selected column's cells", "B2" not in json.load(open(os.path.join(f, "sheet.json")))["tabs"][0]["cells"])
    click(pg, "#undo")
    time.sleep(1.8)
    check("Undo brings the column back", saved_cell("B2").get("v") == b2_before)
    check("hover labels are on the buttons", pg.eval("document.getElementById('bb').dataset.tip") == "Bold (⌘B)")
finally:
    c.close()
    shutil.rmtree(pr, ignore_errors=True)
    srv.shutdown()
print(f"all passed ({ok})")
