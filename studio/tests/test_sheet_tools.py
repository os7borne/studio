"""Sheets: agent tools, the library listing, history, templates. Run: python3 -m studio.tests.test_sheet_tools"""
import base64
import io
import json
import os
import tempfile
import zipfile

from studio import history, library, sheet as SH, xlsx as XL, doctemplates as DT
from studio.mcp import Server

ok = 0


def check(name, cond):
    global ok
    assert cond, "FAIL " + name
    print("PASS", name)
    ok += 1


ws = tempfile.mkdtemp()
os.makedirs(os.path.join(ws, "decks"))
s = Server(ws)


def call(tool, **a):
    r = s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": a}})["result"]
    return r.get("isError", False), (json.loads(r["content"][0]["text"]) if not r.get("isError") else r["content"][0]["text"])


names = {t["name"] for t in s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
want = {"list_sheets", "create_sheet", "read_sheet", "set_cells", "set_range", "format_cells", "set_columns", "add_tab", "remove_tab", "check_sheet", "build_sheet",
        "import_xlsx", "import_csv", "export_xlsx", "export_csv"}
check("every sheet tool is listed", want <= names)
check("the write tools are marked as writes", {"set_cells", "import_xlsx", "format_cells", "remove_tab", "export_xlsx"} <= __import__("studio.mcp", fromlist=["x"]).WRITE_TOOLS)

err, out = call("create_sheet", name="budget", title="Household budget")
folder = os.path.join(ws, "decks", "budget")
check("create_sheet scaffolds a sheet", not err and out["sheet"] == "budget" and os.path.isfile(os.path.join(folder, "sheet.json")) and os.path.isfile(os.path.join(folder, "sheet.html")))
check("history has a created entry with a snapshot", any(e["action"] == "created" and e["snap"] for e in history.entries(folder)))
check("a second create with the same name is refused", call("create_sheet", name="budget", title="x")[0])
check("a bad name is refused", call("create_sheet", name="Bad Name", title="x")[0] and call("read_sheet", sheet="../x")[0])

err, out = call("set_range", sheet="budget", tab="Sheet1", start="A2", rows=[["Rent", 1200], ["Food", 400.5], ["Total", "=SUM(B2:B3)"]])
check("set_range writes a table and recalculates", not err and out["changed"] == 6)
err, out = call("read_sheet", sheet="budget")
cells = {c["ref"]: c for c in out["cells"]}
check("read_sheet returns computed values and formulas", cells["B4"]["value"] == 1600.5 and cells["B4"]["f"] == "=SUM(B2:B3)" and cells["A2"]["value"] == "Rent" and out["tabs"][0]["freeze"]["rows"] == 1)
err, out = call("set_cells", sheet="budget", tab="Sheet1", cells={"B2": 1300, "C1": {"v": "Note", "s": {"b": True}}, "D2": {"f": "DATE(2026,12,18)", "fmt": "yyyy-mm-dd"}})
check("set_cells changes values, formats and styles", not err and out["changed"] == 3)
err, out = call("read_sheet", sheet="budget", range="B2:D4")
cells = {c["ref"]: c for c in out["cells"]}
check("a change flows through the formula and formats show as text", cells["B4"]["value"] == 1700.5 and cells["D2"]["text"] == "2026-12-18" and cells["D2"]["fmt"] == "yyyy-mm-dd")
err, out = call("format_cells", sheet="budget", tab="Sheet1", range="B2:B4", fmt="$#,##0.00", style={"al": "right"})
err2, out2 = call("read_sheet", sheet="budget", range="B2:B4")
check("format_cells formats a range and keeps its values", not err and out["formatted"] == 3 and out2["cells"][2]["text"] == "$1,700.50" and out2["cells"][2]["value"] == 1700.5 and out2["cells"][2]["style"] == {"al": "right"})
err, out = call("set_columns", sheet="budget", tab="Sheet1", widths={"A": 260}, freeze_rows=2)
err2, out2 = call("read_sheet", sheet="budget")
check("set_columns sets widths and keeps the other freeze value", not err and out2["tabs"][0]["col_widths"]["A"] == 260 and out2["tabs"][0]["freeze"] == {"rows": 2, "cols": 0})
check("set_columns with nothing to change is refused", call("set_columns", sheet="budget", tab="Sheet1")[0])

before = open(os.path.join(folder, "sheet.json")).read()
check("a bad cell, a bad formula and a bad style are refused and nothing is written",
      call("set_cells", sheet="budget", tab="Sheet1", cells={"ZZ1": 1})[0] and call("set_cells", sheet="budget", tab="Sheet1", cells={"A1": "=1+"})[0]
      and call("set_cells", sheet="budget", tab="Sheet1", cells={"A1": {"s": {"bg": "red"}}})[0] and call("set_cells", sheet="budget", tab="Nope", cells={"A1": 1})[0]
      and open(os.path.join(folder, "sheet.json")).read() == before)
check("a half-valid batch is not half-applied", call("set_cells", sheet="budget", tab="Sheet1", cells={"E1": 5, "E2": "=1+"})[0] and "E1" not in SH.load(folder)["tabs"][0]["cells"])

err, out = call("add_tab", sheet="budget", name="Costs")
call("set_cells", sheet="budget", tab="Costs", cells={"A1": "=Sheet1!B4*2", "A2": "=1/0"})
err, out = call("check_sheet", sheet="budget")
check("check_sheet reports errors with where they are", not err and not out["clean"] and any("Costs!A2" == e["where"] for e in out["errors"]) and out["summary"]["formulas"] >= 3)
check("remove_tab needs the name as confirmation", call("remove_tab", sheet="budget", name="Costs", confirm="no")[0] and not call("remove_tab", sheet="budget", name="Costs", confirm="Costs")[0])
check("the last tab cannot be removed", call("remove_tab", sheet="budget", name="Sheet1", confirm="Sheet1")[0])
err, out = call("check_sheet", sheet="budget")
check("a clean sheet checks clean", out["clean"])

# ---- history
ents = history.entries(folder)
check("every agent change is recorded with a snapshot", [e["action"] for e in ents].count("edit") >= 5 and all(e["snap"] for e in ents) and all(e["actor"] == "agent (local)" for e in ents))
first_edit = next(e for e in ents if e["action"] == "edit")
history.restore(folder, ents[0]["id"], "tester")
check("restoring the first version gives the new sheet back", "Rent" not in json.dumps(SH.load(folder)) and "<table>" in open(os.path.join(folder, "sheet.html"), encoding="utf-8").read())
check("a restore is itself recorded", history.entries(folder)[-1]["action"] == "restore")

# ---- listing and the library
call("set_range", sheet="budget", tab="Sheet1", start="A2", rows=[["Rent", 1200], ["Total", "=SUM(B2:B2)"]])
err, out = call("list_sheets")
check("list_sheets lists the sheet with its tabs", out[0]["name"] == "budget" and out[0]["tabs"] == ["Sheet1"] and out[0]["formulas"] >= 1 and out[0]["errors"] == 0)
r = library.scan(os.path.join(ws, "decks"))
item = next(i for i in r["items"] if i["id"] == "budget")
check("the library lists a sheet as a Sheet with a summary and a thumbnail grid", item["kind"] == "sheet" and item["kind_label"] == "Sheet" and "cells" in item["summary"] and item["open"] == "budget/sheet.html"
      and len(item["grid"]) == 7 and item["grid"][0][0]["b"] and item["grid"][1][0]["t"] == "Rent")
check("sheet text is searchable in the library", any("Rent" in x["text"] for x in item["search"]) and item["stats"]["formulas"] >= 1)
check("history and a baseline are available to the library", item["history"]["versions"] >= 1)

# ---- comments work on sheets like on decks and docs
open(os.path.join(folder, "comments.json"), "w").write(json.dumps([{"id": "c1", "text": "Is rent right?", "status": "open", "type": "Edit text", "target": {"ref": "B2"}}]))
err, out = call("get_open_comments", deck="budget")
check("an agent reads comments on a sheet", not err and out[0]["id"] == "c1")
err, out = call("resolve_comment", deck="budget", comment_id="c1", reply="Checked: 1200")
check("and resolves them", not err and json.load(open(os.path.join(folder, "comments.json")))[0]["status"] == "done")

# ---- export and import through the tools
err, out = call("export_xlsx", sheet="budget", include_data=True)
check("export_xlsx writes the file and returns the bytes on request", not err and out["file"] == "budget/budget.xlsx" and zipfile.ZipFile(io.BytesIO(base64.b64decode(out["data_base64"]))).testzip() is None)
err, out = call("import_xlsx", name="copy", title="Copy of budget", data_base64=base64.b64encode(open(os.path.join(folder, "budget.xlsx"), "rb").read()).decode())
check("import_xlsx makes a new sheet from the bytes and reports", not err and out["sheet"] == "copy" and out["report"]["formulas"] >= 1 and SH.load(os.path.join(ws, "decks", "copy"))["meta"]["title"] == "Copy of budget")
check("import_xlsx never overwrites", call("import_xlsx", name="copy", data_base64=out and base64.b64encode(b"x").decode())[0])
check("a file that is not an xlsx gives a plain error", "xlsx" in call("import_xlsx", name="junk", data_base64=base64.b64encode(b"not a zip").decode())[1] and not os.path.exists(os.path.join(ws, "decks", "junk")))
check("a missing file is explained", "data_base64" in call("import_xlsx", name="nodata")[1])
err, out = call("import_csv", name="people", csv="Name,Amount\nAda,1200\nBob,300\n")
err2, out2 = call("read_sheet", sheet="people")
check("import_csv from text", not err and out["report"]["cells"] == 6 and {c["ref"]: c["value"] for c in out2["cells"]}["B2"] == 1200)
err, out = call("export_csv", sheet="people")
check("export_csv returns the tab as CSV", out["csv"].splitlines() == ["Name,Amount", "Ada,1200", "Bob,300"])
local = os.path.join(tempfile.mkdtemp(), "d.csv")
open(local, "w").write("a,b\n1,2\n")
check("a local path works on the user's own computer", not call("import_csv", name="fromfile", path=local)[0])

# ---- on a shared studio a server path is refused
class G:  # a stand-in guard, so the server acts as a hosted one
    oauth = None
hosted = Server(ws, guard=G())
r = hosted.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "import_csv", "arguments": {"name": "etc", "path": "/etc/hosts"}}})["result"]
check("on a shared studio a file path on the server is refused", r.get("isError") and "data_base64" in r["content"][0]["text"] and not os.path.exists(os.path.join(ws, "decks", "etc")))

# ---- templates
err, out = call("list_templates")
check("the New dialog has a blank sheet template", any(t["name"] == "sheet-blank" and t["kind"] == "sheet" for t in out))
err, out = call("create_from_template", template="sheet-blank", name="tracker", title="Tracker")
check("a sheet can be made from the template", not err and SH.is_sheet(os.path.join(ws, "decks", "tracker")))
err, out = call("template_from_item", item="budget", name="budget-layout", label="Budget layout", description="Rent, food and a total")
check("a template can be made from an existing sheet", not err and next(t for t in DT.list_templates(ws) if t["name"] == "budget-layout")["kind"] == "sheet")
tstarter = os.path.join(ws, "templates", "budget-layout", "starter")
check("the template keeps the sheet but not its comments, history or exported file", os.path.isfile(os.path.join(tstarter, "sheet.json")) and not os.path.exists(os.path.join(tstarter, "comments.json"))
      and not os.path.exists(os.path.join(tstarter, ".history")) and not os.path.exists(os.path.join(tstarter, "budget.xlsx")))
err, out = call("create_from_template", template="budget-layout", name="budget-2028", title="Budget 2028")
nf = os.path.join(ws, "decks", "budget-2028")
check("a new sheet from it takes the new title, builds and has its own comments file", not err and SH.load(nf)["meta"]["title"] == "Budget 2028" and os.path.isfile(os.path.join(nf, "sheet.html")) and json.load(open(os.path.join(nf, "comments.json"))) == [])
check("the original sheet is untouched by all that", SH.load(folder)["meta"]["title"] == "Household budget")

# ---- delete
err, out = call("delete_item", name="tracker", confirm="tracker")
check("delete_item moves a sheet to the trash", not err and not os.path.exists(os.path.join(ws, "decks", "tracker")) and any("tracker" in d for d in os.listdir(os.path.join(ws, ".trash"))))

print(f"all passed ({ok})")
