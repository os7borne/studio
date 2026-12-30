"""Sheets: filter, sorting lists with formulas, paint format and number formats, in the model, the page, Excel and the agent tools. Run: python3 -m studio.tests.test_sheet_filter"""
import base64
import http.server
import json
import os
import shutil
import tempfile
import threading
import time

from studio import exporter as EX, formulas as F, mcp as M, render as RN, serve as SV, sheet as S, xlsx as X
from studio.security import Identity

ok = 0


def check(name, cond, got=None):
    global ok
    assert cond, f"FAIL {name}: {got}"
    print("PASS", name)
    ok += 1


def fails(fn, *a):
    try:
        fn(*a)
    except S.SheetError as e:
        return str(e)
    return ""


# number formats
f = F.fmt_value
check("negatives in brackets", [f(-1234, "#,##0;(#,##0)"), f(1234, "#,##0;(#,##0)"), f(0, "#,##0;(#,##0)"), f(-5.5, "$#,##0.00;($#,##0.00)")] == ["(1,234)", "1,234", "0", "($5.50)"])
check("colours, padding and text sections", [f(-3, "#,##0_);[Red](#,##0)"), f(0, '0;-0;"-"'), f(-3, "0;"), f(12, '"₹"#,##0'), f(9, "€#,##0.00")] == ["(3)", "-", "-3", "₹12", "€9.00"], [f(-3, "#,##0_);[Red](#,##0)"), f(0, '0;-0;"-"'), f(-3, "0;")])
check("dates as before", f(46387, "d mmm yyyy") == "31 Dec 2026" and f(46387, "yyyy-mm-dd") == "2026-12-31", f(46387, "d mmm yyyy"))

# sorting with formulas
rows = [["Item", "Qty", "Price", "Total", "Share", "Rate"], ["Pears", 2, 5, "=B2*C2", "=D2/SUM(D$2:D$4)", "=C2*$H$1"], ["Apples", 4, 10, "=B3*$C3", "=D3/SUM(D$2:D$4)", "=C3*$H$1"],
        ["Figs", 1, 3, "=List!B4*C4", "=D4/SUM(D$2:D$4)", "=C4*$H$1"]]


def spec():
    s = S.new_spec("T", "List")
    S.set_range(s, "List", "A1", rows)
    S.set_cells(s, "List", {"H1": 2, "D5": "=SUM(D2:D4)", "I2": "=D2"})
    return s


s = spec()
S.sort_range(s, "List", "A1:F4", "D", True, True)
S.recalc(s)
c = s["tabs"][0]["cells"]
check("formulas sort by their result and stay on their own row", [c[f"A{r}"]["v"] for r in (2, 3, 4)] == ["Apples", "Pears", "Figs"] and [c[f"D{r}"]["c"] for r in (2, 3, 4)] == [40, 10, 3]
      and c["D2"]["f"] == "B2*$C2" and c["D4"]["f"] == "List!B4*C4" and c["D3"]["f"] == "B3*C3", {k: c[k] for k in ("D2", "D3", "D4")})
check("totals, shares and outside cells still point where they did", c["E2"]["f"] == "D2/SUM(D$2:D$4)" and abs(c["E2"]["c"] - 40 / 53) < 1e-9 and c["F2"]["f"] == "C2*$H$1" and c["D5"]["c"] == 53 and c["I2"]["f"] == "D2")
s = spec()
before = json.dumps(s)
check("a list with its total row is refused, with a reason, and left alone", "cannot be sorted" in fails(S.sort_range, s, "List", "A2:F5", "D") and json.dumps(s) == before)
S.set_range(s, "List", "G2", [["=D2"], ["=G2+D3"], ["=G3+D4"]])
check("a running total is refused", "cannot be sorted" in fails(S.sort_range, s, "List", "A2:G4", "D"))

# filter
s = spec()
S.set_filter(s, "List", "A1:F4", {"A": ["Figs", "Pears"]})
hid = lambda: S.hidden_rows(S.recalc(s), s["tabs"][0])
check("a filter hides rows by the value shown", hid() == {2, 4} and s["tabs"][0]["cells"]["D5"]["c"] == 53, hid())
check("bad filters are refused", fails(S.set_filter, s, "List", "A1:F1") and fails(S.set_filter, s, "List", "A1:F4", {"Z": ["x"]}) and fails(S.set_filter, s, "List", "A1:F4", {"A": "x"}))
S.shift_axis(s, "List", "r", 1, 1)
S.shift_axis(s, "List", "c", 1, 1)
check("it moves with inserted rows and columns", s["tabs"][0]["filter"] == {"range": "B2:G5", "hide": {"B": ["Figs", "Pears"]}} and hid() == {3, 5}, s["tabs"][0]["filter"])
S.shift_axis(s, "List", "c", 2, -1)
check("deleting the column drops its part", s["tabs"][0]["filter"] == {"range": "B2:F5", "hide": {}}, s["tabs"][0]["filter"])
S.shift_axis(s, "List", "r", 2, -1)
check("deleting the headings takes the filter off", "filter" not in s["tabs"][0])

# Excel
s = spec()
S.set_filter(s, "List", "A1:F4", {"A": ["Figs"]})
S.format_range(s, "List", "D2:D4", "#,##0;(#,##0)")
tmp = tempfile.mkdtemp(prefix="studio-filter-x-")
with open(tmp + "/a.xlsx", "wb") as fh:
    fh.write(X.export_bytes(s))
t = X.import_xlsx(tmp + "/a.xlsx")[0]["tabs"][0]
shutil.rmtree(tmp)
check("the filter and bracket format survive Excel and back", t["filter"] == {"range": "A1:F4", "hide": {"A": ["Figs"]}} and t["cells"]["D2"]["fmt"] == "#,##0;(#,##0)", (t.get("filter"), t["cells"]["D2"]))

# agent tools
ws = tempfile.mkdtemp(prefix="studio-filter-")
lib = ws + "/decks"
os.makedirs(lib)
S.create_from_spec("sh", spec(), lib)
srv0 = M.Server(ws)


def call(name, ident=None, **a):
    r = srv0.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": a}}, ident)["result"]
    return r.get("isError", False), r["content"][0]["text"]


ro = Identity("reader", "read", "token", role="viewer")
check("a read-only agent cannot sort or filter", call("set_filter", ro, sheet="sh", tab="List", range="A1:F4")[0] and call("sort_rows", ro, sheet="sh", tab="List", range="A2:F4", by="A")[0])
check("an agent can", not call("sort_rows", sheet="sh", tab="List", range="A1:F4", by="A", header=True)[0] and not call("set_filter", sheet="sh", tab="List", range="A1:F4", hide={"A": ["Figs"]})[0])
got = json.loads(call("read_sheet", sheet="sh", tab="List")[1])
check("and reads the filter back", got["tabs"][0]["filter"]["hide"] == {"A": ["Figs"]} and [x["value"] for x in got["cells"] if x["ref"] == "A2"] == ["Apples"], got["tabs"])
call("set_filter", sheet="sh", tab="List")

# the page
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(lib, library=True, quiet=True))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/"
pr = tempfile.mkdtemp(prefix="studio-render-")
ch = RN.Chrome(RN.browser(), pr, os.environ.get("STUDIO_CHROME_NO_SANDBOX") == "1")
ch.allow = (url,)
SHOTS = os.environ.get("STUDIO_SHOTS")
tab = lambda: json.load(open(lib + "/sh/sheet.json", encoding="utf-8"))["tabs"][0]
col = lambda k: [tab()["cells"].get(f"{k}{r}", {}).get("v") for r in (2, 3, 4)]


def at(sel):
    return json.loads(pg.eval("(()=>{const b=document.querySelector(%s).getBoundingClientRect();return JSON.stringify([b.left+b.width/2,b.top+b.height/2])})()" % json.dumps(sel)))


def cell(ref):
    p = F.parse_ref(ref)
    return f'td[data-r="{p[0]}"][data-c="{p[1]}"]'


def mouse(a, b=None):
    x, y = at(a)
    pg.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x - (20 if a.startswith("td") else 0), "y": y, "button": "left", "clickCount": 1})
    if b:
        x, y = at(b)
        pg.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "left"})
    pg.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})


def key(k):
    for t in ("keyDown", "keyUp"):
        pg.send("Input.dispatchKeyEvent", {"type": t, "key": k})


def shot(name):
    if SHOTS:
        open(f"{SHOTS}/{name}.png", "wb").write(base64.b64decode(pg.send("Page.captureScreenshot", {"format": "png"})["data"]))


VIS = "[...document.querySelectorAll('#gr tbody tr')].slice(0,6).filter(r=>r.offsetHeight).map(r=>r.cells[0].textContent).join()"
pick = lambda i, v: pg.eval("(()=>{const s=document.getElementById('%s');s.value='%s';s.dispatchEvent(new Event('change',{bubbles:true}))})()" % (i, v))
try:
    pg = RN.Page(ch, 1280, 800, 1, time.time() + 90)
    pg.send("Page.navigate", {"url": url + "sh/sheet.html"})
    time.sleep(2)
    pg.eval("document.dispatchEvent(new KeyboardEvent('keydown',{key:'m',bubbles:true}))")
    time.sleep(.7)
    mouse(cell("B3"))
    pg.eval("document.getElementById('fl').click()")
    time.sleep(.9)
    check("Filter finds the list around the cell", tab()["filter"] == {"range": "A1:I5", "hide": {}} or tab()["filter"]["range"].startswith("A1:"), tab().get("filter"))
    pg.eval("document.getElementById('fl').click()")
    time.sleep(.8)
    check("a second click takes it off", "filter" not in tab() and pg.eval("document.querySelectorAll('.fb').length") == 0)
    mouse(cell("A1"), cell("F4"))
    pg.eval("document.getElementById('fl').click()")
    time.sleep(.9)
    check("a selection sets the range", tab()["filter"]["range"] == "A1:F4" and pg.eval("document.querySelectorAll('#gr .fb').length") == 6, tab().get("filter"))
    mouse("#gr .fb[data-fc='1']")
    time.sleep(.2)
    check("the funnel lists the values", pg.eval("[...document.querySelectorAll('.fpop label')].map(x=>x.textContent).join()") == "Apples,Figs,Pears")
    pg.eval("(()=>{const x=[...document.querySelectorAll('.fpop label')].find(x=>x.textContent==='Figs').querySelector('input');x.click()})()")
    shot("sheet-filter")
    pg.eval("document.querySelector('.fpop [data-a=ok]').click()")
    time.sleep(.9)
    check("unticked rows are hidden, and it is saved", pg.eval(VIS) == "1,2,4,5,6" and tab()["filter"]["hide"] == {"A": ["Figs"]}, pg.eval(VIS))
    mouse(cell("A2"))
    key("ArrowDown")
    check("the arrow keys step over hidden rows", pg.eval("document.getElementById('nb').value") == "A4")
    mouse(cell("B2"), cell("B4"))
    check("the readout counts only what is shown", "Sum</b> 6" in pg.eval("document.getElementById('stats').innerHTML"), pg.eval("document.getElementById('stats').innerHTML"))
    key("Delete")
    time.sleep(.9)
    check("clearing a selection leaves hidden rows alone", col("B") == [None, 1, None], col("B"))
    pg.eval("document.getElementById('undo').click()")
    time.sleep(.9)
    check("and Undo works with it", col("B") == [4, 1, 2], col("B"))
    pick("rc", "dr")
    time.sleep(.5)
    check("rows with hidden ones between them are not deleted", col("A") == ["Apples", "Figs", "Pears"] and "filter hides" in pg.eval("document.getElementById('toast').textContent"))
    mouse(cell("C2"))
    pick("so", "asc")
    time.sleep(1)
    check("Sort uses the filtered list, formulas included", col("A") == ["Figs", "Pears", "Apples"] and tab()["cells"]["D2"]["c"] == 3 and tab()["cells"]["A1"]["v"] == "Item", col("A"))
    check("and the hidden value stays hidden where it moved", pg.eval(VIS) == "1,3,4,5,6", pg.eval(VIS))
    pg.eval("document.getElementById('undo').click()")
    time.sleep(1)
    check("Undo puts the order back", col("A") == ["Apples", "Figs", "Pears"] and tab()["filter"]["hide"] == {"A": ["Figs"]}, col("A"))
    # paint format
    mouse(cell("A1"))
    pg.eval("document.getElementById('bb').click()")
    time.sleep(.7)
    pick("fm", "#,##0;(#,##0)")
    time.sleep(.7)
    pg.eval("document.getElementById('pf').click()")
    mouse(cell("C2"), cell("D2"))
    time.sleep(.9)
    k = tab()["cells"]
    check("Paint format copies the look and keeps the contents", all(k[x]["s"] == {"b": True} and k[x]["fmt"] == "#,##0;(#,##0)" for x in ("C2", "D2")) and k["C2"]["v"] == 10 and k["D2"]["f"], (k["C2"], k["D2"]))
    mouse(cell("E2"))
    time.sleep(.5)
    check("it is used once", "s" not in tab()["cells"]["E2"])
    mouse(cell("C2"))
    pg.eval("document.getElementById('dp').click()")
    time.sleep(.7)
    check("More decimals changes both parts of the format", tab()["cells"]["C2"]["fmt"] == "#,##0.0;(#,##0.0)", tab()["cells"]["C2"])
    shot("sheet-tools")
    # a read-only copy keeps the filter
    open(lib + "/out.html", "wb").write(EX.export(lib + "/sh", "html").data)
    pg.send("Page.navigate", {"url": url + "out.html"})
    time.sleep(1.5)
    check("the web page export keeps the filter on", pg.eval(VIS) == "1,2,4,5,6" and pg.eval("[...document.querySelectorAll('.fb')].filter(b=>b.offsetWidth).length") == 1, pg.eval(VIS))
finally:
    ch.close()
    shutil.rmtree(pr, ignore_errors=True)
    srv.shutdown()
shutil.rmtree(ws, ignore_errors=True)
print(f"all passed ({ok})")
