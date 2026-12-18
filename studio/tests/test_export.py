"""Exports: Markdown and self-contained HTML for decks, docs and sheets. Run: python3 -m studio.tests.test_export"""
import base64
import json
import os
import re
import tempfile

from studio import docs, exporter as EX, sheet as SH
from studio.mcp import Server

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


def fails(fn, *a):
    try:
        fn(*a)
    except Exception:  # noqa: BLE001
        return True
    return False


ws = tempfile.mkdtemp()
items = os.path.join(ws, "decks")
os.makedirs(items)
s = Server(ws)


def call(tool, **a):
    r = s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": a}})["result"]
    return r.get("isError", False), (json.loads(r["content"][0]["text"]) if not r.get("isError") else r["content"][0]["text"])


# ---- a doc
f = docs.scaffold("memo", "Board & memo", items)
spec = json.load(open(os.path.join(f, "doc.json")))
spec["blocks"] = [
    {"type": "heading", "level": 2, "html": "Why now"},
    {"type": "paragraph", "html": "We <b>must</b> act &mdash; see <a href=\"https://example.com/x\">the data</a>.<br>Second line."},
    {"type": "bullets", "items": ["one", "two | pipe"]},
    {"type": "numbered", "items": ["first", "second"]},
    {"type": "quote", "html": "A good line.", "by": "Someone"},
    {"type": "table", "columns": ["Item", "Value"], "rows": [["A", "1"], ["B|C", "2"]]},
    {"type": "chart", "chart": "bar", "categories": ["2024", "2025"], "series": [{"name": "Revenue", "values": [10, 20]}], "prefix": "$", "suffix": "M"},
    {"type": "image", "src": "pic.png", "alt": "A picture"},
]
json.dump(spec, open(os.path.join(f, "doc.json"), "w"))
os.makedirs(os.path.join(f, "assets"), exist_ok=True)
open(os.path.join(f, "assets", "pic.png"), "wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="))
r = EX.export(f, "md")
md = r.data.decode()
check("doc markdown has the title, headings, formatting and links", md.startswith("# Board & memo") and "### Why now" in md and "We **must** act" in md and "[the data](https://example.com/x)" in md and "Second line." in md)
check("lists, quotes and tables are Markdown", "- one" in md and "- two | pipe" in md and "1. first" in md and "> A good line." in md and "| Item | Value |" in md and "B\\|C" in md)
check("a chart becomes a data table", "| 2025 | $20M |" in md and "*Bar chart*" in md)
check("an image is referenced and reported", "![A picture](assets/pic.png)" in md and any("pic.png" in n for n in r.notes))
check("the file is named after the item", r.filename == "memo.md" and r.content_type.startswith("text/markdown"))

# ---- html: one file
h = EX.export(f, "html")
page = h.data.decode()
check("html is one file: the image is embedded", "data:image/png;base64," in page and 'src="assets/pic.png"' not in page)
check("html is read-only (static flag) and keeps the doc's content", "const STUDIO_STATIC=true" in page and "Why now" in page and page.count("<script>") >= 1)
check("html says what it could not do", any("fonts" in n for n in h.notes))
check("the page title is escaped", "<title>Board &amp; memo" in page)

# files outside the folder are never embedded
secret = os.path.join(ws, "secret.txt")
open(secret, "w").write("TOPSECRET")
notes = []
evil = EX.inline_assets('<img src="../../secret.txt"><img src="../secret.txt"><a href="/etc/passwd"><img src="assets/../../secret.txt">', f, notes)
check("inlining never reaches outside the item folder", "TOPSECRET" not in base64.b64decode("".join(re.findall(r"base64,([A-Za-z0-9+/=]+)", evil)) or "") .decode("latin-1") and "base64" not in evil)
check("a symlink out of the folder is not embedded either", (lambda: (os.symlink(secret, os.path.join(f, "assets", "link.png")), "base64" not in EX.inline_assets('<img src="assets/link.png">', f, []))[1])())


# ---- raw html blocks: style and script never leak; definition lists read as "Term: text"
fh = make_h = docs.scaffold("rawhtml", "R", items)
sp = json.load(open(os.path.join(fh, "doc.json")))
sp["blocks"] = [{"type": "html", "html": "<style>.a{color:red}</style><script>evil()</script>"},
                {"type": "html", "html": "<dl><dt>Type</dt><dd>blog-post</dd><dt>Status</dt><dd><b>draft</b></dd></dl><ul><li>x</li></ul>"}]
json.dump(sp, open(os.path.join(fh, "doc.json"), "w"))
md = EX.export(fh, "md").data.decode()
check("raw html blocks: style and script are dropped, definition lists become Term: text", "color:red" not in md and "evil" not in md and "**Type**: blog-post" in md and "**Status**: **draft**" in md and "- x" in md)
sp = json.load(open(os.path.join(f, "doc.json")))

# ---- a deck: text from any layout, saved edits applied
d = os.path.join(items, "pitch")
os.makedirs(os.path.join(d, "assets"))
deck = {"meta": {"title": "Pitch", "theme": "default", "home": "summary", "output": "deck.html"},
        "cover": {"layout": "cover", "props": {"title": "The <i>big</i> pitch", "subtitle": "Series A<br>Jo"}},
        "sections": [{"tag": "STRATEGY", "name": "Strategy"}],
        "slides": [{"id": "summary", "tag": "SUMMARY", "label": "Summary", "title": "Why we win", "layout": "summary", "props": {"banner": "Trust first.", "rows": [{"icon": "shield", "section": "STRATEGY", "text": "Two customers"}]}},
                   {"id": "market", "section": "STRATEGY", "label": "Market", "title": "A messy market", "layout": "blocks",
                    "props": {"blocks": [{"type": "cards", "cards": [{"icon": "people", "size": 1, "mark": "x", "heading": "Talent leaves", "sub": "Hard to hire"}]},
                                         {"type": "chart", "chart": "pie", "slices": [{"label": "Retail", "value": 46}, {"label": "Funds", "value": 54}], "suffix": "%"}]}}]}
json.dump(deck, open(os.path.join(d, "deck.json"), "w"))
json.dump({"summary:1": {"o": "Trust first.", "h": "Trust <b>first</b>, then scale."}}, open(os.path.join(d, "edits.json"), "w"))
r = EX.export(d, "md")
md = r.data.decode()
check("deck markdown: cover, numbered slide titles, sections", md.startswith("# The *big* pitch") and "Series A" in md and "## 1. Why we win" in md and "## 2. A messy market" in md and "*STRATEGY*" in md)
check("deck markdown: cards and rows read as text, icon names do not leak", "**Talent leaves**: Hard to hire" in md and "**STRATEGY**: Two customers" in md and "shield" not in md and "people" not in md and "- x" not in md)
check("deck markdown: saved text edits are applied and reported", "Trust **first**, then scale." in md and "Trust first." not in md and any("edit" in n for n in r.notes))
check("deck markdown: a pie chart is a table", "| Retail | 46% |" in md)

# ---- a sheet
sd = SH.scaffold("books", "Books", items)
sp = SH.load(sd)
SH.set_cells(sp, "Sheet1", {"A2": "Rent", "B2": {"v": 1200, "fmt": "$#,##0"}, "A3": "Food", "B3": 400, "A5": "Total", "B5": "=SUM(B2:B3)"})
SH.add_tab(sp, "Empty")
SH.commit(sd, sp)
r = EX.export(sd, "md")
md = r.data.decode()
check("sheet markdown: a table per tab, values as formatted, blank rows dropped", "## Sheet1" in md and "| Rent | $1,200 |" in md and "| Total | 1600 |" in md and "|  |  |" not in md and "*Empty tab*" in md)
check("sheet csv and xlsx come from the same exporter", EX.export(sd, "csv", "Sheet1").data.decode("utf-8-sig").startswith("Item,Amount") and EX.export(sd, "xlsx").data[:2] == b"PK" and EX.export(sd, "csv", "Sheet1").filename == "books-Sheet1.csv")
sp = SH.load(sd)
SH.set_cells(sp, "Sheet1", {"A9": "<script>alert(1)</script>"})
SH.commit(sd, sp)
check("sheet html is static and escapes cell text", "const STUDIO_STATIC=true" in EX.export(sd, "html").data.decode() and "<script>alert(1)</script>" not in EX.export(sd, "html").data.decode())
big = SH.load(sd)
SH.set_range(big, "Sheet1", "A10", [[i, i * 2] for i in range(1, 700)])
SH.commit(sd, big)
r = EX.export(sd, "md")
check("a long tab is cut at 500 rows and says so", any("500" in n for n in r.notes))

# ---- errors
try:
    EX.export(f, "odt")
    check("an unknown format is refused", False)
except EX.ExportError as e:
    check("an unknown format is refused with the list of what works", "docx, pdf, png, md, html" in str(e))
try:
    EX.export(f, "csv")
except EX.ExportError as e:
    check("a doc cannot be exported as csv and the error lists its formats", "docx, pdf, png, md, html" in str(e))
check("a folder that is not an item is refused", fails(EX.export, ws, "md"))
check("formats_for tells each kind what it can do", EX.formats_for(f) == ["docx", "pdf", "png", "md", "html"] and "xlsx" in EX.formats_for(sd) and EX.formats_for(ws) == [])

# ---- agent tools
names = {t["name"] for t in s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
check("the export tools are listed", {"export_markdown", "export_html"} <= names)
err, out = call("export_markdown", item="memo")
check("export_markdown returns the text and a report for a doc", not err and "### Why now" in out["markdown"] and out["report"])
err, out = call("export_markdown", item="pitch")
check("export_markdown works on a deck", not err and "## 1. Why we win" in out["markdown"])
err, out = call("export_markdown", item="books")
check("export_markdown works on a sheet", not err and "| Rent |" in out["markdown"])
err, out = call("export_html", item="memo", include_data=True)
check("export_html writes the file next to the item and can return it", not err and os.path.isfile(os.path.join(items, "memo", "memo-export.html")) and b"STUDIO_STATIC" in base64.b64decode(out["data_base64"]))
err, out = call("export_markdown", item="nope")
check("an unknown item is an error, not a crash", err)
check("export_html counts as a write tool (viewers cannot call it)", "export_html" in __import__("studio.mcp", fromlist=["x"]).WRITE_TOOLS and "export_markdown" not in __import__("studio.mcp", fromlist=["x"]).WRITE_TOOLS)

print(f"all passed ({ok})")
