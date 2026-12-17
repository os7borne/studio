"""Docs: create, edit, move, delete, history, MCP tools. Run: python3 -m studio.tests.test_docs"""
import json
import os
import tempfile

from studio import docs, history, library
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
    return r["isError"] if "isError" in r else False, json.loads(r["content"][0]["text"]) if not r.get("isError") else r["content"][0]["text"]


err, out = call("create_doc", name="memo1", title="Test memo", template="memo")
check("create_doc from the memo template", not err and out["doc"] == "memo1")
folder = os.path.join(ws, "decks", "memo1")
check("doc.html built", os.path.isfile(os.path.join(folder, "doc.html")))
check("history has a created entry and a snapshot", any(e["action"] == "created" and e["snap"] for e in history.entries(folder)))
err, out = call("check_doc", doc="memo1")
check("starter TODOs are reported", out["counts"]["warn"] >= 3)
err, out = call("add_block", doc="memo1", after="banner", block={"type": "paragraph", "html": "Hello"})
check("add_block", not err)
spec = json.load(open(os.path.join(folder, "doc.json")))
ids = [b["id"] for b in spec["blocks"]]
new = ids[ids.index("banner") + 1]
check("block lands after its anchor", spec["blocks"][ids.index(new)]["html"] == "Hello")
err, out = call("update_block", doc="memo1", block_id=new, block={"type": "paragraph", "html": "Changed"})
check("update_block keeps the id", not err and new in [b["id"] for b in json.load(open(os.path.join(folder, "doc.json")))["blocks"]])
err, out = call("move_block", doc="memo1", block_id=new, before="table")
check("move_block to the top", json.load(open(os.path.join(folder, "doc.json")))["blocks"][0]["id"] == new)
err, out = call("add_block", doc="memo1", block={"type": "nope"})
check("unknown block type is refused, nothing written", err is False and "unknown block type" in json.dumps(out) or err)
before = open(os.path.join(folder, "doc.json")).read()
err, out = call("add_block", doc="memo1", block={"type": "table", "rows": []})
check("a block that cannot render is refused and the file is untouched", open(os.path.join(folder, "doc.json")).read() == before)
err, out = call("delete_block", doc="memo1", block_id=new)
check("delete_block", new not in [b["id"] for b in json.load(open(os.path.join(folder, "doc.json")))["blocks"]])
err, out = call("list_docs")
check("list_docs", out and out[0]["name"] == "memo1")
err, out = call("set_doc_meta", doc="memo1", title="Renamed", author="Osborne")
check("set_doc_meta", json.load(open(os.path.join(folder, "doc.json")))["meta"]["title"] == "Renamed")
agent = [e for e in history.entries(folder) if e["action"] == "blocks"]
check("agent block changes are in history", len(agent) >= 2)
first = [e for e in history.entries(folder) if e["snap"]][0]
history.restore(folder, first["id"], "tester", "person")
check("restore puts the starter back", json.load(open(os.path.join(folder, "doc.json")))["meta"]["title"] == "Test memo")
lib = library.scan(os.path.join(ws, "decks"))
check("library lists it as a Doc", lib["items"][0]["kind"] == "doc" and lib["items"][0]["open"] == "memo1/doc.html")
for t in ("doc-blank", "report", "research-note"):
    call("create_doc", name="x-" + t, title=t, template=t)
check("all starter templates build", all(os.path.isfile(os.path.join(ws, "decks", "x-" + t, "doc.html")) for t in ("doc-blank", "report", "research-note")))
check("templates are listed with kind doc", {"memo", "report", "research-note", "doc-blank"} <= {t["name"] for t in call("list_templates")[1] if t["kind"] == "doc"})
check("table with a pagebreak and heading keeps pages", "data-pagebreak" in open(os.path.join(ws, "decks", "x-report", "doc.html")).read())
cm = [{"id": "c1", "blockId": "banner", "page": 1, "type": "Edit text", "text": "Shorter please", "target": {"kind": "banner", "text": "TODO"}, "status": "open"}]
json.dump(cm, open(os.path.join(folder, "comments.json"), "w"))
err, out = call("get_open_comments", deck="memo1")
check("get_open_comments works on a doc and shows blockId", not err and out[0]["blockId"] == "banner")
err, out = call("check_doc", doc="memo1")
check("check_doc reports open comments", any(f["rule"] == "open-comments" for f in out["findings"]))
err, out = call("resolve_comment", deck="memo1", comment_id="c1", reply="Shortened")
check("resolve_comment works on a doc", not err and json.load(open(os.path.join(folder, "comments.json")))[0]["status"] == "done")
check("resolved comment disappears from the open list", call("get_open_comments", deck="memo1")[1] == [])
# deleting: custom templates and items go to .trash, built-ins stay
err, out = call("add_template", name="blog-post", kind="blog-post", instructions="Write a post.", label="Blog post")
check("a custom template can be added", not err)
err, out = call("add_template", name="blog-post", kind="blog-post", instructions="again")
check("add_template still will not overwrite", err)
err, out = call("delete_template", name="memo")
check("a built-in template cannot be deleted", err and "built in" in out)
err, out = call("delete_template", name="blog-post")
check("a custom template can be deleted", not err and os.path.isdir(os.path.join(ws, out["moved_to"])) and not os.path.exists(os.path.join(ws, "templates", "blog-post")))
err, out = call("add_template", name="blog-post", kind="blog-post", instructions="redo", label="Blog post")
check("it can then be redone under the same name", not err)
err, out = call("create_from_template", template="blog-post", name="test-post", title="Template Test")
err, out = call("delete_item", name="test-post", confirm="nope")
check("delete_item needs the name repeated", err and os.path.isdir(os.path.join(ws, "decks", "test-post")))
err, out = call("delete_item", name="test-post", confirm="test-post")
check("delete_item moves it to .trash, history included", not err and not os.path.exists(os.path.join(ws, "decks", "test-post")) and os.path.isdir(os.path.join(ws, out["moved_to"])))
err, out = call("delete_item", name="nothing-here", confirm="nothing-here")
check("deleting a missing item is an error", err)
err, out = call("delete_item", name="../templates", confirm="../templates")
check("a path cannot escape the decks folder", err and os.path.isdir(os.path.join(ws, "templates")))
# editable templates, built-ins included
from studio import doctemplates as DT
err, out = call("update_template", name="memo", instructions="Ask for the reader first. Keep it to one page.", label="Board memo")
check("a built-in template can be edited", not err and out["template"]["label"] == "Board memo")
check("the edited built-in lists its new label and is marked edited", next(t for t in DT.list_templates(ws) if t["name"] == "memo")["label"] == "Board memo" and next(t for t in DT.list_templates(ws) if t["name"] == "memo")["edited"])
err, out = call("get_template", name="memo")
check("get_template returns the edited instructions", "one page" in out["instructions"])
tf = os.path.join(ws, "templates", "memo")
hist_t = history.entries(tf)
check("the original built-in is kept as the first version, then the edit", [e["action"] for e in hist_t][:2] == ["baseline", "edit"] and all(e["snap"] for e in hist_t))
err, out = call("create_doc", name="from-edited", title="From edited", template="memo")
check("new items can still be made from an edited built-in", not err and os.path.isfile(os.path.join(ws, "decks", "from-edited", "doc.json")))
row = DT.add_comment(ws, "memo", "Add a Risks section to the starter", "Add something", {"kind": "instructions"}, actor="osborne", via="person")
err, out = call("get_open_comments", template="memo")
check("an agent reads comments left on a template", not err and out[0]["id"] == row["id"] and out[0]["target"]["kind"] == "instructions" and out[0]["author"] == "osborne")
err, out = call("update_template", name="memo", starter_files={"notes.md": "Risks go here"})
check("an agent can add starter files to a template", not err and "notes.md" in out["template"]["starter"])
err, out = call("resolve_comment", template="memo", comment_id=row["id"], reply="Added a Risks note file")
check("the agent resolves a template comment", not err and call("get_open_comments", template="memo")[1] == [])
check("get_open_comments needs a deck or a template", call("get_open_comments")[0])
check("unknown template is an error", call("update_template", name="nope")[0])
first = history.entries(tf)[0]["id"]
history.restore(tf, first, "tester", "person")
err, out = call("get_template", name="memo")
check("restoring the first version brings back the original and drops added starter files", "one page" not in out["instructions"] and out["starter"] == [] and out["label"] != "Board memo")
err, out = call("reset_template", name="memo")
check("reset puts the built-in back (the edited copy goes to .trash)", not err and not os.path.exists(tf) and next(t for t in DT.list_templates(ws) if t["name"] == "memo")["edited"] is False)
check("only built-ins can be reset", call("reset_template", name="blog-post")[0])
# a template made from an existing item
err, out = call("create_doc", name="board-memo", title="Board memo Q1", template="memo")
open(os.path.join(ws, "decks", "board-memo", "comments.json"), "w").write('[{"id":"c1","text":"secret note","status":"open"}]')
err, out = call("template_from_item", item="board-memo", name="board-memo-tpl", label="Board memo layout", description="From the Q1 memo")
check("a template can be made from an existing doc", not err and next(t for t in DT.list_templates(ws) if t["name"] == "board-memo-tpl")["kind"] == "doc")
sd = os.path.join(ws, "templates", "board-memo-tpl", "starter")
check("the starter keeps the structure but leaves comments and history behind", os.path.isfile(os.path.join(sd, "doc.json")) and not os.path.exists(os.path.join(sd, "comments.json")) and not os.path.exists(os.path.join(sd, ".history")))
err, out = call("create_from_template", template="board-memo-tpl", name="board-memo-q2", title="Board memo Q2")
check("a new item made from it takes the new title and builds", not err and json.load(open(os.path.join(ws, "decks", "board-memo-q2", "doc.json")))["meta"]["title"] == "Board memo Q2" and os.path.isfile(os.path.join(ws, "decks", "board-memo-q2", "doc.html")))
check("the original item is untouched", json.load(open(os.path.join(ws, "decks", "board-memo", "doc.json")))["meta"]["title"] == "Board memo Q1")
check("an existing template name is refused", call("template_from_item", item="board-memo", name="board-memo-tpl")[0])
check("a missing item is refused", call("template_from_item", item="nope", name="x1")[0])
print(f"all passed ({ok})")
