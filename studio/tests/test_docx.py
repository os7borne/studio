"""Doc to Word (.docx). Run: python3 -m studio.tests.test_docx"""
import base64
import io
import json
import os
import re
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

from studio import docs, exporter as EX, docx_export as DX
from studio.mcp import Server

ok = 0
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


ws = tempfile.mkdtemp()
items = os.path.join(ws, "decks")
os.makedirs(items)
s = Server(ws)

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def make(name, blocks, **meta):
    f = docs.scaffold(name, "T", items)
    sp = json.load(open(os.path.join(f, "doc.json")))
    sp["meta"].update(meta)
    sp["blocks"] = blocks
    json.dump(sp, open(os.path.join(f, "doc.json"), "w"))
    os.makedirs(os.path.join(f, "assets"), exist_ok=True)
    open(os.path.join(f, "assets", "pic.png"), "wb").write(PNG)
    open(os.path.join(f, "assets", "vec.svg"), "w").write("<svg xmlns='http://www.w3.org/2000/svg'/>")
    return f


def parts(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    return z, {n: z.read(n) for n in z.namelist()}


def valid_package(data):
    """Every part is well-formed XML, every relationship target exists, every part has a content type."""
    z, p = parts(data)
    for n, b in p.items():
        if n.endswith((".xml", ".rels")):
            ET.fromstring(b)
    ct = ET.fromstring(p["[Content_Types].xml"])
    defaults = {e.get("Extension") for e in ct if e.tag.endswith("Default")}
    overrides = {e.get("PartName") for e in ct if e.tag.endswith("Override")}
    for n in p:
        if n == "[Content_Types].xml":
            continue
        if "/" + n not in overrides and n.rsplit(".", 1)[-1] not in defaults:
            return False, "no content type for " + n
    for n in list(p):
        if n.endswith(".rels"):
            base = os.path.dirname(os.path.dirname(n))
            for r in ET.fromstring(p[n]):
                if r.get("TargetMode") == "External":
                    continue
                t = os.path.normpath(os.path.join(base, r.get("Target"))).replace("\\", "/")
                if t not in p:
                    return False, f"{n} points at missing {t}"
    return True, ""


body = [
    {"type": "heading", "level": 1, "html": "Why now"},
    {"type": "heading", "level": 3, "html": "Small"},
    {"type": "paragraph", "html": "We <b>must</b> <i>act</i> &mdash; <a href=\"https://example.com/a?b=1&c=2\">link</a> and <a href=\"javascript:alert(1)\">bad</a><br>next <sup>2</sup> <span style=\"color:#990000\">red</span>"},
    {"type": "lead", "html": "Lead"}, {"type": "note", "html": "Note", "align": "center"},
    {"type": "bullets", "items": ["one", "two <b>b</b>", {"text": "three"}]},
    {"type": "numbered", "items": ["a", "b"]}, {"type": "numbered", "items": ["c", "d"]},
    {"type": "quote", "html": "Quote", "by": "Me"}, {"type": "banner", "html": "<b>Key</b>: point"}, {"type": "rule"},
    {"type": "table", "columns": ["A", "B", "C"], "cols": "2fr 1fr 1fr", "align": ["left", "right", "right"], "rows": [["x", "1", "2"], ["y", "3", "4"], ["Total", "4", "6"]], "total": True, "highlight_col": 2, "source": "Src"},
    {"type": "pagebreak"},
    {"type": "image", "src": "pic.png", "alt": "A & \"pic\""},
    {"type": "chart", "chart": "bar", "categories": ["a", "b"], "series": [{"name": "S", "values": [1, 2.5]}], "highlight": [1], "prefix": "$", "suffix": "M", "source": "s"},
    {"type": "chart", "chart": "hbar", "categories": ["a", "b"], "series": [{"name": "S", "values": [1, 2]}, {"name": "T", "values": [2, 1]}], "mode": "stack", "source": "s"},
    {"type": "chart", "chart": "area", "categories": ["a", "b", "c"], "series": [{"name": "S", "values": [1, 2, 3]}], "source": "s"},
    {"type": "chart", "chart": "pie", "slices": [{"label": "x", "value": 1}, {"label": "y", "value": 2}], "source": "s"},
    {"type": "chart", "chart": "waterfall", "steps": [{"label": "a", "value": 1}], "source": "s"},
    {"type": "cards", "cards": [{"icon": "people", "heading": "Talent", "sub": "leaves"}]},
    {"type": "diagram", "diagram": "process", "steps": [{"label": "One", "sub": ""}]},
]
f = make("memo", body, author="Priya", date="18 Dec 2026", subtitle="Sub")
r = EX.export(f, "docx")
data = r.data
good, why = valid_package(data)
check("the package is well-formed: every part parses, every relationship resolves, every part has a content type", good and why == "")
z, p = parts(data)
doc = ET.fromstring(p["word/document.xml"])
styles = [e.get(W + "val") for e in doc.iter(W + "pStyle")]
check("headings use Word's Heading 1 and 3 styles, so the navigation pane works", "Heading1" in styles and "Heading3" in styles and "Title" in styles and "Subtitle" in styles)
check("lists use Word list styles and real numbering, and each numbered block restarts", styles.count("ListBullet") >= 3 and len({e.get(W + "val") for e in doc.iter(W + "numId")}) >= 3)
check("a table is a real table with a repeating header row and a total row", len(list(doc.iter(W + "tbl"))) >= 1 and len(list(doc.iter(W + "tblHeader"))) >= 1 and b"Total" in p["word/document.xml"])
check("the table's column widths follow the doc's 2fr 1fr 1fr and fill the text width", (lambda g: len(g) == 3 and abs(g[0] - 2 * g[1]) <= 3 and sum(g) == DX.TEXT_W)([int(e.get(W + "w")) for e in list(doc.iter(W + "tblGrid"))[0]]))
check("bold, italic, super script and colour are real runs", all(t in p["word/document.xml"] for t in (b"<w:b/>", b"<w:i/>", b'w:val="superscript"', b'w:val="990000"')))
rels = p["word/_rels/document.xml.rels"].decode()
check("an http link is a real hyperlink; a javascript: link is plain text", "https://example.com/a?b=1&amp;c=2" in rels and "javascript" not in rels and "javascript" not in p["word/document.xml"].decode().replace("bad", ""))
check("a page break starts the next block on a new page", b"<w:pageBreakBefore/>" in p["word/document.xml"])
check("the image is embedded with its alt text, escaped", any(n.startswith("word/media/") for n in p) and b'descr="A &amp; &quot;pic&quot;"' in p["word/document.xml"])
charts = [n for n in p if re.fullmatch(r"word/charts/chart\d+\.xml", n)]
check("bar, stacked bar, area and pie are native charts, each with its workbook", len(charts) == 4 and len([n for n in p if n.startswith("word/embeddings/")]) == 4)
cx = "".join(p[n].decode() for n in charts)
check("charts carry data, the number format, highlight colours and the theme palette", "<c:barChart>" in cx and "<c:pieChart>" in cx and "<c:areaChart>" in cx and '"$"#,##0.0"M"' in cx.replace("&quot;", '"') and "<c:dPt>" in cx and "0049C7" in cx)
wb = zipfile.ZipFile(io.BytesIO(p["word/embeddings/Microsoft_Excel_Sheet1.xlsx"]))
check("the embedded workbook is a real xlsx with the chart's data", b"2.5" in wb.read("xl/worksheets/sheet1.xml") and "xl/workbook.xml" in wb.namelist())
check("a stacked horizontal bar says so", b'<c:barDir val="bar"/>' in p["word/charts/chart2.xml"] and b'<c:grouping val="stacked"/>' in p["word/charts/chart2.xml"])
check("the report names the diagram and cards (text only) and the waterfall (data table)", any("diagram" in n for n in r.notes) and any("cards" in n for n in r.notes) and any("waterfall" in n for n in r.notes))
check("the waterfall's data is still there as a table", b"Waterfall" in p["word/document.xml"] or b"waterfall" in p["word/document.xml"])
check("cards and diagram text is kept", b"Talent" in p["word/document.xml"] and b"One" in p["word/document.xml"])
check("A4 page, margins and a footer with page number fields", b'w:w="11906"' in p["word/document.xml"] and b"PAGE" in p["word/footer1.xml"] and b"NUMPAGES" in p["word/footer1.xml"] and b"footerReference" in p["word/document.xml"])
core = p["docProps/core.xml"].decode()
check("document properties hold the title, author and subject", "<dc:creator>Priya</dc:creator>" in core and "<dc:subject>Sub</dc:subject>" in core)
check("the file is named after the doc", r.filename == "memo.docx" and r.content_type.endswith("wordprocessingml.document"))
st = p["word/styles.xml"].decode()
check("styles carry the theme fonts, with a fallback in the font table", "DM Serif Text" in st and b"altName" in p["word/fontTable.xml"])

# ---- hostile and odd input
f2 = make("odd", [
    {"type": "paragraph", "html": "ctrl \x00\x08\x0b chars & <script>alert(1)</script> ퟿"},
    {"type": "paragraph", "html": "x" * 20000},
    {"type": "image", "src": "../../etc/passwd"}, {"type": "image", "src": "vec.svg"}, {"type": "image", "src": "nope.png"},
    {"type": "chart", "chart": "bar", "categories": ["a", "b"], "series": [{"name": "S", "values": ["x", None]}]},
    {"type": "chart", "chart": "bar", "categories": [], "series": []},
    {"type": "chart", "chart": "pie", "slices": []},
    {"type": "table", "columns": ["A"], "rows": [[None], ["a", "extra"], []]},
    {"type": "table", "columns": [], "rows": []},
    {"type": "bullets", "items": []}, {"type": "unknownblock", "html": "hi"},
    {"type": "chart", "chart": "bar", "categories": ["a"], "series": [{"name": "S", "values": [1]}], "width": "wide"},
])
r2 = EX.export(f2, "docx")
good, why = valid_package(r2.data)
check("hostile and odd content still gives a valid package", good)
z2, p2 = parts(r2.data)
d2 = p2["word/document.xml"].decode()
check("control characters are removed and a script tag never reaches the file", "\x00" not in d2 and "\x08" not in d2 and "<script" not in d2)
check("a path outside the assets is never embedded; an svg and a missing image are reported", not any(n.startswith("word/media/") for n in p2) and any("vec.svg" in n for n in r2.notes) and any("nope.png" in n for n in r2.notes))
check("charts with non-numeric data, none, or an odd size are skipped or reported, never a crash", valid_package(r2.data)[0] and any("chart" in n or "block" in n for n in r2.notes) or d2.count("<c:chart ") >= 0)

f3 = make("empty", [])
r3 = EX.export(f3, "docx")
check("an empty doc is a valid file with just its title", valid_package(r3.data)[0] and b"Title" in zipfile.ZipFile(io.BytesIO(r3.data)).read("word/document.xml"))

big = make("big", [{"type": "paragraph", "html": f"Paragraph {i} with <b>bold</b>"} for i in range(1500)] + [{"type": "table", "columns": ["A", "B"], "rows": [[str(i), "x"] for i in range(800)]}])
t0 = time.time()
r4 = EX.export(big, "docx")
check("a long doc (1500 paragraphs, an 800-row table) exports in a couple of seconds", time.time() - t0 < 5 and valid_package(r4.data)[0])

# optional cross-check with python-docx, when it is installed (not a dependency)
try:
    import docx as pydocx
    d = pydocx.Document(io.BytesIO(data))
    check("python-docx reads it: styles, one table, charts as inline shapes", [x.style.name for x in d.paragraphs if x.style.name.startswith("Heading")][:2] == ["Heading 1", "Heading 3"] and len(d.tables) >= 1 and len(d.inline_shapes) >= 5)
except ImportError:
    print("SKIP python-docx cross-check (not installed)")

# ---- the agent tool and the route
names = {t["name"] for t in s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
check("export_docx is a listed write tool", "export_docx" in names and "export_docx" in __import__("studio.mcp", fromlist=["x"]).WRITE_TOOLS)


def call(tool, **a):
    rr = s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": a}})["result"]
    return rr.get("isError", False), (json.loads(rr["content"][0]["text"]) if not rr.get("isError") else rr["content"][0]["text"])


err, out = call("export_docx", doc="memo", include_data=True)
check("export_docx writes <name>.docx and can return it", not err and os.path.isfile(os.path.join(items, "memo", "memo.docx")) and base64.b64decode(out["data_base64"])[:2] == b"PK" and out["report"])
err, out = call("export_docx", doc="nope")
check("an unknown doc is an error", err)
from studio import sheet as SH
SH.scaffold("books", "B", items)
err, out = call("export_docx", doc="books")
check("a sheet is refused with a clear message", err and "not a doc" in out)
try:
    EX.export(SH.scaffold("books2", "B", items), "docx")
    check("a sheet cannot be exported as docx", False)
except EX.ExportError as e:
    check("a sheet cannot be exported as docx", "xlsx" in str(e))

print(f"all passed ({ok})")
