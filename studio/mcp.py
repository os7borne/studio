"""studio mcp: an MCP server so an agent (Claude Code, opencode, Codex, Hermes, ...) can work on decks over a connection.

    studio mcp                         stdio, for an agent running on the same machine
    studio mcp --http [--host H] [--port N] [--token T]    streamable HTTP at /mcp, for a deployed studio

The server speaks plain JSON-RPC 2.0 and needs no packages. Over HTTP a bearer token is required unless the server listens
only on 127.0.0.1 and no token is set. The token comes from --token or the STUDIO_MCP_TOKEN environment variable.

Tools: list_decks, get_open_comments, read_deck, read_slide, update_slide, add_slide, move_slide, delete_slide, build_deck,
check_deck, resolve_comment, add_source, create_deck, list_templates, list_sheets, create_sheet, read_sheet, set_cells, set_range, format_cells, set_columns, sort_rows, set_filter, add_tab, remove_tab, check_sheet, build_sheet, import_xlsx, import_csv, export_xlsx, export_csv, export_markdown, export_html, export_docx, export_pptx, export_pdf, export_png, template_from_item, update_template, reset_template, get_template, add_template, delete_template, create_from_template,
delete_item, list_layouts, list_blocks; for A4 docs: list_docs, read_doc, create_doc, set_doc_meta, add_block, update_block, move_block,
delete_block, build_doc, check_doc.
Prompts: new-deck, work-comments, and one new-<name> per template. Resources: studio://guide, studio://catalog, studio://template/<name>.
"""
import hmac
import threading
import http.server
import json
import os
import re
import sys

from . import __version__, build as B, blocks as K, check as C, doctemplates as T, exporter as EX, formulas as F, history as Hy, layouts, sheet as SH, structure as S, xlsx as XL

PROTOCOL = "2025-03-26"
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
HERE = os.path.dirname(os.path.abspath(__file__))

INSTRUCTIONS = (
    "studio makes editable decks, A4 docs (flowing pages, for memos, reports and notes), sheets (spreadsheets with formulas, importable from and exportable to Excel) and other documents that people review and comment on, with every change recorded. Read the resource studio://guide before doing anything: it holds the rules. "
    "To start, ask the user whether they want to create a template or a document (a deck, memo, research note, or something else); list_templates shows what exists, and the prompts new-deck, new-template and new-<name> guide each. "
    "The rules that matter most: never invent facts (every number, name, date and quote must come from the user's brief, files or answers; ask when something is missing); "
    "do not enlarge text to fill space; never overwrite edits or comments (use resolve_comment to close one, only after acting on it); "
    "record every file, link and answer the user gives you with add_source, so the Context panel lists everything it was built from; "
    "run check_deck and fix every error before telling the user a deck is done; "
    "a sheet (spreadsheet) is cells: create_sheet, then set_range / set_cells (a string starting with = is a formula; totals are always formulas), format_cells, set_columns, check_sheet until clean; import_xlsx / import_csv bring files in (send bytes as data_base64) and export_xlsx writes one out; export_markdown and export_html turn any deck, doc or sheet into Markdown text or one web page, export_docx turns a doc into a native Word file, export_pptx turns a deck into an editable PowerPoint file, and export_pdf and export_png draw any item at its true page size with a real browser (these three need Chrome on the server); "
    "a doc is built from blocks: create_doc (templates doc-blank, memo, research-note, report), read_doc, then add_block / update_block / move_block / delete_block, and check_doc until no TODO is left; "
    "you act as the person who signed you in, with their role: if a change is refused you are read-only, say so and do not look for another way; "
    "to turn an existing deck or doc into a template use template_from_item, to change a template (built-ins too) use update_template, and read its open comments with get_open_comments(template=name) and close each with resolve_comment(template=name) after making the change; delete things only when the user asks: delete_template and delete_item move them to .trash; "
    "change one slide with update_slide, never rebuild a whole deck for a small change; never put credentials in any file."
)


WRITE_TOOLS = {"export_pptx", "export_pdf", "export_png", "export_docx", "export_html", "create_sheet", "set_cells", "set_range", "format_cells", "set_columns", "sort_rows", "set_filter", "add_tab", "remove_tab", "build_sheet", "import_xlsx", "import_csv", "export_xlsx", "template_from_item", "update_template", "reset_template", "update_slide", "add_slide", "move_slide", "delete_slide", "build_deck", "resolve_comment", "add_source", "create_deck", "add_template", "create_from_template",
               "create_doc", "set_doc_meta", "add_block", "update_block", "move_block", "delete_block", "build_doc", "delete_template", "delete_item"}


# tool -> (action, what to write in the history). snap: keep a restorable copy of the deck.
HISTORY = {"create_sheet": ("created", "Created the sheet", True), "set_cells": ("edit", "Changed cells in {tab}", True), "set_range": ("edit", "Wrote a block of cells at {tab}!{start}", True),
           "format_cells": ("edit", "Formatted {range} in {tab}", True), "set_columns": ("edit", "Changed column widths or frozen rows in {tab}", True),
           "sort_rows": ("edit", "Sorted {range} in {tab}", True), "set_filter": ("edit", "Changed the filter in {tab}", True),
           "add_tab": ("edit", "Added the tab {name}", True), "remove_tab": ("edit", "Removed the tab {name}", True),
           "import_xlsx": ("created", "Imported a spreadsheet", True), "import_csv": ("created", "Imported a CSV file", True),
           "update_slide": ("edit", "Rewrote slide {slide_id}", True), "add_slide": ("slides", "Added a slide after {after}", True),
           "move_slide": ("slides", "Moved slide {slide_id}", True), "delete_slide": ("slides", "Deleted slide {slide_id}", True),
           "add_source": ("sources", "Added source: {name}", True), "resolve_comment": ("comment", "Resolved comment {comment_id}", False),
           "create_deck": ("created", "Created the deck", True),
           "create_doc": ("created", "Created the doc", True), "set_doc_meta": ("edit", "Changed the doc's title or details", True),
           "add_block": ("blocks", "Added a block", True), "update_block": ("edit", "Rewrote block {block_id}", True),
           "move_block": ("blocks", "Moved block {block_id}", True), "delete_block": ("blocks", "Deleted block {block_id}", True), "create_from_template": ("created", "Created from template {template}", True)}


class ToolError(Exception):
    pass


class Server:
    def __init__(self, workspace=".", token=None, guard=None):
        self.guard = guard
        self.ws = os.path.abspath(workspace)
        self.decks = os.path.join(self.ws, "decks")
        self.token = token
        self.tools = {}
        self._tl = threading.local()  # who is calling, for tools that record their own history
        self._register()

    # ------------------------------------------------------------ helpers
    def doc_dir(self, name):
        if not isinstance(name, str) or not NAME.match(name):
            raise ToolError("a doc name is lower case letters, digits, - or _")
        d = os.path.join(self.decks, name)
        if not os.path.isfile(os.path.join(d, "doc.json")):
            raise ToolError(f"no doc named '{name}'. list_docs shows the docs.")
        return d

    def sheet_dir(self, name):
        if not isinstance(name, str) or not NAME.match(name):
            raise ToolError("a sheet name is lower case letters, digits, - or _")
        d = os.path.join(self.decks, name)
        if not os.path.isfile(os.path.join(d, "sheet.json")):
            raise ToolError(f"no sheet named '{name}'. list_sheets shows the sheets.")
        return d

    def item_dir(self, name):
        """A deck, doc or sheet folder: all keep comments.json."""
        if isinstance(name, str) and NAME.match(name) and any(os.path.isfile(os.path.join(self.decks, name, f)) for f in ("doc.json", "sheet.json")):
            return os.path.join(self.decks, name)
        return self.deck_dir(name)

    def deck_dir(self, name):
        if not isinstance(name, str) or not NAME.match(name):
            raise ToolError("a deck name is lower case letters, digits, - or _")
        d = os.path.join(self.decks, name)
        if not os.path.isfile(os.path.join(d, "deck.json")):
            raise ToolError(f"no deck named '{name}'. list_decks shows the decks.")
        return d

    @staticmethod
    def _load(path, default):
        try:
            return json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            return default

    def _findings(self, d, mode="auto"):
        findings, r, how = C.run(d, mode)
        order = {"cover": 1, "*": 0}
        if r:
            order.update({p["id"]: p["page"] for p in r.slides})
        findings.sort(key=lambda f: (order.get(f["slide"], 999), C.SEV[f["severity"]], f["rule"]))
        counts = {s: sum(1 for f in findings if f["severity"] == s) for s in C.SEV}
        return {"checks": how, "counts": counts, "findings": findings}

    # ------------------------------------------------------------ tools
    def tool(self, name, description, props, required=()):
        def deco(fn):
            self.tools[name] = {"fn": fn, "def": {"name": name, "description": description,
                                                  "inputSchema": {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}}}
            return fn
        return deco

    def _register(self):
        s = self
        STR, OBJ = {"type": "string"}, {"type": "object"}

        @self.tool("list_decks", "List every deck: name, title, slide count, open comments and the number of recorded sources.", {})
        def list_decks():
            out = []
            for n in sorted(os.listdir(s.decks)) if os.path.isdir(s.decks) else []:
                p = os.path.join(s.decks, n, "deck.json")
                if not os.path.isfile(p):
                    continue
                spec = s._load(p, {})
                cm = s._load(os.path.join(s.decks, n, "comments.json"), [])
                src = s._load(os.path.join(s.decks, n, "sources.json"), None)
                out.append({"name": n, "title": spec.get("meta", {}).get("title"), "slides": len(spec.get("slides", [])) + 1,
                            "open_comments": sum(1 for c in cm if c.get("status") != "done"),
                            "sources": sum(len(g["items"]) for g in (src or {}).get("groups", []))})
            return out

        @self.tool("get_open_comments", "The review comments on a deck or a doc (pass its name as deck) that are not done yet. Each has id, slideId (decks) or blockId (docs), type, text (what the user wants) and target (what they clicked, with the text and any selection). Treat them as a to-do list.",
                   {"deck": STR, "template": {"type": "string", "description": "A template's name, instead of deck. A template comment has target.kind: details, instructions or file (target.file)"}}, [])
        def get_open_comments(deck=None, template=None):
            if template:
                try:
                    T.get_template(s.ws, template)
                except ValueError as e:
                    raise ToolError(str(e))
                return [c for c in T.comments(s.ws, template) if c.get("status") != "done"]
            if not deck:
                raise ToolError("pass deck (a deck or doc name) or template")
            d = s.item_dir(deck)
            return [c for c in s._load(os.path.join(d, "comments.json"), []) if c.get("status") != "done"]

        @self.tool("read_deck", "The whole deck.json (meta, cover, sections, slides).", {"deck": STR}, ["deck"])
        def read_deck(deck):
            return s._load(os.path.join(s.deck_dir(deck), "deck.json"), {})

        @self.tool("read_slide", "One slide from deck.json by id.", {"deck": STR, "slide_id": STR}, ["deck", "slide_id"])
        def read_slide(deck, slide_id):
            spec = s._load(os.path.join(s.deck_dir(deck), "deck.json"), {})
            if slide_id == "cover":
                return spec["cover"]
            for sl in spec["slides"]:
                if sl["id"] == slide_id:
                    return sl
            raise ToolError(f"no slide with id '{slide_id}'")

        def apply(d, ops):
            try:
                S.apply(d, ops)
            except S.OpError as e:
                raise ToolError(f"not changed: {e}")
            r = s._findings(d, "static")
            errs = [f for f in r["findings"] if f["severity"] == "error"]
            return {"ok": True, "static_errors": errs, "note": "Saved and rebuilt. Run check_deck for the rendered checks before finishing." if not errs else "Saved, but these errors need fixing."}

        @self.tool("update_slide", "Replace the content of one slide (title, layout, props). Its id and section stay. Validated by building the deck first; nothing is written if that fails.",
                   {"deck": STR, "slide_id": STR, "slide": OBJ}, ["deck", "slide_id", "slide"])
        def update_slide(deck, slide_id, slide):
            return apply(s.deck_dir(deck), [{"op": "replace", "id": slide_id, "slide": slide}])

        @self.tool("add_slide", "Add a finished slide (title, layout, props, optional id and label) right after another slide. It joins that slide's section.",
                   {"deck": STR, "after": STR, "slide": OBJ}, ["deck", "after", "slide"])
        def add_slide(deck, after, slide):
            return apply(s.deck_dir(deck), [{"op": "add", "after": after, "slide": slide}])

        @self.tool("move_slide", "Move a slide after or before another one.", {"deck": STR, "slide_id": STR, "after": STR, "before": STR}, ["deck", "slide_id"])
        def move_slide(deck, slide_id, after=None, before=None):
            if bool(after) == bool(before):
                raise ToolError("give exactly one of after or before")
            return apply(s.deck_dir(deck), [{"op": "move", "id": slide_id, **({"after": after} if after else {"before": before})}])

        @self.tool("delete_slide", "Delete a slide. Its saved edits and comments stay in the files. Only do this when the user asked.", {"deck": STR, "slide_id": STR}, ["deck", "slide_id"])
        def delete_slide(deck, slide_id):
            return apply(s.deck_dir(deck), [{"op": "delete", "id": slide_id}])

        @self.tool("build_deck", "Rebuild deck.html from deck.json. Saved edits and comments stay attached.", {"deck": STR}, ["deck"])
        def build_deck(deck):
            n, path = B.build(s.deck_dir(deck))
            return {"slides": n, "output": os.path.relpath(path, s.ws)}

        @self.tool("check_deck", "Run the deck checks (structure, links, assets, placeholders, sources, chart data; plus overflow and type scale when Chrome is available). A deck is finished when errors is 0 and every warning has been read.",
                   {"deck": STR, "static_only": {"type": "boolean"}}, ["deck"])
        def check_deck(deck, static_only=False):
            return s._findings(s.deck_dir(deck), "static" if static_only else "auto")

        @self.tool("resolve_comment", "Mark a review comment done and record a one-line reply saying what changed. Works for decks and docs. Do this only after making the change and running check_deck (or check_doc). Comments are never deleted.",
                   {"deck": STR, "template": STR, "comment_id": STR, "reply": STR}, ["comment_id", "reply"])
        def resolve_comment(comment_id, reply, deck=None, template=None):
            if template:
                try:
                    T.set_comment(s.ws, template, comment_id, status="done", reply=reply)
                except ValueError as e:
                    raise ToolError(str(e))
                return {"ok": True}
            if not deck:
                raise ToolError("pass deck (a deck or doc name) or template")
            d = s.item_dir(deck)
            p = os.path.join(d, "comments.json")
            cm = s._load(p, [])
            for c in cm:
                if c.get("id") == comment_id:
                    c["status"], c["reply"] = "done", reply
                    c["replyAt"] = __import__("time").strftime("%-d %b")
                    json.dump(cm, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
                    return {"ok": True}
            raise ToolError(f"no comment with id '{comment_id}'")

        @self.tool("add_source", "Record something that went into this deck: a file, link, answer or note. It appears in the deck's Context panel and the library's Sources button. Record every source the user gives you, and add the slide ids it was used on when you know them.",
                   {"deck": STR, "group": {"type": "string", "description": "Brief, Files, Links, Your answers, Rules and notes, or your own"},
                    "name": STR, "tag": {"type": "string", "description": "PDF, LINK, LOG, MD, DOC, ..."}, "note": STR, "href": STR,
                    "slides": {"type": "array", "items": STR}}, ["deck", "group", "name"])
        def add_source(deck, group, name, tag="", note="", href="", slides=None):
            d = s.deck_dir(deck)
            p = os.path.join(d, "sources.json")
            data = s._load(p, None) or {"title": "Everything this deck was built from", "groups": []}
            item = {"tag": tag, "name": name}
            for k, v in (("note", note), ("href", href), ("slides", slides)):
                if v:
                    item[k] = v
            g = next((g for g in data["groups"] if g["name"] == group), None)
            if g is None:
                g = {"name": group, "items": []}
                data["groups"].append(g)
            if any(i["name"] == name for i in g["items"]):
                raise ToolError(f"'{name}' is already listed under {group}")
            g["items"].append(item)
            json.dump(data, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
            B.build(d)
            return {"ok": True, "sources": sum(len(x["items"]) for x in data["groups"])}

        @self.tool("create_deck", "Create a starter deck (cover, contents, one placeholder slide per section). Ask the user for the sections first. Replace every TODO before finishing.",
                   {"name": STR, "title": STR, "sections": {"type": "array", "items": STR}}, ["name", "title"])
        def create_deck(name, title, sections=None):
            from .scaffold import scaffold
            if not NAME.match(name):
                raise ToolError("a deck name is lower case letters, digits, - or _")
            try:
                folder = scaffold(name, title, sections, "default", s.decks)
            except (FileExistsError, ValueError) as e:
                raise ToolError(str(e))
            return {"ok": True, "deck": os.path.basename(folder)}

        # ---- docs: A4 documents made of blocks
        from . import docs as DC

        @self.tool("list_docs", "List every doc (A4 document): name, title, block count, open comments.", {})
        def list_docs():
            out = []
            for n in sorted(os.listdir(s.decks)) if os.path.isdir(s.decks) else []:
                p = os.path.join(s.decks, n, "doc.json")
                if os.path.isfile(p):
                    spec = s._load(p, {})
                    cm = s._load(os.path.join(s.decks, n, "comments.json"), [])
                    out.append({"name": n, "title": spec.get("meta", {}).get("title"), "blocks": len(spec.get("blocks", [])),
                                "open_comments": sum(1 for c in cm if c.get("status") != "done")})
            return out

        @self.tool("read_doc", "A doc's metadata and every block with its id. Read this before changing a doc.", {"doc": STR}, ["doc"])
        def read_doc(doc):
            return s._load(os.path.join(s.doc_dir(doc), "doc.json"), {})

        def doc_apply(doc, ops):
            d = s.doc_dir(doc)
            try:
                DC.apply(d, ops)
            except (DC.OpError, KeyError, ValueError) as e:
                raise ToolError(f"not changed: {str(e).strip(chr(39))}")
            return {"ok": True, "note": "Saved and rebuilt. Run check_doc before finishing."}

        @self.tool("create_doc", "Create a doc. template: doc-blank, memo, research-note or report (their starter blocks hold TODOs: replace every one). Ask the user for the reader, the purpose and the facts first.",
                   {"name": STR, "title": STR, "template": STR}, ["name", "title"])
        def create_doc(name, title, template="doc-blank"):
            if not NAME.match(name):
                raise ToolError("a doc name is lower case letters, digits, - or _")
            try:
                folder = DC.scaffold(name, title, s.decks, template)
            except (FileExistsError, ValueError) as e:
                raise ToolError(str(e))
            return {"ok": True, "doc": os.path.basename(folder), "next": "read_doc, then update_block / add_block until no TODO is left"}

        @self.tool("set_doc_meta", "Set a doc's title, subtitle, author, date or description.", {"doc": STR, "title": STR, "subtitle": STR, "author": STR, "date": STR, "description": STR}, ["doc"])
        def set_doc_meta(doc, **meta):
            return doc_apply(doc, [{"op": "meta", "meta": meta}])

        @self.tool("add_block", "Add a block to a doc after another block (after omitted or 'start' puts it first). block is {type, ...}: heading, paragraph, bullets, numbered, quote, note, banner, table, chart, diagram, cards, image, pagebreak, ... (list_blocks).",
                   {"doc": STR, "block": OBJ, "after": STR}, ["doc", "block"])
        def add_block(doc, block, after=None):
            return doc_apply(doc, [{"op": "add", "after": after, "block": block}])

        @self.tool("update_block", "Replace one block's content. Its id stays.", {"doc": STR, "block_id": STR, "block": OBJ}, ["doc", "block_id", "block"])
        def update_block(doc, block_id, block):
            return doc_apply(doc, [{"op": "replace", "id": block_id, "block": block}])

        @self.tool("move_block", "Move a block after or before another one.", {"doc": STR, "block_id": STR, "after": STR, "before": STR}, ["doc", "block_id"])
        def move_block(doc, block_id, after=None, before=None):
            if bool(after) == bool(before):
                raise ToolError("give exactly one of after or before")
            return doc_apply(doc, [{"op": "move", "id": block_id, **({"after": after} if after else {"before": before})}])

        @self.tool("delete_block", "Delete a block. Only when the user asked; History can bring it back.", {"doc": STR, "block_id": STR}, ["doc", "block_id"])
        def delete_block(doc, block_id):
            return doc_apply(doc, [{"op": "delete", "id": block_id}])

        @self.tool("build_doc", "Rebuild doc.html from doc.json.", {"doc": STR}, ["doc"])
        def build_doc(doc):
            n, path = DC.build(s.doc_dir(doc))
            return {"blocks": n, "output": os.path.relpath(path, s.ws)}

        @self.tool("check_doc", "Check a doc: render errors, leftover TODO text, charts without a source, missing title.", {"doc": STR}, ["doc"])
        def check_doc(doc):
            return DC.check(s.doc_dir(doc))

        @self.tool("list_templates", "Templates for new items: deck layouts and other kinds of document.", {})
        def list_templates():
            return T.list_templates(s.ws)

        @self.tool("get_template", "A template's description, instructions and starter files.", {"name": STR}, ["name"])
        def get_template(name):
            try:
                return T.get_template(s.ws, name)
            except ValueError as e:
                raise ToolError(str(e))

        @self.tool("add_template", "Add a template for a new kind of document (memo, research note, brief, a deck layout). instructions say what an agent must ask and follow when filling it in. starter_files maps a relative path to its text. Appears as the prompt new-<name>.",
                   {"name": STR, "kind": STR, "label": STR, "description": STR, "instructions": STR, "starter_files": {"type": "object", "additionalProperties": STR}},
                   ["name", "kind", "instructions"])
        def add_template(name, kind, instructions, label="", description="", starter_files=None):
            try:
                who = getattr(s._tl, "ident", None)
                T.add_template(s.ws, name, kind, label, description, instructions, starter_files, *(((who.actor, who.kind)) if who is not None else ("agent (local)", "agent")))
            except (ValueError, FileExistsError) as e:
                raise ToolError(str(e))
            return {"ok": True, "prompt": f"new-{name}"}

        # ------------------------------------------------------------ sheets
        def sheet_call(fn, *a, **k):
            try:
                return fn(*a, **k)
            except (SH.SheetError, XL.XlsxError, FileExistsError, ValueError) as e:
                raise ToolError(str(e).strip(chr(39)))

        @self.tool("list_sheets", "List every sheet (spreadsheet): name, title, tabs, cell and formula counts, errors and open comments.", {})
        def list_sheets():
            out = []
            for n in sorted(os.listdir(s.decks)) if os.path.isdir(s.decks) else []:
                d = os.path.join(s.decks, n)
                if os.path.isfile(os.path.join(d, "sheet.json")):
                    try:
                        spec = SH.load(d)
                        ds = SH.describe_spec(json.loads(json.dumps(spec)))
                        cm = s._load(os.path.join(d, "comments.json"), [])
                        out.append({"name": n, "title": ds["title"], "tabs": [t["name"] for t in ds["tabs"]], "cells": ds["cells"], "formulas": ds["formulas"],
                                    "errors": ds["errors"], "open_comments": sum(1 for c in cm if c.get("status") != "done")})
                    except (ValueError, OSError) as e:
                        out.append({"name": n, "error": str(e)})
            return out

        @self.tool("create_sheet", "Create a sheet (spreadsheet). template: sheet-blank (one tab), sheet-cap-table (shareholding pattern plus a new-round calculator), sheet-returns (bear/base/bull exit scenarios to MOIC and IRR, plus a sensitivity table), or any template from list_templates. In the venture templates the shaded cells are inputs and the rest are formulas: change inputs only. Ask the user what it is for, who reads it and what columns it needs before you fill it. Then use set_range / set_cells, format_cells and set_columns, and run check_sheet.",
                   {"name": STR, "title": STR, "template": STR}, ["name", "title"])
        def create_sheet(name, title, template="sheet-blank"):
            if not NAME.match(name):
                raise ToolError("a sheet name is lower case letters, digits, - or _")
            folder = sheet_call(SH.scaffold, name, title, s.decks, template)
            return {"ok": True, "sheet": os.path.basename(folder), "next": "set_range or set_cells to fill it, then check_sheet"}

        @self.tool("read_sheet", "Read a sheet: its tabs, and the cells in a range of one tab (default the first tab and the top-left block). Each cell has value (computed), f (the formula, if any) and text (as shown, when a format changes it). Empty cells are left out. Read at most 2000 cells at a time.",
                   {"sheet": STR, "tab": STR, "range": {"type": "string", "description": "such as A1:F40"}}, ["sheet"])
        def read_sheet(sheet, tab=None, range=None):
            d = s.sheet_dir(sheet)
            spec = sheet_call(SH.load, d)
            t = sheet_call(SH._tab, spec, tab or spec["tabs"][0]["name"])
            rows, cols = SH.used_range(t)
            rng = range or f"A1:{F.col_letters(min(max(cols, 1), 20))}{min(max(rows, 1), 40)}"
            grid = sheet_call(SH.read_range, spec, t["name"], rng)
            cells = []
            for row in grid:
                for c in row:
                    cell = t["cells"].get(c["ref"]) or {}
                    if c["value"] is None and not cell:
                        continue
                    item = {"ref": c["ref"], "value": c["value"]}
                    if "f" in c:
                        item["f"] = c["f"]
                    if c["text"] != ("" if c["value"] is None else str(c["value"])) and c["text"] != "":
                        item["text"] = c["text"]
                    if cell.get("fmt"):
                        item["fmt"] = cell["fmt"]
                    if cell.get("s"):
                        item["style"] = cell["s"]
                    cells.append(item)
            return {"title": spec["meta"].get("title"), "tabs": [{"name": x["name"], "rows": SH.used_range(x)[0], "cols": SH.used_range(x)[1], "freeze": x["freeze"], "filter": x.get("filter"),
                                                                   "col_widths": {k: v["w"] for k, v in x["cols"].items()}} for x in spec["tabs"]],
                    "tab": t["name"], "range": rng, "used_range": f"A1:{F.col_letters(max(cols, 1))}{max(rows, 1)}", "cells": cells,
                    "note": "values are computed; formulas start with =. Use set_cells to change, check_sheet to find problems."}

        @self.tool("set_cells", "Set cells in one tab. cells maps a cell (A1 ... AZ5000) to a value: a number, text, true/false, or a formula starting with = (for example \"=SUM(B2:B9)\"); null or \"\" clears the cell. To also set a format or style pass an object {v or f, fmt, s}: fmt is a number format such as \"#,##0.00\", \"$#,##0\", \"0.0%\" or \"yyyy-mm-dd\"; s is {b, i, al (left/center/right), bg, color} with colours like #FFF2CC. Write totals as formulas, never as typed numbers. Functions: SUM AVERAGE MIN MAX COUNT COUNTA PRODUCT IF IFERROR IFNA AND OR NOT ROUND ROUNDUP ROUNDDOWN ABS INT MOD SQRT POWER SUMIF COUNTIF AVERAGEIF VLOOKUP INDEX MATCH CONCAT LEFT RIGHT MID LEN UPPER LOWER TRIM TEXT VALUE ISBLANK ISNUMBER ISTEXT ISERROR ISNA TODAY DATE YEAR MONTH DAY. Refer to another tab as Tab!A1 or 'My Tab'!A1:B3. Dates are numbers: write DATE(2026,12,18) with fmt yyyy-mm-dd.",
                   {"sheet": STR, "tab": STR, "cells": OBJ}, ["sheet", "tab", "cells"])
        def set_cells(sheet, tab, cells):
            d = s.sheet_dir(sheet)
            if isinstance(cells, dict) and len(cells) > 5000:
                raise ToolError("set at most 5000 cells at a time")
            n = sheet_call(SH.edit, d, lambda spec: SH.set_cells(spec, tab, cells))
            return {"ok": True, "changed": n, "note": "Saved and recalculated. Run check_sheet before finishing."}

        @self.tool("set_range", "Write a table: rows is a list of lists starting at the cell start (for example start A1, rows [[\"Item\",\"Amount\"],[\"Rent\",1200],[\"Total\",\"=SUM(B2:B2)\"]]). Values follow the same rules as set_cells (a string starting with = is a formula). Faster than set_cells for a whole table.",
                   {"sheet": STR, "tab": STR, "start": STR, "rows": {"type": "array", "items": {"type": "array", "items": {}}}}, ["sheet", "tab", "start", "rows"])
        def set_range(sheet, tab, start, rows):
            d = s.sheet_dir(sheet)
            n = sheet_call(SH.edit, d, lambda spec: SH.set_range(spec, tab, start, rows))
            return {"ok": True, "changed": n, "note": "Saved and recalculated. Run check_sheet before finishing."}

        @self.tool("format_cells", "Apply a number format and/or a style to every cell in a range (A1:B9), keeping their values. fmt: General, 0, 0.00, #,##0, #,##0.00, $#,##0.00, 0%, 0.0%, yyyy-mm-dd, dd mmm yyyy (anything else with 0 # , . % and a currency symbol works). style: {b, i, al, bg, color}. clear_style removes existing styles first.",
                   {"sheet": STR, "tab": STR, "range": STR, "fmt": STR, "style": OBJ, "clear_style": {"type": "boolean"}}, ["sheet", "tab", "range"])
        def format_cells(sheet, tab, range, fmt=None, style=None, clear_style=False):
            d = s.sheet_dir(sheet)
            n = sheet_call(SH.edit, d, lambda spec: SH.format_range(spec, tab, range, fmt, style, clear_style))
            return {"ok": True, "formatted": n}

        @self.tool("set_columns", "Set column widths (pixels, 30 to 800) and the frozen header rows or columns of a tab. widths is {\"A\": 240, \"B\": 100}; freeze_rows 0 to 20; freeze_cols 0 to 10. Give only what you want to change.",
                   {"sheet": STR, "tab": STR, "widths": OBJ, "freeze_rows": {"type": "integer"}, "freeze_cols": {"type": "integer"}}, ["sheet", "tab"])
        def set_columns(sheet, tab, widths=None, freeze_rows=None, freeze_cols=None):
            d = s.sheet_dir(sheet)

            def go(spec):
                if widths:
                    SH.set_cols(spec, tab, widths)
                if freeze_rows is not None or freeze_cols is not None:
                    cur = SH._tab(spec, tab)["freeze"]
                    SH.set_freeze(spec, tab, cur.get("rows", 0) if freeze_rows is None else freeze_rows, cur.get("cols", 0) if freeze_cols is None else freeze_cols)
                if not widths and freeze_rows is None and freeze_cols is None:
                    raise SH.SheetError("give widths, freeze_rows or freeze_cols")
            sheet_call(SH.edit, d, go)
            return {"ok": True}

        @self.tool("sort_rows", "Sort the rows of a range by one column. header true keeps the first row on top. Formulas are sorted by their result and keep pointing at their own row; leave total rows out of the range (a list whose formulas use its other rows, such as a running total, is refused).",
                   {"sheet": STR, "tab": STR, "range": STR, "by": STR, "descending": {"type": "boolean"}, "header": {"type": "boolean"}}, ["sheet", "tab", "range", "by"])
        def sort_rows(sheet, tab, range, by, descending=False, header=False):
            sheet_call(SH.edit, s.sheet_dir(sheet), lambda spec: SH.sort_range(spec, tab, range, by, bool(descending), bool(header)))
            return {"ok": True}

        @self.tool("set_filter", "Put a filter on a list so people see only some rows. range includes the header row (A1:D20); hide maps a column letter to the values, as the cells show them, whose rows are hidden (\"\" for blanks), for example {\"C\": [\"Paid\"]}. Leave range out to take the filter off. Hidden rows still count in formulas.",
                   {"sheet": STR, "tab": STR, "range": STR, "hide": OBJ}, ["sheet", "tab"])
        def set_filter(sheet, tab, range=None, hide=None):
            sheet_call(SH.edit, s.sheet_dir(sheet), lambda spec: SH.set_filter(spec, tab, range, hide))
            return {"ok": True}

        @self.tool("add_tab", "Add a tab to a sheet (1 to 31 characters, none of [ ] : * ? / \\ '), optionally after another tab.", {"sheet": STR, "name": STR, "after": STR}, ["sheet", "name"])
        def add_tab(sheet, name, after=None):
            d = s.sheet_dir(sheet)
            sheet_call(SH.edit, d, lambda spec: SH.add_tab(spec, name, after))
            return {"ok": True}

        @self.tool("remove_tab", "Remove a tab and its cells. confirm must equal the tab's name. Formulas that used it show #REF!. Only when the user asks; the earlier version stays in the sheet's history.",
                   {"sheet": STR, "name": STR, "confirm": STR}, ["sheet", "name", "confirm"])
        def remove_tab(sheet, name, confirm):
            if confirm != name:
                raise ToolError("confirm must equal the tab name")
            d = s.sheet_dir(sheet)
            sheet_call(SH.edit, d, lambda spec: SH.remove_tab(spec, name))
            return {"ok": True}

        @self.tool("check_sheet", "Find problems in a sheet: formulas that give errors (#DIV/0!, #REF!, #NAME?, #CIRC!), unknown functions, numbers stored as text, empty tabs. Fix every error before telling the user the sheet is done.", {"sheet": STR}, ["sheet"])
        def check_sheet(sheet):
            d = s.sheet_dir(sheet)
            r = sheet_call(SH.check, d)
            ds = sheet_call(SH.describe_summary, d)
            return {"errors": r["errors"], "warnings": r["warnings"], "summary": {"tabs": ds["tabs"], "cells": ds["cells"], "formulas": ds["formulas"]},
                    "clean": not r["errors"]}

        @self.tool("build_sheet", "Recalculate a sheet and rebuild its page (sheet.html). Done automatically after every change; use it after editing sheet.json by hand.", {"sheet": STR}, ["sheet"])
        def build_sheet(sheet):
            d = s.sheet_dir(sheet)
            n, _ = sheet_call(SH.build, d)
            return {"ok": True, "cells": n}

        def _data(data_base64, path, what):
            if data_base64:
                import base64
                try:
                    raw = base64.b64decode(data_base64, validate=False)
                except (ValueError, TypeError):
                    raise ToolError("data_base64 is not valid base64")
                if len(raw) > XL.MAX_FILE:
                    raise ToolError("that file is larger than 25 MB")
                return raw
            if path:
                if s.guard is not None:
                    raise ToolError(f"on a shared studio send the {what} as data_base64; a file path on the server is not available")
                try:
                    return open(os.path.expanduser(path), "rb").read()
                except OSError as e:
                    raise ToolError(f"could not read {path}: {e.strerror}")
            raise ToolError(f"give data_base64 (the file's bytes, base64) or, when studio runs on the user's own computer, path")

        @self.tool("import_xlsx", "Make a new sheet from an Excel file. Send the file as data_base64 (its bytes, base64-encoded), or on the user's own computer a path. The result lists what could not be carried over (charts, images, macros, merged cells, conditional formatting, unsupported functions). Tell the user that list. Never overwrites an existing sheet.",
                   {"name": STR, "title": STR, "data_base64": STR, "path": STR}, ["name"])
        def import_xlsx(name, title="", data_base64=None, path=None):
            if not NAME.match(name):
                raise ToolError("a sheet name is lower case letters, digits, - or _")
            raw = _data(data_base64, path, ".xlsx file")
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
                tmp.write(raw)
            try:
                spec, report = sheet_call(XL.import_xlsx, tmp.name)
            finally:
                try:
                    os.remove(tmp.name)
                except OSError:
                    pass
            if title:
                spec["meta"]["title"] = title
            sheet_call(SH.create_from_spec, name, spec, s.decks)
            return {"ok": True, "sheet": name, "report": report}

        @self.tool("import_csv", "Make a new sheet from CSV. Send the text as csv, or data_base64, or on the user's own computer a path. Numbers, percents and ISO dates are typed; the header row is bold and frozen (header false turns that off). Never overwrites an existing sheet.",
                   {"name": STR, "title": STR, "csv": STR, "data_base64": STR, "path": STR, "header": {"type": "boolean"}}, ["name"])
        def import_csv(name, title="", csv=None, data_base64=None, path=None, header=True):
            if not NAME.match(name):
                raise ToolError("a sheet name is lower case letters, digits, - or _")
            if csv:
                text = csv if "\n" in csv else csv + "\n"
            else:
                raw = _data(data_base64, path, "CSV")
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = raw.decode("latin-1")
            spec, report = sheet_call(XL.import_csv, text, title or name.replace("-", " ").title(), header)
            sheet_call(SH.create_from_spec, name, spec, s.decks)
            return {"ok": True, "sheet": name, "report": report}

        @self.tool("export_xlsx", "Write the sheet as an Excel file (formulas, formats, widths and frozen rows kept) next to it in the library, and return where. People download it from the library page. Set include_data to get the file's bytes (base64) in the answer, for files up to 3 MB.",
                   {"sheet": STR, "include_data": {"type": "boolean"}}, ["sheet"])
        def export_xlsx(sheet, include_data=False):
            d = s.sheet_dir(sheet)
            with SH.LOCK:
                p = sheet_call(XL.export, d)
            size = os.path.getsize(p)
            out = {"ok": True, "file": f"{sheet}/{os.path.basename(p)}", "bytes": size}
            if include_data:
                if size > 3 * 1024 * 1024:
                    raise ToolError("that file is over 3 MB: download it from the library instead")
                import base64
                out["data_base64"] = base64.b64encode(open(p, "rb").read()).decode()
            return out

        @self.tool("export_csv", "One tab of a sheet as CSV text, with the values as shown (formats applied).", {"sheet": STR, "tab": STR}, ["sheet"])
        def export_csv(sheet, tab=None):
            d = s.sheet_dir(sheet)
            return {"csv": sheet_call(XL.export_csv, sheet_call(SH.load, d), tab)}

        @self.tool("export_markdown", "A deck, doc or sheet as Markdown text: a deck as an outline of every slide's text (saved edits applied), a doc with headings, lists, quotes and tables, a sheet as one table per tab with values as shown. Charts become data tables. The report lists what Markdown cannot carry (images are referenced, not included; layout, colours and formulas are lost).",
                   {"item": STR}, ["item"])
        def export_markdown(item):
            d = s.item_dir(item)
            try:
                text, notes = EX.markdown(d)
            except EX.ExportError as e:
                raise ToolError(str(e))
            if len(text) > 400_000:
                raise ToolError("that Markdown is over 400 KB: download it from the library instead")
            return {"ok": True, "item": item, "markdown": text, "report": notes}

        @self.tool("export_html", "Write a deck, doc or sheet as one self-contained web page (images embedded, view-only) next to it in the library as <name>-export.html, and return where. People download it from the library page (Export). Set include_data to get the file as base64 (up to 3 MB).",
                   {"item": STR, "include_data": {"type": "boolean"}}, ["item"])
        def export_html(item, include_data=False):
            d = s.item_dir(item)
            try:
                r = EX.export(d, "html")
            except EX.ExportError as e:
                raise ToolError(str(e))
            path = os.path.join(d, f"{item}-export.html")
            with open(path + ".tmp", "wb") as f:
                f.write(r.data)
            os.replace(path + ".tmp", path)
            out = {"ok": True, "file": f"{item}/{item}-export.html", "bytes": len(r.data), "report": r.notes}
            if include_data:
                if len(r.data) > 3 * 1024 * 1024:
                    raise ToolError("that file is over 3 MB: download it from the library instead")
                import base64
                out["data_base64"] = base64.b64encode(r.data).decode()
            return out

        @self.tool("export_pdf", "Write a deck, doc or sheet as a PDF next to it in the library as <name>.pdf. It is drawn by a real browser at the true page size (a doc is A4, a deck is 16:9 slides, one per page), so it looks like the page does. Needs Chrome on the server; the error says if it is missing. A sheet draws its first tab. Returns the file path and a report.",
                   {"item": STR}, ["item"])
        def export_pdf(item):
            return _export_drawn(item, "pdf")

        @self.tool("export_png", "Write a deck, doc or sheet as PNG images next to it in the library: one image for a single page, otherwise a zip of numbered images named <name>-png.zip (a slide or page each). Drawn by a real browser, so it matches the page. Needs Chrome on the server.",
                   {"item": STR}, ["item"])
        def export_png(item):
            return _export_drawn(item, "png")

        def _export_drawn(item, fmt):
            d = s.item_dir(item)
            try:
                r = EX.export(d, fmt)
            except EX.ExportError as e:
                raise ToolError(str(e))
            path = os.path.join(d, r.filename)
            with open(path + ".tmp", "wb") as f:
                f.write(r.data)
            os.replace(path + ".tmp", path)
            return {"ok": True, "file": f"{item}/{r.filename}", "bytes": len(r.data), "report": r.notes}

        @self.tool("export_pptx", "Write a deck as a PowerPoint file (.pptx) next to it in the library as <name>.pptx, and return where. It is a native, editable PowerPoint: every text is a real text box (the slide title is the title placeholder), cards, panels and pills are real shapes, tables are real tables, bar, column, line, area, pie and donut charts are native charts whose data opens in Excel, icons are SVG pictures, and the theme's colours and fonts are the file's theme. Positions come from a real browser, so slides look like the page. Needs Chrome on the server (the error says if it is missing). Read the report: it lists what stayed a picture (diagrams, other chart kinds) and what changed.",
                   {"deck": STR}, ["deck"])
        def export_pptx(deck):
            d = s.item_dir(deck)
            if not os.path.isfile(os.path.join(d, "deck.json")):
                raise ToolError(f"'{deck}' is not a deck. Only decks are exported to PowerPoint.")
            try:
                r = EX.export(d, "pptx")
            except EX.ExportError as e:
                raise ToolError(str(e))
            path = os.path.join(d, f"{deck}.pptx")
            with open(path + ".tmp", "wb") as f:
                f.write(r.data)
            os.replace(path + ".tmp", path)
            return {"ok": True, "file": f"{deck}/{deck}.pptx", "bytes": len(r.data), "report": r.notes}

        @self.tool("export_docx", "Write a doc as a Word file (.docx) next to it in the library as <name>.docx, and return where. It is a native Word document: headings use Heading 1-3, lists are real lists, tables are real tables, bar, column, line, area, pie and donut charts are native charts whose data opens in Excel, the footer has page numbers. Diagrams and other chart kinds are written as text or a data table; the report says which. Set include_data to get the file as base64 (up to 3 MB).",
                   {"doc": STR, "include_data": {"type": "boolean"}}, ["doc"])
        def export_docx(doc, include_data=False):
            d = s.item_dir(doc)
            if not os.path.isfile(os.path.join(d, "doc.json")):
                raise ToolError(f"'{doc}' is not a doc. Decks and sheets are not exported to Word.")
            try:
                r = EX.export(d, "docx")
            except EX.ExportError as e:
                raise ToolError(str(e))
            path = os.path.join(d, f"{doc}.docx")
            with open(path + ".tmp", "wb") as f:
                f.write(r.data)
            os.replace(path + ".tmp", path)
            out = {"ok": True, "file": f"{doc}/{doc}.docx", "bytes": len(r.data), "report": r.notes}
            if include_data:
                if len(r.data) > 3 * 1024 * 1024:
                    raise ToolError("that file is over 3 MB: download it from the library instead")
                import base64
                out["data_base64"] = base64.b64encode(r.data).decode()
            return out

        @self.tool("template_from_item", "Make a template from an existing deck or doc the user points at: its structure, wording, styling and assets become the starter, and its comments, sources and history are left behind. The original is not changed. Give the template a name, a label and a description, and instructions saying what to ask for and what to keep or replace when someone uses it. Works for decks and docs only (not sheets).",
                   {"item": STR, "name": STR, "label": STR, "description": STR, "instructions": STR}, ["item", "name"])
        def template_from_item(item, name, label="", description="", instructions=""):
            who = getattr(s._tl, "ident", None)
            try:
                T.template_from_item(s.ws, s.decks, item, name, label, description, instructions, *(((who.actor, who.kind)) if who is not None else ("agent (local)", "agent")))
            except (ValueError, FileExistsError) as e:
                raise ToolError(str(e))
            return {"ok": True, "template": name}

        @self.tool("update_template", "Change a template: its label, description, instructions (what an agent must ask and follow when filling it in) and starter files. Works on built-in templates too: the first change copies the built-in into the workspace and the original is kept as the first version. Only what you pass changes. starter_files maps a relative path to its full text (adds or replaces); remove_files lists starter files to delete. Every change is recorded in the template's history.",
                   {"name": STR, "label": STR, "description": STR, "instructions": STR, "starter_files": {"type": "object", "additionalProperties": STR},
                    "remove_files": {"type": "array", "items": STR}}, ["name"])
        def update_template(name, label=None, description=None, instructions=None, starter_files=None, remove_files=None):
            who = getattr(s._tl, "ident", None)
            actor, via = (who.actor, who.kind) if who is not None else ("agent (local)", "agent")
            try:
                t = T.update_template(s.ws, name, label, description, instructions, starter_files, remove_files, actor=actor, via=via)
            except (ValueError, FileExistsError) as e:
                raise ToolError(str(e))
            return {"ok": True, "template": {k: t[k] for k in ("name", "kind", "label", "description", "starter")}}

        @self.tool("reset_template", "Put an edited built-in template back to the original. The edited copy is moved to the workspace .trash folder. Only when the user asks.",
                   {"name": STR}, ["name"])
        def reset_template(name):
            try:
                return {"ok": True, "moved_to": T.reset_template(s.ws, name)}
            except ValueError as e:
                raise ToolError(str(e))

        @self.tool("delete_template", "Delete a custom template (for example to redo it, since add_template will not overwrite). Built-in templates cannot be deleted. Items already made from it stay. It is moved to the workspace .trash folder, not erased.",
                   {"name": STR}, ["name"])
        def delete_template(name):
            try:
                return {"ok": True, "moved_to": T.delete_template(s.ws, name)}
            except ValueError as e:
                raise ToolError(str(e))

        @self.tool("delete_item", "Delete one deck, doc or other item from the library. Only when the user asked for it. confirm must repeat the item's name. It is moved to the workspace .trash folder with its history, not erased.",
                   {"name": STR, "confirm": STR}, ["name", "confirm"])
        def delete_item(name, confirm):
            if confirm != name:
                raise ToolError("confirm must repeat the item's name exactly, to be sure you mean it")
            try:
                return {"ok": True, "moved_to": T.delete_item(s.ws, name)}
            except ValueError as e:
                raise ToolError(str(e))

        @self.tool("create_from_template", "Make a new item from a template. A deck template builds a deck; another kind makes a folder the library lists, with its own sources.",
                   {"template": STR, "name": STR, "title": STR}, ["template", "name"])
        def create_from_template(template, name, title=None):
            try:
                folder, t = T.create(s.ws, s.decks, template, name, title)
            except (ValueError, FileExistsError) as e:
                raise ToolError(str(e))
            return {"ok": True, "folder": os.path.relpath(folder, s.ws), "kind": t["kind"], "instructions": t["instructions"]}

        @self.tool("list_layouts", "The slide layouts and their props.", {})
        def list_layouts():
            return {n: {"kind": l["kind"], "doc": l["doc"], "props": l["props"]} for n, l in sorted(layouts.LAYOUTS.items())}

        @self.tool("list_blocks", "The blocks a slide is made of (banner, cards, table, chart, diagram, ...) and their props.", {})
        def list_blocks():
            return {n: {"group": b["group"], "doc": b["doc"], "props": b["props"]} for n, b in sorted(K.BLOCKS.items())}

    # ------------------------------------------------------------ prompts and resources
    def prompts(self):
        ps = [{"name": "new-deck", "description": "Build a new deck from a brief: intake, outline for approval, build, check.",
               "arguments": [{"name": "brief", "description": "What the deck is for, in the user's words", "required": False}]},
              {"name": "new-template", "description": "Make a new template (memo, research note, any kind of document): the agent asks what it needs, then builds and tests it.",
               "arguments": [{"name": "brief", "description": "What the template is for", "required": False}]},
              {"name": "work-comments", "description": "Work through the open review comments on a deck or a doc.", "arguments": [{"name": "deck", "required": True}]}]
        for t in T.list_templates(self.ws):
            if not t["builtin"]:
                ps.append({"name": f"new-{t['name']}", "description": f"{t['label']}: {t['description']}".strip(": "),
                           "arguments": [{"name": "brief", "description": "What it is for, in the user's words", "required": False}]})
        return ps

    def get_prompt(self, name, args):
        args = args or {}
        if name == "new-deck":
            text = ("Build a deck with studio. Read studio://guide first. Ask me for the audience, what the deck must make people decide or do, the sections, and the facts and files you may use. "
                    "Do not write slides until I answer. Then show me an outline (section names and a one-sentence claim per slide) and wait for my yes. "
                    "Build with create_deck and update_slide, record every source I give you with add_source, run check_deck and fix every error. Do not invent any fact.\n\n"
                    + (f"My brief: {args['brief']}" if args.get("brief") else "I will give you the brief now."))
        elif name == "new-template":
            text = ("Make a new studio template with me. Read studio://guide, the section 'Other documents, and making a template'. Ask me, one step at a time and waiting for each answer: "
                    "what kind of document it is and who reads it; its sections and what each must contain; what you must ask a user for before writing, and the tone. "
                    "Then call add_template with specific instructions and starter files, make a test item with create_from_template, show me the result, and fix the template until I am happy. Do not invent anything about my work.\n\n"
                    + (f"What it is for: {args['brief']}" if args.get("brief") else "I will tell you what it is for."))
        elif name == "work-comments":
            text = (f"Work through the open comments on the deck '{args.get('deck', '')}'. Call get_open_comments. If a comment is unclear or needs a fact you do not have, ask me. "
                    "For each one: make the change with update_slide (or the slide tools) for a deck, or update_block / add_block / move_block / delete_block for a doc (a comment's blockId names the block), run check_deck or check_doc, then resolve_comment with a one-line reply. Keep my other edits as they are.")
        elif name.startswith("new-"):
            try:
                t = T.get_template(self.ws, name[4:])
            except ValueError:
                raise ToolError(f"unknown prompt '{name}'")
            text = (f"Make a new {t['label']} using the template '{t['name']}'. Ask me for what you need before writing. Never invent a fact. Record every source I give you with add_source.\n\n"
                    f"Template instructions:\n{t['instructions']}\n\n" + (f"My brief: {args['brief']}" if args.get("brief") else "I will give you the brief now."))
        else:
            raise ToolError(f"unknown prompt '{name}'")
        return {"messages": [{"role": "user", "content": {"type": "text", "text": text}}]}

    def resources(self):
        rs = [{"uri": "studio://guide", "name": "How to build a deck", "mimeType": "text/markdown"},
              {"uri": "studio://catalog", "name": "Layouts and blocks", "mimeType": "application/json"}]
        for t in T.list_templates(self.ws):
            rs.append({"uri": f"studio://template/{t['name']}", "name": f"Template: {t['label']}", "mimeType": "text/markdown"})
        return rs

    def read_resource(self, uri):
        if uri == "studio://guide":
            body, mime = open(os.path.join(HERE, "AGENTS.md"), encoding="utf-8").read(), "text/markdown"
        elif uri == "studio://catalog":
            body, mime = json.dumps({"layouts": self.tools["list_layouts"]["fn"](), "blocks": self.tools["list_blocks"]["fn"]()}, ensure_ascii=False), "application/json"
        elif uri.startswith("studio://template/"):
            try:
                t = T.get_template(self.ws, uri.rsplit("/", 1)[1])
            except ValueError as e:
                raise ToolError(str(e))
            body, mime = f"# {t['label']} ({t['kind']})\n\n{t['description']}\n\n{t['instructions']}\n\nStarter files: {', '.join(t['starter']) or 'none'}\n", "text/markdown"
        else:
            raise ToolError(f"unknown resource '{uri}'")
        return {"contents": [{"uri": uri, "mimeType": mime, "text": body}]}

    def _log(self, tname, hist, targs, out, ident):
        """Record an agent's change in the deck's history. Never lets a logging problem fail the change itself."""
        try:
            action, text, snap = hist
            name = targs.get("deck") or targs.get("doc") or targs.get("sheet") or (out.get("sheet") if isinstance(out, dict) else None) or (out.get("doc") if isinstance(out, dict) else None) or (out.get("deck") if isinstance(out, dict) else None) or targs.get("name")
            folder = os.path.join(self.decks, name) if name else None
            if tname == "create_from_template" and isinstance(out, dict) and out.get("folder"):
                folder = os.path.join(self.ws, out["folder"])
            if not folder or not os.path.isdir(folder):
                return
            actor, via = (ident.actor, ident.kind) if ident is not None else ("agent (local)", "agent")
            fmt = {k: targs.get(k, "") for k in ("slide_id", "block_id", "after", "name", "comment_id", "template", "tab", "range", "start")}
            Hy.record(folder, actor, via, action, text.format(**fmt), snap=snap and any(os.path.isfile(os.path.join(folder, f)) for f in ("deck.json", "doc.json", "sheet.json")))
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------ JSON-RPC
    def handle(self, msg, ident=None):
        """One JSON-RPC message in, one response dict out (None for a notification). ident is who is asking (None = local, full access)."""
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None and method:
            return None
        try:
            if method == "initialize":
                res = {"protocolVersion": PROTOCOL, "serverInfo": {"name": "studio", "version": __version__}, "instructions": INSTRUCTIONS,
                       "capabilities": {"tools": {}, "prompts": {}, "resources": {}}}
            elif method == "ping":
                res = {}
            elif method == "tools/list":
                res = {"tools": [t["def"] for t in self.tools.values()]}
            elif method == "tools/call":
                t = self.tools.get(params.get("name"))
                if not t:
                    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool '{params.get('name')}'"}}
                tname, targs = params.get("name"), params.get("arguments") or {}
                target = str(targs.get("deck") or targs.get("doc") or targs.get("name") or targs.get("template") or "")
                if ident is not None and tname in WRITE_TOOLS and not ident.can_write:
                    if self.guard:
                        self.guard.audit(ident, "tool:" + tname, target, False, "read-only token")
                    return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": "This token is read-only. Ask for a write token to change anything."}], "isError": True}}
                try:
                    hist = HISTORY.get(tname)
                    nm0 = targs.get("deck") or targs.get("doc") or targs.get("sheet")
                    if hist and nm0 and NAME.match(str(nm0)):
                        d0 = os.path.join(self.decks, nm0)
                        if any(os.path.isfile(os.path.join(d0, f)) for f in ("deck.json", "doc.json", "sheet.json")):
                            Hy.ensure_baseline(d0)  # so the state before the first change can be restored
                    self._tl.ident = ident
                    out = t["fn"](**targs)
                    if hist:
                        self._log(tname, hist, targs, out, ident)
                    if self.guard and ident is not None and tname in WRITE_TOOLS:
                        self.guard.audit(ident, "tool:" + tname, target, True)
                    res = {"content": [{"type": "text", "text": json.dumps(out, indent=1, ensure_ascii=False)}]}
                except ToolError as e:
                    if self.guard and ident is not None and tname in WRITE_TOOLS:
                        self.guard.audit(ident, "tool:" + tname, target, False, str(e))
                    res = {"content": [{"type": "text", "text": str(e)}], "isError": True}
                except TypeError as e:
                    res = {"content": [{"type": "text", "text": f"bad arguments: {e}"}], "isError": True}
            elif method == "prompts/list":
                res = {"prompts": self.prompts()}
            elif method == "prompts/get":
                res = self.get_prompt(params.get("name", ""), params.get("arguments"))
            elif method == "resources/list":
                res = {"resources": self.resources()}
            elif method == "resources/read":
                res = self.read_resource(params.get("uri", ""))
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
        except ToolError as e:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": str(e)}}
        except Exception as e:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": res}


def serve_stdio(server):
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            sys.stdout.flush()
            continue
        for m in (msg if isinstance(msg, list) else [msg]):
            r = server.handle(m)
            if r is not None:
                sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
                sys.stdout.flush()


def make_http_handler(server):
    class H(http.server.BaseHTTPRequestHandler):
        def _send(self, code, body=b"", ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _authed(self):
            if not server.token:
                return True
            got = self.headers.get("Authorization", "")
            return got.startswith("Bearer ") and hmac.compare_digest(got[7:].encode(), server.token.encode())

        def do_POST(self):
            if self.path.split("?")[0] != "/mcp":
                return self._send(404, b'{"error":"not found"}')
            if not self._authed():
                return self._send(401, b'{"error":"missing or wrong bearer token"}')
            n = int(self.headers.get("Content-Length", 0))
            if n > 8_000_000:
                return self._send(413, b'{"error":"too large"}')
            try:
                msg = json.loads(self.rfile.read(n))
            except ValueError:
                return self._send(400, b'{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"parse error"}}')
            msgs = msg if isinstance(msg, list) else [msg]
            out = [r for r in (server.handle(m) for m in msgs) if r is not None]
            if not out:
                return self._send(202)
            self._send(200, json.dumps(out if isinstance(msg, list) else out[0], ensure_ascii=False).encode())

        def do_GET(self):
            if self.path.split("?")[0] == "/health":
                return self._send(200, b'{"ok":true}')
            self._send(405, b'{"error":"use POST /mcp"}')

        def log_message(self, *a):
            pass
    return H


def serve_http(server, host="127.0.0.1", port=8790):
    if host not in ("127.0.0.1", "localhost", "::1") and not server.token:
        raise SystemExit("refusing to listen on a public address without a token: set --token or STUDIO_MCP_TOKEN")
    srv = http.server.ThreadingHTTPServer((host, port), make_http_handler(server))
    print(f"studio mcp on http://{host}:{port}/mcp  (workspace {server.ws}; {'token required' if server.token else 'local only, no token'})", file=sys.stderr)
    srv.serve_forever()


def main(argv):
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv and argv.index(k) + 1 < len(argv) else d
    server = Server(opt("--workspace", "."), opt("--token") or os.environ.get("STUDIO_MCP_TOKEN"))
    if "--http" in argv:
        serve_http(server, opt("--host", "127.0.0.1"), int(opt("--port", "8790")))
    else:
        serve_stdio(server)
    return 0
