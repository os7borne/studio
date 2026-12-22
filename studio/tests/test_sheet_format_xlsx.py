"""Underline, wrap text and borders survive an Excel round trip. Run: python3 -m studio.tests.test_sheet_format_xlsx"""
import os
import tempfile

from studio import sheet as S, xlsx as X

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


spec = S.new_spec("Format round trip")
tab = spec["tabs"][0]["name"]
S.set_cells(spec, tab, {"A1": "Underlined", "A2": "Wrapped words here", "A3": "Boxed", "A4": "Top only", "A5": 1234.5})
S.format_range(spec, tab, "A1", style={"u": True})
S.format_range(spec, tab, "A2", style={"wrap": True, "al": "center"})
S.format_range(spec, tab, "A3", style={"bd": "lrtb"})
S.format_range(spec, tab, "A4", style={"bd": "tb", "b": True})
S.format_range(spec, tab, "A5", fmt="#,##0.000")
try:
    S.format_range(spec, tab, "A1", style={"bd": "x"})
    check("a bad border value is refused", False)
except S.SheetError:
    check("a bad border value is refused", True)
data = X.export_bytes(spec)
path = os.path.join(tempfile.mkdtemp(prefix="studio-fx-"), "f.xlsx")
open(path, "wb").write(data)
back, report = X.import_xlsx(path)
cells = back["tabs"][0]["cells"]
check("underline comes back", cells["A1"]["s"].get("u") is True)
check("wrap and alignment come back", cells["A2"]["s"].get("wrap") is True and cells["A2"]["s"].get("al") == "center")
check("a box border comes back", cells["A3"]["s"].get("bd") == "lrtb")
check("top and bottom borders come back, with bold", cells["A4"]["s"].get("bd") == "tb" and cells["A4"]["s"].get("b") is True)
check("a three-decimal number format comes back", cells["A5"].get("fmt") == "#,##0.000")
try:
    import openpyxl  # optional cross-check
    wb = openpyxl.load_workbook(path)
    ws = wb.active
    check("openpyxl sees the underline, wrap and border", ws["A1"].font.u == "single" and ws["A2"].alignment.wrap_text and ws["A3"].border.left.style == "thin")
except ImportError:
    pass
print(f"all passed ({ok})")
