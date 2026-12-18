"""Sheets: .xlsx and CSV export and import. Run: python3 -m studio.tests.test_xlsx
If openpyxl happens to be installed, the files are also cross-checked with it (it is not required)."""
import io
import json
import os
import tempfile
import zipfile

from studio import formulas as F, sheet as S, xlsx as X

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


def fails(fn, *a, **k):
    try:
        fn(*a, **k)
    except (X.XlsxError, S.SheetError):
        return True
    return False


tmp = tempfile.mkdtemp()


def write(name, data):
    p = os.path.join(tmp, name)
    open(p, "wb").write(data if isinstance(data, bytes) else data.encode("utf-8"))
    return p


# ---- a sheet that uses everything
spec = S.new_spec("Budget 2027")
S.set_cells(spec, "Sheet1", {"A1": {"v": "Item", "s": {"b": True, "bg": "#FFF2CC"}}, "B1": {"v": "Amount", "s": {"b": True, "al": "right", "color": "#C00000"}},
                             "A2": "Rent", "B2": {"v": 1200.5, "fmt": "$#,##0.00"}, "A3": "Food", "B3": 400, "A4": "Total", "B4": {"f": "SUM(B2:B3)", "fmt": "$#,##0.00"},
                             "C2": True, "C3": {"f": 'IF(B3>300,"high","low")'}, "C4": {"f": "B4/0"}, "D2": {"v": 46374, "fmt": "yyyy-mm-dd"},
                             "E2": {"v": 0.256, "fmt": "0.0%"}, "A5": "  spaced & <tagged> \"quoted\" ", "A6": {"s": {"bg": "#DDEEFF"}}})
S.set_cols(spec, "Sheet1", {"A": 240, "B": 120})
S.set_freeze(spec, "Sheet1", rows=1, cols=1)
S.add_tab(spec, "My Tab")
S.set_cells(spec, "My Tab", {"A1": "=Sheet1!B4*2", "A2": "ünïcödé ✓"})
data = X.export_bytes(spec)

z = zipfile.ZipFile(io.BytesIO(data))
names = set(z.namelist())
check("an xlsx has the parts Excel needs", {"[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/styles.xml", "xl/sharedStrings.xml",
                                            "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"} <= names)
import xml.dom.minidom as md
check("every part is well-formed XML", all(md.parseString(z.read(n)) for n in names))
sx = z.read("xl/worksheets/sheet1.xml").decode()
check("formulas are written with their cached value", '<f>SUM(B2:B3)</f><v>1600.5</v>' in sx and '<f>B4/0</f><v t="e">' not in sx and 't="e"' in sx)
check("a frozen pane and column widths are written", 'state="frozen"' in sx and 'xSplit="1"' in sx and 'ySplit="1"' in sx and 'customWidth="1"' in sx)
check("the workbook recalculates when Excel opens it", "fullCalcOnLoad" in z.read("xl/workbook.xml").decode())

# ---- round trip
back, rep = X.import_xlsx(write("rt.xlsx", data))
bt, bt2 = back["tabs"][0], back["tabs"][1]
check("a round trip keeps tabs, names and the title", [t["name"] for t in back["tabs"]] == ["Sheet1", "My Tab"] and back["meta"]["title"] == "Budget 2027")
check("values and text survive, including awkward characters", bt["cells"]["A2"]["v"] == "Rent" and bt["cells"]["A5"]["v"] == '  spaced & <tagged> "quoted" ' and bt2["cells"]["A2"]["v"] == "ünïcödé ✓")
check("numbers, booleans, dates and percents survive", bt["cells"]["B2"]["v"] == 1200.5 and bt["cells"]["C2"]["v"] is True and bt["cells"]["D2"]["v"] == 46374 and bt["cells"]["E2"]["v"] == 0.256)
check("formulas survive and recalculate", bt["cells"]["B4"]["f"] == "SUM(B2:B3)" and bt["cells"]["B4"]["c"] == 1600.5 and bt2["cells"]["A1"]["f"] == "Sheet1!B4*2" and bt2["cells"]["A1"]["c"] == 3201)
check("an error result survives", bt["cells"]["C4"]["c"] == "#DIV/0!")
check("number formats survive", bt["cells"]["B2"]["fmt"] == "$#,##0.00" and bt["cells"]["D2"]["fmt"] == "yyyy-mm-dd" and bt["cells"]["E2"]["fmt"] == "0.0%")
check("styles survive", bt["cells"]["A1"]["s"] == {"b": True, "bg": "#FFF2CC"} and bt["cells"]["B1"]["s"] == {"b": True, "al": "right", "color": "#C00000"})
check("a styled empty cell survives", bt["cells"]["A6"] == {"s": {"bg": "#DDEEFF"}})
check("widths and frozen panes survive", bt["cols"]["A"]["w"] == 240 and bt["cols"]["B"]["w"] == 120 and bt["freeze"] == {"rows": 1, "cols": 1})
check("a clean file imports with no notes", rep["notes"] == [] and rep["formulas"] == 4 and rep["tabs"] == 2)
check("an export of an import is stable", X.export_bytes(back) and S.check_spec(back)["errors"] != [] and len(S.check_spec(back)["errors"]) == 1)  # only the deliberate B4/0

# ---- other readers agree (only when openpyxl is available)
try:
    import openpyxl
except ImportError:
    openpyxl = None
if openpyxl:
    wb = openpyxl.load_workbook(io.BytesIO(data))
    ws = wb["Sheet1"]
    check("openpyxl opens our file and sees the same cells", ws["A2"].value == "Rent" and ws["B4"].value == "=SUM(B2:B3)" and ws["B2"].number_format == "$#,##0.00"
          and ws["A1"].font.b and ws["A1"].fill.fgColor.rgb == "FFFFF2CC" and ws.freeze_panes == "B2" and abs(ws.column_dimensions["A"].width - 33.57) < 0.1)
    wbv = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    check("openpyxl sees our cached values", wbv["Sheet1"]["B4"].value == 1600.5 and wbv["My Tab"]["A1"].value == 3201)

    # a file made by another program, with things studio cannot carry
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Font, PatternFill
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.workbook.defined_name import DefinedName
    w = openpyxl.Workbook()
    a = w.active
    a.title = "Sales"
    a.append(["Region", "Q1", "Q2"])
    a.append(["North", 10, 20])
    a.append(["South", 30, 40])
    a["D2"] = "=SUM(B2:C2)"
    a["D3"] = "=FOO(B3)"
    a["D4"] = "=XLOOKUP(1,B2:B3,C2:C3)"
    a["E1"] = "=_xlfn.CONCAT(A2,A3)"
    a["A1"].font = Font(bold=True, color="FF0000")
    a["B1"].fill = PatternFill("solid", fgColor="FFEE99")
    a["B2"].number_format = '#,##0.00;[Red]-#,##0.00'
    a["C2"].number_format = '[$€-407]#,##0.00'
    a.merge_cells("F1:G2")
    a.freeze_panes = "A2"
    a.column_dimensions["A"].width = 20
    a.conditional_formatting.add("B2:C3", CellIsRule(operator="greaterThan", formula=["15"], fill=PatternFill("solid", bgColor="FF0000")))
    dv = DataValidation(type="list", formula1='"a,b"')
    a.add_data_validation(dv)
    ch = BarChart()
    ch.add_data(Reference(a, min_col=2, min_row=1, max_row=3, max_col=3))
    a.add_chart(ch, "I2")
    b = w.create_sheet("Hidden one")
    b.sheet_state = "hidden"
    b["A1"] = "x"
    w.create_sheet("Bob's tab")
    w.defined_names["total"] = DefinedName("total", attr_text="Sales!$D$2")
    pth = os.path.join(tmp, "other.xlsx")
    w.save(pth)
    imp, rep = X.import_xlsx(pth)
    t = imp["tabs"][0]
    notes = " | ".join(rep["notes"])
    check("a file from another program imports with its tabs", [x["name"] for x in imp["tabs"]] == ["Sales", "Hidden one", "Bob-s tab"])
    check("its values, formulas and formats come through", t["cells"]["A2"]["v"] == "North" and t["cells"]["D2"]["f"] == "SUM(B2:C2)" and t["cells"]["D2"]["c"] == 30 and t["cells"]["B2"]["fmt"] == "#,##0.00"
          and t["cells"]["C2"]["fmt"] == "€#,##0.00" and t["cells"]["A1"]["s"]["b"] and t["cells"]["A1"]["s"]["color"] == "#FF0000" and t["cells"]["B1"]["s"]["bg"] == "#FFEE99")
    check("a function we lack keeps Excel's value and is reported", "f" not in t["cells"]["D4"] and "XLOOKUP" in notes and "FOO" in notes and "functions studio does not have" in notes)
    check("_xlfn prefixes are removed", t["cells"]["E1"]["f"] == "CONCAT(A2,A3)" and t["cells"]["E1"]["c"] == "NorthSouth")
    check("things we cannot represent are listed, not silently dropped", all(w_ in notes for w_ in ("merged", "conditional formatting", "data validation", "charts", "named ranges", "hidden", "renamed")))
    check("freeze panes and widths from the other program come through", t["freeze"] == {"rows": 1, "cols": 0} and t["cols"]["A"]["w"] == 145)

# ---- shared formulas (what Excel writes when you fill a column down) and other hand-built parts
def mini(sheet_xml, extra=None, shared=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>')
        zf.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="x/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        zf.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + sheet_xml + "</sheetData></worksheet>")
        if shared:
            zf.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' + shared + "</sst>")
        for k, v in (extra or {}).items():
            zf.writestr(k, v)
    return buf.getvalue()


sh = ('<row r="1"><c r="A1"><v>1</v></c><c r="B1"><f t="shared" ref="B1:B3" si="0">A1*2+$A$1</f><v>3</v></c></row>'
      '<row r="2"><c r="A2"><v>2</v></c><c r="B2"><f t="shared" si="0"/><v>5</v></c></row>'
      '<row r="3"><c r="A3"><v>3</v></c><c r="B3"><f t="shared" si="0"/><v>7</v></c></row>')
imp, rep = X.import_xlsx(write("sh.xlsx", mini(sh)))
c = imp["tabs"][0]["cells"]
check("shared formulas are expanded with relative references moved", c["B2"]["f"] == "A2*2+$A$1" and c["B3"]["f"] == "A3*2+$A$1" and c["B3"]["c"] == 7 and rep["notes"] == [])
imp, _ = X.import_xlsx(write("rich.xlsx", mini('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="inlineStr"><is><t>inline</t></is></c><c r="C1" t="b"><v>1</v></c>'
                                               '<c r="D1" t="e"><v>#N/A</v></c><c r="E1" t="str"><v>txt</v></c></row>',
                                               shared='<si><r><t>Hel</t></r><r><t>lo</t></r></si>')))
c = imp["tabs"][0]["cells"]
check("rich text, inline strings, booleans and errors are read", c["A1"]["v"] == "Hello" and c["B1"]["v"] == "inline" and c["C1"]["v"] is True and c["D1"]["v"] == "#N/A" and c["E1"]["v"] == "txt")
imp, rep = X.import_xlsx(write("big.xlsx", mini('<row r="1"><c r="A1"><v>1</v></c><c r="BA1"><v>2</v></c></row><row r="6000"><c r="A6000"><v>3</v></c></row>')))
check("cells beyond the sheet limits are left out and reported", list(imp["tabs"][0]["cells"]) == ["A1"] and "2 cells outside" in " ".join(rep["notes"]))
imp, rep = X.import_xlsx(write("circ.xlsx", mini('<row r="1"><c r="A1"><f>B1</f><v>0</v></c><c r="B1"><f>A1</f><v>0</v></c></row>')))
check("a circular reference imports and shows #CIRC!", imp["tabs"][0]["cells"]["A1"]["c"] == "#CIRC!")
d1904 = mini('<row r="1"><c r="A1" s="1"><v>0</v></c></row>', extra={"xl/styles.xml": '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>'})
imp, rep = X.import_xlsx(write("d1.xlsx", d1904))
check("a date stored in the 1900 system is read as is", imp["tabs"][0]["cells"]["A1"]["v"] == 0 and imp["tabs"][0]["cells"]["A1"]["fmt"] == "yyyy-mm-dd")
# ---- bad and hostile files
evil = mini("", extra={"xl/styles.xml": '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">&b;</styleSheet>'})
check("XML with entities (a billion-laughs attack) is refused", fails(X.import_xlsx, write("evil.xlsx", evil)))
try:
    X.import_xlsx(write("old.xlsx", b"\xd0\xcf\x11\xe0 not a zip"))
    check("an old .xls file is refused with advice", False)
except X.XlsxError as e:
    check("an old .xls file is refused with advice", "xls" in str(e))
nb = io.BytesIO()
with zipfile.ZipFile(nb, "w") as zf:
    zf.writestr("hello.txt", "hi")
check("a zip without a workbook is refused", fails(X.import_xlsx, write("nope.xlsx", nb.getvalue())))
damaged = bytearray(mini('<row r="1"><c r="A1"><v>1</v></c></row>'))
damaged[damaged.index(b"<sheetData>") + 3] ^= 0xFF  # inside the sheet's XML, so its checksum no longer matches
check("a damaged file gives a plain error, not a crash", fails(X.import_xlsx, write("dmg.xlsx", bytes(damaged))))
bomb = io.BytesIO()
with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr("xl/workbook.xml", "<workbook/>")
    zf.writestr("xl/worksheets/big.xml", b"0" * (X.MAX_MEMBER + 1))
check("a file that expands hugely is refused", fails(X.import_xlsx, write("bomb.xlsx", bomb.getvalue())))
check("a workbook with no usable sheet is refused", fails(X.import_xlsx, write("empty.xlsx", mini("").replace(b'Target="worksheets/sheet1.xml"', b'Target="worksheets/missing.xml"'))))

# ---- CSV
csv_text = 'Name,Amount,Share,When,Code,Note\nAda,"1,234.50",12%,2026-12-18,007,=cmd|\' /c calc\'!A1\nBob,5,7.5%,2026-02-30,x,"line\nbreak"\n\n'
spec, rep = X.import_csv(csv_text, "People")
t = spec["tabs"][0]["cells"]
check("CSV: numbers, thousands, percents and ISO dates are typed", t["B2"]["v"] == 1234.5 and t["B2"]["fmt"] == "#,##0.00" and t["B3"]["v"] == 5 and t["C2"]["v"] == 0.12 and t["C2"]["fmt"] == "0%"
      and t["C3"]["fmt"] == "0.0%" and t["D2"]["v"] == 46374 and t["D2"]["fmt"] == "yyyy-mm-dd")
check("CSV: ambiguous things stay text (leading zeros, impossible dates)", t["E2"]["v"] == "007" and t["D3"]["v"] == "2026-02-30" and t["E3"]["v"] == "x")
check("CSV: a cell starting with = stays text and is never a formula", t["F2"]["v"].startswith("=cmd") and "f" not in t["F2"] and S.check_spec(spec)["errors"] == [])
check("CSV: quoted newlines are kept; the header is bold and frozen", t["F3"]["v"] == "line\nbreak" and t["A1"]["s"] == {"b": True} and spec["tabs"][0]["freeze"]["rows"] == 1)
check("CSV: trailing blank lines are ignored and columns get widths", max(F.parse_ref(k)[0] for k in t) == 3 and "A" in spec["tabs"][0]["cols"])
spec, _ = X.import_csv("a;b\n1;2,5\n", "Semi")
check("CSV: a semicolon-separated file is detected", spec["tabs"][0]["cells"]["B1"]["v"] == "b" and spec["tabs"][0]["cells"]["A2"]["v"] == 1)
spec, _ = X.import_csv("1,2\n3,4\n", header=False)
check("CSV without a header row has no bold or frozen row", spec["tabs"][0]["freeze"]["rows"] == 0 and "s" not in spec["tabs"][0]["cells"]["A1"])
p = write("latin.csv", "Ñame,Wert\nJosé,5\n".encode("latin-1"))
spec, _ = X.import_csv(p)
check("CSV: a latin-1 file is read, and its name becomes the title", spec["tabs"][0]["cells"]["A2"]["v"] == "José" and spec["meta"]["title"] == "Latin")
wide = "\n".join(",".join(str(i) for i in range(60)) for _ in range(3))
spec, rep = X.import_csv(wide, header=False)
check("CSV: too many columns are cut and reported", max(F.parse_ref(k)[1] for k in spec["tabs"][0]["cells"]) == 52 and "columns" in " ".join(rep["notes"]))
check("CSV: an empty file is refused", fails(X.import_csv, "\n\n"))

# ---- CSV export
sp = S.new_spec("E")
S.set_cells(sp, "Sheet1", {"A1": "Name", "B1": "Total", "A2": 'say "hi", ok', "B2": {"f": "1000*1.5", "fmt": "#,##0.00"}, "A3": "=1+1", "B3": "-5", "A4": {"v": "=SUM(1)"}})
out = X.export_csv(sp)
check("CSV export applies formats and quotes properly", out.splitlines()[0] == "Name,Total" and '"say ""hi"", ok","1,500.00"' in out)
check("CSV export defuses text that a spreadsheet would run as a formula", "'=SUM(1)" in out and "\n2,-5\n" in out)

# ---- into a folder
ws = tempfile.mkdtemp()
items = os.path.join(ws, "decks")
os.makedirs(items)
spec, _ = X.import_csv("a,b\n1,2\n", "From CSV")
folder = S.create_from_spec("from-csv", spec, items)
check("an import becomes a sheet folder, built and ready", S.is_sheet(folder) and os.path.isfile(os.path.join(folder, "sheet.html")) and os.path.isfile(os.path.join(folder, "comments.json")))
try:
    S.create_from_spec("from-csv", spec, items)
    check("create_from_spec never overwrites", False)
except FileExistsError:
    check("create_from_spec never overwrites", True)
xp = X.export(folder)
check("export writes <name>.xlsx beside the sheet and it re-imports", xp.endswith("from-csv.xlsx") and X.import_xlsx(xp)[0]["tabs"][0]["cells"]["B2"]["v"] == 2)


# ---- notes and print setup
import io as _io, zipfile as _zf
from xml.dom import minidom as _md
sp = S.new_spec("N", "Tab one")
S.add_tab(sp, "Tab two")
S.set_cells(sp, "Tab one", {"B3": {"v": 1}})
cm = [{"blockId": "Tab one!B3", "type": "Question", "text": "Why <1>?", "status": "open", "author": "Dana"},
      {"blockId": "Tab one!A1", "type": "Change", "text": "done one", "status": "done"},
      {"blockId": "Gone!A1", "type": "Change", "text": "no such tab", "status": "open"}]
data = X.export_bytes(sp, cm)
zz = _zf.ZipFile(_io.BytesIO(data))
for nm in zz.namelist():
    if nm.endswith((".xml", ".rels", ".vml")):
        _md.parseString(zz.read(nm))
check("open comments become notes on the right cell; resolved ones and unknown tabs do not", b'ref="B3"' in zz.read("xl/comments1.xml") and b"Why &lt;1&gt;?" in zz.read("xl/comments1.xml")
      and b"done one" not in zz.read("xl/comments1.xml") and not any("comments2" in n for n in zz.namelist()))
check("the note is wired up: legacy drawing, relationships and content types", b"legacyDrawing" in zz.read("xl/worksheets/sheet1.xml") and b"legacyDrawing" not in zz.read("xl/worksheets/sheet2.xml")
      and b"vmlDrawing1.vml" in zz.read("xl/worksheets/_rels/sheet1.xml.rels") and b"comments+xml" in zz.read("[Content_Types].xml") and b"<x:Row>2</x:Row><x:Column>1</x:Column>" in zz.read("xl/drawings/vmlDrawing1.vml"))
check("a workbook without comments has no note parts", not any("comments" in n for n in _zf.ZipFile(_io.BytesIO(X.export_bytes(sp))).namelist()))
check("print setup: landscape, one page wide", b'orientation="landscape"' in zz.read("xl/worksheets/sheet1.xml") and b'fitToWidth="1"' in zz.read("xl/worksheets/sheet1.xml"))

print(f"all passed ({ok})")
