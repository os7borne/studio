"""Sheets: the formula engine, the sheet format, editing, checks, history. Run: python3 -m studio.tests.test_sheets"""
import datetime
import json
import os
import tempfile

from studio import formulas as F, history, sheet

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


def calc(cells, ref="Z1", extra=None):
    """Evaluate one formula in a one-tab book; cells are the other cells ({"A1": 5, ...})."""
    c = {k: ({"f": v[1:]} if isinstance(v, str) and v.startswith("=") else {"v": v}) for k, v in cells.items()}
    return F.Book([{"name": "S", "cells": c}] + (extra or []), today=datetime.date(2026, 12, 18)).value("S", ref)


def f(formula, cells=None, extra=None):
    cs = dict(cells or {})
    cs["Z1"] = "=" + formula
    return calc(cs, "Z1", extra)


# ---- arithmetic and precedence
check("add, multiply and precedence", f("1+2*3") == 7 and f("(1+2)*3") == 9)
check("unary minus binds tighter than ^ as in Excel", f("-2^2") == 4 and f("2^3^2") == 64)
check("percent", f("50%") == 0.5 and f("200*10%") == 20)
check("division gives a float only when needed", f("6/3") == 2 and isinstance(f("6/3"), int) and f("1/4") == 0.25)
check("divide by zero is #DIV/0!", f("1/0") == F.DIV0 and f("5/(2-2)") == F.DIV0)
check("text concatenation with &", f('"a"&"b"&1') == "ab1" and f('"x"&TRUE') == "xTRUE")
check("string with an escaped quote", f('"say ""hi"""') == 'say "hi"')
check("comparisons", f("1<2") is True and f("2<=1") is False and f('"a"="A"') is True and f("1<>2") is True)
check("text sorts after numbers in a comparison", f('"a">5') is True)
check("numeric text coerces in arithmetic", f('"3"+4') == 7 and f('"x"+1') == F.VALUE)
check("a huge power is #NUM! rather than a crash", f("10^400") == F.NUM and f("(-8)^0.5") == F.NUM)

# ---- references
check("cell references and absolute markers", f("A1+$B$1", {"A1": 2, "B1": 3}) == 5)
check("an empty cell counts as 0 in arithmetic and '' in text", f("A1+1") == 1 and f('A1&"x"') == "x")
check("references chain through other formulas", f("B1*2", {"A1": 5, "B1": "=A1+1"}) == 12)
check("a reference to a tab that does not exist is #REF!", f("Nope!A1") == F.REF)
other = [{"name": "My Tab", "cells": {"A1": {"v": 40}, "A2": {"v": 2}}}, {"name": "Costs", "cells": {"B2": {"v": 7}}}]
check("references to other tabs, quoted and plain", f("'My Tab'!A1+Costs!B2", extra=other) == 47 and f("SUM('My Tab'!A1:A2)", extra=other) == 42)
check("tab names are case-insensitive", f("costs!b2", extra=other) == 7)
check("a cell outside the sheet's limits is #REF!", f("A9999") == F.REF)

# ---- circular references
check("a cell that refers to itself is #CIRC!", calc({"A1": "=A1+1"}, "A1") == F.CIRC)
check("a loop between two cells is #CIRC! in both", calc({"A1": "=B1", "B1": "=A1"}, "A1") == F.CIRC and calc({"A1": "=B1", "B1": "=A1"}, "B1") == F.CIRC)
check("a cell that uses a circular one shows the error too", calc({"A1": "=B1", "B1": "=A1", "C1": "=A1+1"}, "C1") == F.CIRC)
chain = {"A1": 1}
chain.update({f"A{i}": f"=A{i - 1}+1" for i in range(2, 301)})
check("a long chain of 300 dependent cells calculates", calc(chain, "A300") == 300)

# ---- aggregate functions
d = {"A1": 10, "A2": 20, "A3": "text", "A4": None, "A5": 30, "B1": True}
check("SUM ignores text and blanks in ranges", f("SUM(A1:A5)", d) == 60)
check("SUM takes direct numbers, numeric text and several ranges", f("SUM(1,2,A1:A2,\"3\")", d) == 36)
check("SUM of text typed directly is #VALUE!", f('SUM("x")') == F.VALUE)
check("SUM does not count booleans in a range", f("SUM(B1:B1)", d) == 0)
check("an error inside a range spreads to SUM", f("SUM(A1:A2)", {"A1": "=1/0", "A2": 2}) == F.DIV0)
check("AVERAGE", f("AVERAGE(A1:A5)", d) == 20 and f("AVERAGE(A3:A4)", d) == F.DIV0)
check("MIN and MAX, and 0 for none", f("MIN(A1:A5)", d) == 10 and f("MAX(A1:A5)", d) == 30 and f("MAX(A3:A4)", d) == 0)
check("COUNT counts numbers, COUNTA counts anything filled", f("COUNT(A1:A5)", d) == 3 and f("COUNTA(A1:A5)", d) == 4)
check("PRODUCT", f("PRODUCT(2,3,4)") == 24)

# ---- logic
check("IF picks a branch", f("IF(1>0,\"yes\",\"no\")") == "yes" and f("IF(1<0,\"yes\")") is False)
check("IF only evaluates the branch it takes", f("IF(TRUE,1,1/0)") == 1 and f("IF(FALSE,1/0,2)") == 2)
check("IFERROR catches errors from anywhere", f("IFERROR(1/0,\"n/a\")") == "n/a" and f("IFERROR(5,0)") == 5 and f("IFERROR(Nope!A1,9)") == 9)
check("IFNA only catches #N/A", f("IFNA(VLOOKUP(9,A1:A2,1,FALSE),\"none\")", {"A1": 1, "A2": 2}) == "none" and f("IFNA(1/0,0)") == F.DIV0)
check("AND, OR, NOT", f("AND(1<2,2<3)") is True and f("OR(1>2,2<3)") is True and f("NOT(TRUE)") is False and f("AND(1<2,1>2)") is False)

# ---- rounding and maths
check("ROUND rounds half away from zero like Excel", f("ROUND(2.675,2)") == 2.68 and f("ROUND(-2.5,0)") == -3 and f("ROUND(1234.5678,-2)") == 1200)
check("ROUNDUP and ROUNDDOWN", f("ROUNDUP(1.21,1)") == 1.3 and f("ROUNDDOWN(1.29,1)") == 1.2)
check("ABS, INT, MOD, SQRT, POWER", f("ABS(-3)") == 3 and f("INT(-1.5)") == -2 and f("MOD(-3,2)") == 1 and f("SQRT(9)") == 3 and f("POWER(2,10)") == 1024)
check("MOD by zero and SQRT of a negative", f("MOD(1,0)") == F.DIV0 and f("SQRT(-1)") == F.NUM)

# ---- conditional sums
sales = {"A1": "north", "A2": "south", "A3": "north", "A4": "East", "B1": 100, "B2": 50, "B3": 25, "B4": 10}
check("SUMIF with text", f('SUMIF(A1:A4,"north",B1:B4)', sales) == 125)
check("SUMIF is case-insensitive and supports wildcards", f('SUMIF(A1:A4,"east",B1:B4)', sales) == 10 and f('SUMIF(A1:A4,"n*",B1:B4)', sales) == 125)
check("SUMIF with a comparison on the same range", f('SUMIF(B1:B4,">=50")', sales) == 150)
check("COUNTIF and AVERAGEIF", f('COUNTIF(A1:A4,"north")', sales) == 2 and f('COUNTIF(B1:B4,"<>10")', sales) == 3 and f('AVERAGEIF(A1:A4,"north",B1:B4)', sales) == 62.5)
check("COUNTIF with a cell as the criterion", f("COUNTIF(A1:A4,A2)", sales) == 1)
check("AVERAGEIF with no match is #DIV/0!", f('AVERAGEIF(A1:A4,"west",B1:B4)', sales) == F.DIV0)

# ---- lookups
tbl = {"A1": "apple", "B1": 3, "A2": "pear", "B2": 5, "A3": "plum", "B3": 8}
check("VLOOKUP exact", f('VLOOKUP("pear",A1:B3,2,FALSE)', tbl) == 5)
check("VLOOKUP is case-insensitive", f('VLOOKUP("PLUM",A1:B3,2,0)', tbl) == 8)
check("VLOOKUP not found is #N/A, bad column is #REF!", f('VLOOKUP("fig",A1:B3,2,FALSE)', tbl) == F.NA and f('VLOOKUP("pear",A1:B3,3,FALSE)', tbl) == F.REF)
nums = {"A1": 10, "B1": "low", "A2": 20, "B2": "mid", "A3": 30, "B3": "high"}
check("VLOOKUP approximate takes the largest value not above the key", f("VLOOKUP(25,A1:B3,2)", nums) == "mid" and f("VLOOKUP(5,A1:B3,2)", nums) == F.NA)
check("INDEX with row and column", f("INDEX(A1:B3,2,2)", nums) == "mid" and f("INDEX(A1:A3,3)", nums) == 30 and f("INDEX(A1:B3,4,1)", nums) == F.REF)
check("MATCH exact and approximate", f('MATCH("pear",A1:A3,0)', tbl) == 2 and f("MATCH(25,A1:A3,1)", nums) == 2 and f("MATCH(99,A1:A3,0)", nums) == F.NA)
check("INDEX with MATCH", f('INDEX(B1:B3,MATCH("plum",A1:A3,0))', tbl) == 8)

# ---- text
check("CONCAT, LEFT, RIGHT, MID, LEN", f('CONCAT("a",1,"b")') == "a1b" and f('LEFT("hello",2)') == "he" and f('RIGHT("hello",3)') == "llo"
      and f('MID("hello",2,3)') == "ell" and f('LEN("hello")') == 5 and f('LEFT("hello")') == "h")
check("UPPER, LOWER, TRIM", f('UPPER("a")') == "A" and f('LOWER("A")') == "a" and f('TRIM("  a   b ")') == "a b")
check("VALUE converts text", f('VALUE("12.5")') == 12.5 and f('VALUE("abc")') == F.VALUE)
check("ISBLANK, ISNUMBER, ISTEXT, ISERROR", f("ISBLANK(A1)") is True and f("ISNUMBER(A2)", {"A2": 1}) is True and f("ISTEXT(A2)", {"A2": "x"}) is True and f("ISERROR(1/0)") is True and f("ISERROR(1)") is False)
check("numbers in text show tidily", f('"n="&(0.1+0.2)') == "n=0.3" and f('"n="&10') == "n=10")

# ---- dates
check("DATE, YEAR, MONTH, DAY", f("DATE(2026,12,18)") == 46374 and f("YEAR(DATE(2026,12,18))") == 2026 and f("MONTH(DATE(2026,12,18))") == 12 and f("DAY(DATE(2026,12,18))") == 18)
check("DATE rolls months over", f("MONTH(DATE(2026,14,1))") == 2 and f("YEAR(DATE(2026,14,1))") == 2027)
check("TODAY is today's date serial", f("TODAY()") == 46374 and f("TODAY()-DATE(2026,12,1)") == 17)

# ---- number formats
check("fmt: General", F.fmt_value(3) == "3" and F.fmt_value(0.5) == "0.5" and F.fmt_value(1 / 3) == "0.3333333333")
check("fmt: fixed decimals and thousands", F.fmt_value(1234.5, "0.00") == "1234.50" and F.fmt_value(1234567, "#,##0") == "1,234,567" and F.fmt_value(1234.567, "#,##0.00") == "1,234.57")
check("fmt: percent", F.fmt_value(0.256, "0%") == "26%" and F.fmt_value(0.2567, "0.0%") == "25.7%")
check("fmt: currency prefix and negatives", F.fmt_value(1234.5, "$#,##0.00") == "$1,234.50" and F.fmt_value(-1234.5, "$#,##0.00") == "-$1,234.50")
check("fmt: a suffix and a rounding that lands on zero", F.fmt_value(12, '0" kg"') == "12 kg" and F.fmt_value(-0.001, "0.00") == "0.00")
check("fmt: dates", F.fmt_value(46374, "yyyy-mm-dd") == "2026-12-18" and F.fmt_value(46374, "dd mmm yyyy") == "18 Dec 2026")
check("fmt: text and errors pass through", F.fmt_value("hi", "0.00") == "hi" and F.fmt_value(F.DIV0) == "#DIV/0!" and F.fmt_value(True) == "TRUE" and F.fmt_value(None) == "")
check("TEXT uses the same formats", f('TEXT(1234.5,"#,##0.00")') == "1,234.50" and f('TEXT(0.25,"0%")') == "25%")

# ---- bad formulas
check("an unknown function is #NAME?", f("FOO(1)") == F.NAME)
check("a malformed formula is #NAME? rather than a crash", calc({"A1": "=1+"}, "A1") == F.NAME and calc({"A1": "=(1"}, "A1") == F.NAME and calc({"A1": "=1 2"}, "A1") == F.NAME)
check("an unknown plain word is an error, not a value", calc({"A1": "=hello"}, "A1") == F.NAME)
check("a formula cannot run code", f('__import__("os")') == F.NAME and calc({"A1": "=open(\"/etc/passwd\")"}, "A1") == F.NAME)

# ================================================================== the sheet format
spec = sheet.new_spec("Budget")
sheet.set_cells(spec, "Sheet1", {"A1": "Rent", "B1": 1200, "A2": "Food", "B2": 400.5, "A3": "Total", "B3": "=SUM(B1:B2)"})
sheet.recalc(spec)
t = spec["tabs"][0]
check("a formula cell stores the computed value as c", t["cells"]["B3"]["f"] == "SUM(B1:B2)" and t["cells"]["B3"]["c"] == 1600.5 and "v" not in t["cells"]["B3"])
check("computed() reads a value", sheet.computed(spec, "Sheet1", "b3") == 1600.5)
check("a text value starting with = is a formula, plain text is not", sheet.set_cells(spec, "Sheet1", {"C1": "=B1*2", "C2": "x=y"}) == 2 and t["cells"]["C1"]["f"] == "B1*2" and t["cells"]["C2"]["v"] == "x=y")
check("setting a cell to null or empty text clears it", sheet.set_cells(spec, "Sheet1", {"C1": None, "C2": ""}) == 2 and "C1" not in t["cells"] and "C2" not in t["cells"])
sheet.set_cells(spec, "Sheet1", {"B1": {"fmt": "$#,##0", "s": {"b": True, "bg": "#FFF2CC", "al": "right"}}})
check("an object sets format and style without losing the value", t["cells"]["B1"]["v"] == 1200 and t["cells"]["B1"]["fmt"] == "$#,##0" and t["cells"]["B1"]["s"]["bg"] == "#FFF2CC")
sheet.set_cells(spec, "Sheet1", {"B1": 1300})
check("changing a value keeps its format", t["cells"]["B1"]["fmt"] == "$#,##0" and t["cells"]["B1"]["v"] == 1300)


def fails(fn, *a):
    try:
        fn(*a)
    except sheet.SheetError:
        return True
    return False


check("a bad cell reference is refused", fails(sheet.set_cells, spec, "Sheet1", {"ZZZ1": 1}) and fails(sheet.set_cells, spec, "Sheet1", {"A0": 1}) and fails(sheet.set_cells, spec, "Sheet1", {"A5001": 1}))
check("a malformed formula is refused when it is set", fails(sheet.set_cells, spec, "Sheet1", {"D1": "=1+"}) and "D1" not in t["cells"])
check("an unknown style or colour is refused", fails(sheet.set_cells, spec, "Sheet1", {"D1": {"s": {"font": "x"}}}) and fails(sheet.set_cells, spec, "Sheet1", {"D1": {"s": {"bg": "red"}}}))
check("an unknown tab is refused with the tab names", fails(sheet.set_cells, spec, "Nope", {"A1": 1}))
check("a list or object as a value is refused", fails(sheet.set_cells, spec, "Sheet1", {"D1": [1, 2]}))
check("empty cells is refused", fails(sheet.set_cells, spec, "Sheet1", {}))
check("set_range pastes a table", sheet.set_range(spec, "Sheet1", "E2", [["a", "b"], [1, "=E3*2"], [2, 3]]) == 6 and t["cells"]["F3"]["f"] == "E3*2" and sheet.computed(spec, "Sheet1", "F3") == 2)
check("set_range refuses to run off the sheet", fails(sheet.set_range, spec, "Sheet1", "AZ1", [[1, 2]]))
sheet.set_cols(spec, "Sheet1", {"A": 200})
sheet.set_freeze(spec, "Sheet1", rows=1)
check("column widths and frozen rows are kept", t["cols"]["A"]["w"] == 200 and t["freeze"]["rows"] == 1 and fails(sheet.set_cols, spec, "Sheet1", {"A": 5}) and fails(sheet.set_freeze, spec, "Sheet1", 99, 0))

# ---- tabs
sheet.add_tab(spec, "Costs")
check("tabs can be added, in position", [x["name"] for x in spec["tabs"]] == ["Sheet1", "Costs"] and sheet.add_tab(spec, "Mid", after="Sheet1") and [x["name"] for x in spec["tabs"]] == ["Sheet1", "Mid", "Costs"])
check("tab ids stay unique", len({x["id"] for x in spec["tabs"]}) == 3)
check("a duplicate or illegal tab name is refused", fails(sheet.add_tab, spec, "costs") and fails(sheet.add_tab, spec, "a:b") and fails(sheet.add_tab, spec, ""))
sheet.set_cells(spec, "Costs", {"A1": "=Sheet1!B3*2"})
check("a formula can use another tab", sheet.computed(spec, "Costs", "A1") == 3401)
sheet.remove_tab(spec, "Mid")
check("a tab can be removed, but not the last one", [x["name"] for x in spec["tabs"]] == ["Sheet1", "Costs"] and (sheet.remove_tab(spec, "Costs") or True) and fails(sheet.remove_tab, spec, "Sheet1"))

# ---- reading
spec = sheet.new_spec("R")
sheet.set_cells(spec, "Sheet1", {"A1": "n", "B1": 1234.5, "A2": "x", "B2": "=B1*2"})
sheet.set_cells(spec, "Sheet1", {"B1": {"fmt": "#,##0.00"}})
rows = sheet.read_range(spec, "Sheet1", "A1:B2")
check("read_range gives values, shown text and formulas", rows[0][1]["text"] == "1,234.50" and rows[1][1]["value"] == 2469 and rows[1][1]["f"] == "=B1*2" and rows[1][0]["value"] == "x")
check("read_range refuses a bad or huge range", fails(sheet.read_range, spec, "Sheet1", "A1:ZZ9") and fails(sheet.read_range, spec, "Sheet1", "A1:AZ5000"))

# ---- checks
spec = sheet.new_spec("C")
sheet.set_cells(spec, "Sheet1", {"A1": "1,200", "A2": "=1/0", "A3": "=FOO(1)", "A4": "=B4", "B4": "=A4", "A5": 5, "A6": "=A5*2"})
issues = sheet.check_spec(spec)
texts = " | ".join(i["text"] for i in issues["errors"])
check("check reports errors with where they are", "#DIV/0!" in texts and "unknown function FOO" in texts and "#CIRC!" in texts and issues["errors"][0]["where"].startswith("Sheet1!"))
check("check warns about numbers stored as text", any("stored as text" in w["text"] and w["where"] == "Sheet1!A1" for w in issues["warnings"]))
check("a clean sheet has no errors", sheet.check_spec(sheet.new_spec("ok"))["errors"] == [] and sheet.check_spec(spec)["errors"] != [])
dsc = sheet.describe_spec(spec)
check("describe counts cells, formulas and errors", dsc["formulas"] == 5 and dsc["errors"] >= 4 and dsc["tabs"][0]["rows"] == 6)

# ================================================================== files and history
ws = tempfile.mkdtemp()
items = os.path.join(ws, "decks")
os.makedirs(items)
folder = sheet.scaffold("budget", "Household budget", items)
check("scaffold writes sheet.json, comments and a built page", os.path.isfile(os.path.join(folder, "sheet.json")) and os.path.isfile(os.path.join(folder, "sheet.html")) and os.path.isfile(os.path.join(folder, "comments.json")))
check("a new sheet has a header row and frozen first row", sheet.load(folder)["tabs"][0]["freeze"]["rows"] == 1 and sheet.load(folder)["tabs"][0]["cells"]["A1"]["v"] == "Item")
try:
    sheet.scaffold("budget", "x", items)
    check("scaffold refuses an existing name", False)
except FileExistsError:
    check("scaffold refuses an existing name", True)
check("scaffold refuses an unknown layout", fails(sheet.scaffold, "x2", "x", items, "nope") and not os.path.exists(os.path.join(items, "x2")))
spec = sheet.load(folder)
sheet.set_cells(spec, "Sheet1", {"A2": "Rent", "B2": 1200, "A3": "Food", "B3": 400, "A4": "Total", "B4": "=SUM(B2:B3)"})
sheet.save(folder, spec)
html_out = open(os.path.join(folder, "sheet.html"), encoding="utf-8").read() if sheet.build(folder) else ""
check("build recalculates and writes a readable page", "1600" in html_out and "Household budget" in html_out and "SHEETDATA" in html_out)
check("saving stores computed values for later export", json.load(open(os.path.join(folder, "sheet.json")))["tabs"][0]["cells"]["B4"]["c"] == 1600)
check("the page escapes text", "<script>x</script>" not in (lambda s: (sheet.set_cells(s, "Sheet1", {"A9": "<script>x</script>"}), sheet.render_html(s))[1])(sheet.load(folder)))
check("describe and check work on a folder", sheet.describe(folder)["stats"]["formulas"] == 1 and sheet.check(folder)["errors"] == [])

history.record(folder, "tester", "person", "created", "Created the sheet")
spec = sheet.load(folder)
sheet.set_cells(spec, "Sheet1", {"B2": 9999})
sheet.save(folder, spec)
sheet.build(folder)
history.record(folder, "tester", "person", "edit", "Changed the rent")
check("history keeps a copy of sheet.json", all(e["snap"] for e in history.entries(folder)) and os.path.isfile(os.path.join(folder, ".history", history.entries(folder)[0]["id"], "sheet.json.gz")))
history.restore(folder, history.entries(folder)[0]["id"], "tester")
check("restoring a version brings the old values back and rebuilds", sheet.computed(sheet.load(folder), "Sheet1", "B2") == 1200 and "1200" in open(os.path.join(folder, "sheet.html"), encoding="utf-8").read())
check("a sheet is recognised as a sheet and not a doc", sheet.is_sheet(folder) and not os.path.isfile(os.path.join(folder, "doc.json")))
open(os.path.join(folder, "sheet.json"), "w").write("{")
try:
    sheet.load(folder)
    check("a broken sheet.json is reported, not silently loaded", False)
except ValueError:
    check("a broken sheet.json is reported, not silently loaded", True)

# ---- robustness: nonsense never crashes the engine, and a big sheet stays quick
import random
import time
random.seed(7)
alpha = 'ABC123()+-*/^&%=<>,:"! $.\'SUMIFVLOOKUP TRUE'
crashed = 0
for _ in range(5000):
    junk = "".join(random.choice(alpha) for _ in range(random.randint(1, 25)))
    try:
        F.Book([{"name": "S", "cells": {"A1": {"v": 1}, "A2": {"f": junk}}}]).value("S", "A2")
    except Exception:  # noqa: BLE001
        crashed += 1
check("5000 random junk formulas never raise", crashed == 0)
big = {}
for r in range(1, 1001):
    big[f"A{r}"] = {"v": r}
    big[f"B{r}"] = {"f": f"SUM(A1:A{min(r, 300)})*2"}
t0 = time.time()
bk = F.Book([{"name": "S", "cells": big}])
last = [bk.value("S", f"B{r}") for r in range(1, 1001)][-1]
check("a thousand formulas over hundreds of cells calculate quickly", last == 90300 and time.time() - t0 < 3)


# ---- the browser's edits
d4 = os.path.join(items, "ops")
sheet.scaffold("ops", "Ops", items)
r = sheet.apply_ops(d4, [{"op": "cells", "tab": "Sheet1", "cells": {"A1": 2, "A2": "=A1*3", "B1": {"v": "hi", "s": {"b": True}}}}])
check("apply_ops returns changed cells with shown values", r["changes"]["Sheet1"]["A2"]["t"] == "6" and r["changes"]["Sheet1"]["B1"]["s"] == {"b": True})
r = sheet.apply_ops(d4, [{"op": "cells", "tab": "Sheet1", "cells": {"A1": 10}}])
check("only the cells whose shown value changed are returned", set(r["changes"]["Sheet1"]) == {"A1", "A2"})
check("a bad op saves nothing", fails(sheet.apply_ops, d4, [{"op": "cells", "tab": "Sheet1", "cells": {"C1": 5}}, {"op": "nope"}]) and "C1" not in sheet.load(d4)["tabs"][0]["cells"])
check("an empty or oversized op list is refused", fails(sheet.apply_ops, d4, []) and fails(sheet.apply_ops, d4, [{"op": "cols", "tab": "Sheet1", "widths": {"A": 90}}] * 51))
sheet.apply_ops(d4, [{"op": "add_tab", "name": "Data"}])
sheet.apply_ops(d4, [{"op": "cells", "tab": "Data", "cells": {"A1": 7}}, {"op": "cells", "tab": "Sheet1", "cells": {"A3": "=Data!A1+1", "A4": "='Data'!A1*2", "A5": '="Data!A1"'}}])
r = sheet.apply_ops(d4, [{"op": "rename_tab", "name": "Data", "to": "Big numbers"}])
sp = sheet.load(d4)
fs = {k: v["f"] for k, v in sp["tabs"][0]["cells"].items() if "f" in v}
check("renaming a tab rewrites formulas that use it, not text that mentions it", fs["A3"] == "'Big numbers'!A1+1" and fs["A4"] == "'Big numbers'!A1*2" and fs["A5"] == '"Data!A1"')
check("and the values still calculate", [t for t in r["views"] if t["name"] == "Sheet1"][0]["cells"]["A3"]["t"] == "8")
check("renaming to an existing or invalid name is refused", fails(sheet.apply_ops, d4, [{"op": "rename_tab", "name": "Big numbers", "to": "sheet1"}]) and fails(sheet.apply_ops, d4, [{"op": "rename_tab", "name": "Big numbers", "to": "a/b"}]))
sheet.apply_ops(d4, [{"op": "cols", "tab": "Sheet1", "widths": {"A": 150}}, {"op": "freeze", "tab": "Sheet1", "rows": 1, "cols": 1}])
t0_ = sheet.load(d4)["tabs"][0]
check("widths and freeze apply", t0_["cols"]["A"]["w"] == 150 and t0_["freeze"] == {"rows": 1, "cols": 1})
check("removing a tab sends back every view", len(sheet.apply_ops(d4, [{"op": "remove_tab", "name": "Big numbers"}])["views"]) == 1)
check("the saved page has the grid and is rebuilt", "SHEETDATA" in open(os.path.join(d4, "sheet.html"), encoding="utf-8").read())


# ---- venture layouts
from studio import sheetlayouts as VL
for lay, tabs in (("sheet-cap-table", ["Cap table", "New round"]), ("sheet-returns", ["Returns", "Sensitivity"])):
    d5 = sheet.scaffold("lay-" + lay, "T", items, lay)
    sp5 = sheet.load(d5)
    check(f"{lay}: tabs, no errors, and empty inputs calculate without errors", [t["name"] for t in sp5["tabs"]] == tabs and sheet.check_spec(sp5)["errors"] == []
          and not any(c.get("e") for t in sheet.view(sp5)["tabs"] for c in t["cells"].values()))
dm = sheet.view(VL.demo())
cv = {t["name"]: t["cells"] for t in dm["tabs"]}
check("the demo cap table adds up", cv["Cap table"]["G12"]["t"] == "100.0%" and cv["Cap table"]["B14"]["t"].startswith("OK"))
check("the demo round and returns flow through", cv["New round"]["B9"]["t"] == "20.0%" and cv["Returns"]["B19"]["t"].startswith("OK") and cv["Returns"]["C14"]["t"] == "3.85x"
      and not any(c.get("e") for cells in cv.values() for c in cells.values()))


fl = F.function_list()
check("the function list for autocomplete covers every function, each with arguments and a description", {x[0] for x in fl} == set(F.FUNCS) | set(F.LAZY) and all(x[2] for x in fl if x[0] != "TODAY") and len(fl) == len(set(x[0] for x in fl))
      and sheet.view(sheet.new_spec())["fns"] == fl)

_sp = sheet.new_spec()
_sp["tabs"][0]["cells"] = {"A1": {"v": 10}, "A2": {"v": 5}, "A3": {"f": "A1/4"}, "A4": {"f": "A1&\"x\""}, "A5": {"f": "1/0"}}
_cv = sheet.view(_sp)["tabs"][0]["cells"]
check("a formula that gives a number also sends the number itself, so a selection adds up from real values, not rounded text", _cv["A3"].get("x") == 2.5 and _cv["A3"].get("n") == 1)
check("constants, text and error results do not carry it", "x" not in _cv["A1"] and "x" not in _cv["A4"] and "x" not in _cv["A5"])

print(f"all passed ({ok})")
