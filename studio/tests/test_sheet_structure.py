"""Sheets: insert and delete rows and columns (formulas follow), sort, and the Undo snapshot. Run: python3 -m studio.tests.test_sheet_structure"""
import os
import shutil
import tempfile

from studio import sheet as S

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


def fails(fn, *a, **k):
    try:
        fn(*a, **k)
    except S.SheetError:
        return True
    return False


root = tempfile.mkdtemp(prefix="studio-struct-")
S.scaffold("s", "Structure", root)
f = os.path.join(root, "s")
spec = S.load(f)
t1 = spec["tabs"][0]["name"]
S.add_tab(spec, "Other")
S.set_cells(spec, t1, {"A1": 10, "A2": 20, "A3": 30, "A4": {"f": "SUM(A1:A3)"}, "B1": "keep", "C3": {"f": "A3*2"}})
S.set_cells(spec, "Other", {"A1": {"f": f"'{t1}'!A3+1"}, "B1": {"f": "A1"}})
S.set_cols(spec, t1, {"B": 200, "C": 90})
S.save(f, spec)


def val(tab, ref):
    b = S.book(S.load(f))
    return b.value(tab, ref)


check("the starting sums are right", val(t1, "A4") == 60 and val("Other", "A1") == 31)
out = S.apply_ops(f, [{"op": "insert_rows", "tab": t1, "at": 2, "count": 1}])
sp = S.load(f)
c = sp["tabs"][0]["cells"]
check("inserting a row at 2 moves the cells below it down", "A2" not in c and c["A3"]["v"] == 20 and c["A4"]["v"] == 30)
check("a formula over the range grows with it", c["A5"]["f"] == "SUM(A1:A4)" and val(t1, "A5") == 60)
check("a formula on another tab follows the cell it pointed at", sp["tabs"][1]["cells"]["A1"]["f"] == f"'{t1}'!A4+1" and val("Other", "A1") == 31)
check("the reply carries the full views and the sheet as it was", "views" in out and "prev" in out and out["prev"]["tabs"][0]["cells"]["A4"]["f"] == "SUM(A1:A3)")
S.apply_ops(f, [{"op": "delete_rows", "tab": t1, "at": 2, "count": 1}])
sp = S.load(f)
check("deleting the row again puts everything back", sp["tabs"][0]["cells"]["A4"]["f"] == "SUM(A1:A3)" and sp["tabs"][0]["cells"]["A2"]["v"] == 20)
S.apply_ops(f, [{"op": "delete_rows", "tab": t1, "at": 3, "count": 1}])
sp = S.load(f)
check("the deleted row's cells are gone, and a formula on another tab that pointed at one shows #REF!", "C3" not in sp["tabs"][0]["cells"] and "#REF!" in sp["tabs"][1]["cells"]["A1"]["f"])
check("a range loses only the deleted row", sp["tabs"][0]["cells"]["A3"]["f"] == "SUM(A1:A2)")
S.apply_ops(f, [{"op": "insert_cols", "tab": t1, "at": "B", "count": 1}])
sp = S.load(f)
check("inserting a column moves the cells and the column widths with it", sp["tabs"][0]["cells"]["C1"]["v"] == "keep" and sp["tabs"][0]["cols"].get("C", {}).get("w") == 200 and "B" not in sp["tabs"][0]["cols"])
S.apply_ops(f, [{"op": "delete_cols", "tab": t1, "at": "B", "count": 1}])
check("deleting it brings them back", S.load(f)["tabs"][0]["cells"]["B1"]["v"] == "keep")
check("a bad position is refused", fails(S.apply_ops, f, [{"op": "insert_rows", "tab": t1, "at": 0, "count": 1}]))
check("a huge count is refused", fails(S.apply_ops, f, [{"op": "delete_rows", "tab": t1, "at": 1, "count": 500}]))

# sort
S.save(f, S.load(f))
spec = S.load(f)
S.set_cells(spec, "Other", {"A1": "Name", "B1": "Score", "A2": "Cy", "B2": 5, "A3": "Ann", "B3": 30, "A4": "Bo", "B4": 12, "A5": "Di"})
S.save(f, spec)
S.apply_ops(f, [{"op": "sort", "tab": "Other", "range": "A1:B5", "by": "B", "header": True, "desc": True}])
c = S.load(f)["tabs"][1]["cells"]
check("sorting by a column orders the rows, biggest first, header left alone", [c[f"A{i}"]["v"] for i in (1, 2, 3, 4)] == ["Name", "Ann", "Bo", "Cy"])
check("a row with a blank sort value goes last", c["A5"]["v"] == "Di")
S.apply_ops(f, [{"op": "sort", "tab": "Other", "range": "A2:A5", "by": "A"}])
c = S.load(f)["tabs"][1]["cells"]
check("sorting text is A to Z, ignoring case", [c[f"A{i}"]["v"] for i in (2, 3, 4, 5)] == ["Ann", "Bo", "Cy", "Di"])
check("sorting a range with formulas is refused", fails(S.apply_ops, f, [{"op": "sort", "tab": t1, "range": "A1:A4"}]))
check("sorting one row is refused", fails(S.apply_ops, f, [{"op": "sort", "tab": "Other", "range": "A2:B2"}]))

# undo snapshot
before = S.load(f)
out = S.apply_ops(f, [{"op": "delete_rows", "tab": t1, "at": 1, "count": 2}])
S.apply_ops(f, [{"op": "set_tabs", "tabs": out["prev"]["tabs"]}])
after = S.load(f)
check("the snapshot in the reply puts every tab back exactly", after["tabs"][0]["cells"] == before["tabs"][0]["cells"] and after["tabs"][1]["cells"] == before["tabs"][1]["cells"])
shutil.rmtree(root, ignore_errors=True)
print(f"all passed ({ok})")
