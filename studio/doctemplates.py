"""Templates for new items: a deck layout, or any other kind of document (memo, research note, brief).

A template is a folder in <workspace>/templates/<name>/:
  template.json   {"name", "kind", "label", "description"}      kind = deck | memo | research | anything you name
  instructions.md what an agent must do to fill it in: the intake questions, the rules, the sections, the tone
  starter/        files copied into the new item (for a deck: deck.json; for another kind: whatever the item starts from)

Creating from a template copies starter/ into <decks root>/<item>/ and writes studio.json there, so the library lists the
item with its sources. For kind "deck" the starter is a deck.json and the deck is built straight away.
Other kinds are shown in the library and carry their sources and instructions. Rendering them to a page is up to the
kind's own starter (for example an index.html), which the library opens.
"""
import json
import os
import re
import shutil
import time

from . import history as Hist

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
BUILTIN = {
    "deck-blank": {"kind": "deck", "label": "Blank deck", "description": "Cover, contents and one placeholder slide per section.",
                   "instructions": "Follow the studio guide (resource studio://guide). Ask for the audience, the decision the deck should drive, the sections, the facts and files you may use. Show an outline of one-sentence claims for approval before building. Record every file, link and answer in sources with add_source."},
}
SHEET_INSTRUCTIONS = ("Follow the studio guide (resource studio://guide), section 'Sheets'. Ask what the sheet is for, who reads it, which columns or "
                      "sections it needs, and where the numbers come from. Put labels in column A and units in the header, write totals as formulas (never typed "
                      "numbers), format money and percents with fmt, freeze the header row, then run check_sheet and fix every error before you hand it over.")
BUILTIN["sheet-blank"] = {"kind": "sheet", "label": "Blank sheet", "description": "A spreadsheet with one tab, a bold header row and two columns.", "instructions": SHEET_INSTRUCTIONS}
BUILTIN["sheet-cap-table"] = {"kind": "sheet", "label": "Shareholding pattern", "description": "A cap table (shareholders, classes, shares, basic and fully diluted %, invested, price per share) with a new-round calculator for dilution and our ownership.", "instructions": SHEET_INSTRUCTIONS + " Shaded cells are inputs; everything else is a formula, so change inputs only. Add a shareholder in the next empty row of the table (rows 2 to 11; to add more, extend the SUM ranges in row 12)."}
BUILTIN["sheet-returns"] = {"kind": "sheet", "label": "Investment return projection", "description": "Bear, base and bull exit scenarios from investment, ownership, dilution and holding period to proceeds, MOIC and IRR, with a sensitivity table.", "instructions": SHEET_INSTRUCTIONS + " Shaded cells are inputs; everything else is a formula. Fill in the inputs, check that probabilities add to 100%, and state the assumptions you were given."}
from . import docs as _docs  # noqa: E402  (the built-in doc templates live next to the doc code)
for _n, (_label, _desc) in _docs.TEMPLATES.items():
    BUILTIN[_n] = {"kind": "doc", "label": _label, "description": _desc, "instructions": _docs.DOC_INSTRUCTIONS}


def _dir(root):
    return os.path.join(root, "templates")


def check_name(name):
    if not isinstance(name, str) or not NAME.match(name):
        raise ValueError("a name is lower case letters, digits, - or _, up to 64 characters, starting with a letter or digit")
    return name


def _tdir(root, name):
    return os.path.join(_dir(root), name)


def _open_comments(folder):
    try:
        return sum(1 for c in json.load(open(os.path.join(folder, "comments.json"), encoding="utf-8")) if c.get("status") != "done")
    except (OSError, ValueError):
        return 0


def list_templates(root):
    """Built-ins first (an edited built-in shows its own label and description), then the templates added to this workspace."""
    out = []
    for n, t in BUILTIN.items():
        d = _tdir(root, n)
        row = {"name": n, "kind": t["kind"], "label": t["label"], "description": t["description"], "builtin": True, "edited": False, "open_comments": 0}
        if os.path.isfile(os.path.join(d, "template.json")):
            try:
                m = json.load(open(os.path.join(d, "template.json"), encoding="utf-8"))
                row.update(label=m.get("label", row["label"]), description=m.get("description", row["description"]), edited=True, open_comments=_open_comments(d))
            except (OSError, ValueError):
                pass
        out.append(row)
    d = _dir(root)
    if os.path.isdir(d):
        for n in sorted(os.listdir(d)):
            if n in BUILTIN:
                continue
            try:
                m = json.load(open(os.path.join(d, n, "template.json"), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            out.append({"name": n, "kind": m.get("kind", "document"), "label": m.get("label", n), "description": m.get("description", ""), "builtin": False,
                        "edited": False, "open_comments": _open_comments(os.path.join(d, n))})
    return out


def get_template(root, name):
    check_name(name)
    if name in BUILTIN and not os.path.isdir(os.path.join(_dir(root), name)):
        t = BUILTIN[name]
        return {"name": name, "kind": t["kind"], "label": t["label"], "description": t["description"], "instructions": t["instructions"], "starter": [], "starter_text": {},
                "builtin": True, "edited": False, "open_comments": 0}
    d = os.path.join(_dir(root), name)
    try:
        m = json.load(open(os.path.join(d, "template.json"), encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(f"no template named '{name}'")
    try:
        ins = open(os.path.join(d, "instructions.md"), encoding="utf-8").read()
    except OSError:
        ins = ""
    files = []
    sd = os.path.join(d, "starter")
    for base, _, fs in os.walk(sd):
        for f in fs:
            files.append(os.path.relpath(os.path.join(base, f), sd))
    text = {}
    for f in sorted(files):
        try:
            data = open(os.path.join(sd, f), encoding="utf-8").read()
            text[f] = data if len(data) <= 20000 else data[:20000] + "\n... (cut: file is longer)"
        except (OSError, UnicodeDecodeError):
            text[f] = "(not a text file)"
    return {"name": name, "kind": m.get("kind", "document"), "label": m.get("label", name), "description": m.get("description", ""), "instructions": ins, "starter": sorted(files),
            "starter_text": text, "builtin": name in BUILTIN, "edited": name in BUILTIN, "open_comments": _open_comments(d)}


def _trash(root, src, label):
    """Never delete outright: move into <workspace>/.trash/<time>-<label>, so a mistake can be put back by hand."""
    import time
    t = os.path.join(root, ".trash")
    os.makedirs(t, mode=0o700, exist_ok=True)
    dst = os.path.join(t, time.strftime("%Y%m%d-%H%M%S") + "-" + label)
    shutil.move(src, dst)
    return os.path.relpath(dst, root)


def delete_template(root, name):
    """Remove a custom template (built-ins cannot be removed). Items already made from it are not touched."""
    check_name(name)
    if name in BUILTIN and not os.path.isdir(os.path.join(_dir(root), name)):
        raise ValueError(f"'{name}' is built in and cannot be deleted")
    d = os.path.join(_dir(root), name)
    if not os.path.isdir(d):
        raise ValueError(f"no template named '{name}'")
    return _trash(root, d, "template-" + name)


def delete_item(root, name):
    """Remove one item (a deck, doc or other document) from the library."""
    check_name(name)
    d = os.path.join(root, "decks", name)
    if not os.path.isdir(d) or not any(os.path.isfile(os.path.join(d, f)) for f in ("deck.json", "doc.json", "sheet.json", "studio.json")):
        raise ValueError(f"no item named '{name}'")
    return _trash(root, d, "item-" + name)


def add_template(root, name, kind, label, description, instructions, starter_files=None, actor="agent", via="agent"):
    """starter_files: {relative path: text}. Never overwrites an existing template."""
    check_name(name)
    check_name(kind)
    d = os.path.join(_dir(root), name)
    if os.path.exists(d) or name in BUILTIN:
        raise FileExistsError(f"a template named '{name}' already exists")
    base = os.path.join(d, "starter")
    for rel in (starter_files or {}):
        if not os.path.normpath(os.path.join(base, rel)).startswith(base + os.sep):
            raise ValueError(f"starter file path '{rel}' leaves the template folder")
    os.makedirs(base)
    json.dump({"name": name, "kind": kind, "label": label or name, "description": description or ""}, open(os.path.join(d, "template.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(d, "instructions.md"), "w", encoding="utf-8").write(instructions or "")
    for rel, text in (starter_files or {}).items():
        dst = os.path.normpath(os.path.join(d, "starter", rel))
        if not dst.startswith(os.path.join(d, "starter") + os.sep):
            raise ValueError(f"starter file path '{rel}' leaves the template folder")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "w", encoding="utf-8").write(text)
    Hist.record(d, actor, via, "created", "Created the template")
    return d


SKIP_COPY = {".history", "comments.json", "sources.json", ".trash"}


def template_from_item(root, items_root, item, name, label="", description="", instructions="", actor="agent", via="agent"):
    """Make a template from an existing deck or doc: its structure, wording, styling and assets become the starter. Its comments,
    sources and history are left behind. The original is not touched."""
    check_name(name)
    check_name(item)
    src = os.path.join(items_root, item)
    kind = "deck" if os.path.isfile(os.path.join(src, "deck.json")) else "doc" if os.path.isfile(os.path.join(src, "doc.json")) else "sheet" if os.path.isfile(os.path.join(src, "sheet.json")) else None
    if not kind:
        raise ValueError(f"'{item}' is not a deck or a doc (only decks, docs and sheets can be turned into templates)")
    d = _tdir(root, name)
    if os.path.exists(d) or name in BUILTIN:
        raise FileExistsError(f"a template named '{name}' already exists")
    dst = os.path.join(d, "starter")
    os.makedirs(d)
    try:
        def ignore(folder, names):
            out = [n for n in names if n in SKIP_COPY or n.endswith((".html", ".xlsx")) and folder == src]
            return out
        shutil.copytree(src, dst, ignore=ignore)
        json.dump({"name": name, "kind": kind, "label": label or name.replace("-", " ").title(), "description": description or f"Made from {item}"}, open(os.path.join(d, "template.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        open(os.path.join(d, "instructions.md"), "w", encoding="utf-8").write(instructions or f"Start from the structure and styling of the original ({item}). Replace its content with the new subject: ask the user what the new one is about, and keep the layout and tone.")
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    Hist.record(d, actor, via, "created", f"Made from {kind} {item}")
    return d


def create(root, items_root, template, name, title=None):
    """Make a new item from a template inside items_root (the decks folder). Returns (folder, template dict)."""
    check_name(name)
    t = get_template(root, template)
    folder = os.path.join(items_root, name)
    if os.path.exists(folder):
        raise FileExistsError(f"{name} already exists; pick another name")
    if t["kind"] == "deck" and not t["starter"]:
        from .scaffold import scaffold
        scaffold(name, title, None, "default", items_root)
        folder = os.path.join(items_root, name)
    elif t["kind"] == "doc" and not t["starter"]:
        folder = _docs.scaffold(name, title, items_root, template if template in _docs.LAYOUTS else "doc-blank")
    elif t["kind"] == "sheet" and not t["starter"]:
        from . import sheet as _sheet
        folder = _sheet.scaffold(name, title, items_root, template if template in _sheet.LAYOUTS else "sheet-blank")
    else:
        os.makedirs(folder)
        sd = os.path.join(_dir(root), template, "starter")
        if os.path.isdir(sd):
            shutil.copytree(sd, folder, dirs_exist_ok=True)
        for jf in ("doc.json", "deck.json", "sheet.json"):
            jp = os.path.join(folder, jf)
            if title and os.path.exists(jp):
                try:
                    spec = json.load(open(jp, encoding="utf-8"))
                    spec.setdefault("meta", {})["title"] = title
                    json.dump(spec, open(jp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
                except (OSError, ValueError):
                    pass
        if t["kind"] == "sheet" and os.path.exists(os.path.join(folder, "sheet.json")):
            from . import sheet as _sheet
            if not os.path.exists(os.path.join(folder, "comments.json")):
                open(os.path.join(folder, "comments.json"), "w").write("[]")
            _sheet.build(folder)
        elif t["kind"] == "doc" and os.path.exists(os.path.join(folder, "doc.json")):
            _docs.build(folder)
        elif t["kind"] == "deck" and os.path.exists(os.path.join(folder, "deck.json")):
            from . import build as B
            os.makedirs(os.path.join(folder, "assets"), exist_ok=True)
            for fn, empty in (("edits.json", "{}"), ("comments.json", "[]")):
                if not os.path.exists(os.path.join(folder, fn)):
                    open(os.path.join(folder, fn), "w").write(empty)
            B.build(folder)
        else:
            meta = {"kind": t["kind"], "kind_label": t["label"], "template": template, "title": title or name.replace("-", " ").title()}
            sj = os.path.join(folder, "studio.json")
            if not os.path.exists(sj):
                json.dump(meta, open(sj, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return folder, t


# ---------------------------------------------------------------- editing, comments, history (built-ins included)
def materialize(root, name):
    """The first time a built-in is changed it gets its own folder in the workspace, which then wins over the built-in.
    The original is kept as the first version, so it can always be restored (or the template reset)."""
    check_name(name)
    d = _tdir(root, name)
    if os.path.isfile(os.path.join(d, "template.json")):
        return d
    if name not in BUILTIN:
        raise ValueError(f"no template named '{name}'")
    t = BUILTIN[name]
    os.makedirs(os.path.join(d, "starter"), exist_ok=True)
    json.dump({"name": name, "kind": t["kind"], "label": t["label"], "description": t["description"]}, open(os.path.join(d, "template.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(d, "instructions.md"), "w", encoding="utf-8").write(t["instructions"])
    Hist.record(d, "built-in", "system", "baseline", "The built-in version, before any change")
    return d


def update_template(root, name, label=None, description=None, instructions=None, starter_files=None, remove_files=None, actor="agent", via="agent", record=True):
    """Change a template's details, instructions or starter files. A built-in is copied into the workspace first. Returns the template."""
    d = materialize(root, name)
    p = os.path.join(d, "template.json")
    m = json.load(open(p, encoding="utf-8"))
    changed = []
    for key, val in (("label", label), ("description", description)):
        if val is not None and val != m.get(key):
            m[key] = str(val)[:300 if key == "label" else 2000]
            changed.append(key)
    if changed:
        json.dump(m, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    if instructions is not None:
        ip = os.path.join(d, "instructions.md")
        old = open(ip, encoding="utf-8").read() if os.path.exists(ip) else ""
        if instructions != old:
            open(ip, "w", encoding="utf-8").write(instructions)
            changed.append("instructions")
    base = os.path.join(d, "starter")
    for rel, text in (starter_files or {}).items():
        dst = os.path.normpath(os.path.join(base, rel))
        if not dst.startswith(base + os.sep):
            raise ValueError(f"starter file path '{rel}' leaves the template folder")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "w", encoding="utf-8").write(text)
        changed.append("starter/" + rel)
    for rel in (remove_files or []):
        dst = os.path.normpath(os.path.join(base, rel))
        if not dst.startswith(base + os.sep) or not os.path.isfile(dst):
            raise ValueError(f"no starter file '{rel}'")
        os.remove(dst)
        changed.append("removed starter/" + rel)
    if changed and record:
        Hist.record(d, actor, via, "edit", "Changed " + ", ".join(changed))
    return get_template(root, name)


def reset_template(root, name):
    """Put an edited built-in back to the original (the edited copy goes to .trash)."""
    check_name(name)
    if name not in BUILTIN:
        raise ValueError(f"'{name}' is not a built-in template; use delete_template to remove it")
    d = _tdir(root, name)
    if not os.path.isdir(d):
        raise ValueError(f"'{name}' has not been changed")
    return _trash(root, d, "template-" + name)


COMMENT_TYPES = ("Edit text", "Add something", "Delete something", "Restructure", "Other")


def _cpath(root, name):
    return os.path.join(_tdir(root, name), "comments.json")


def comments(root, name):
    try:
        return json.load(open(_cpath(root, name), encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save_comments(root, name, rows):
    p = _cpath(root, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    json.dump(rows, open(tmp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    os.replace(tmp, p)


def add_comment(root, name, text, ctype="Other", target=None, actor="someone", via="person"):
    """A comment on a template: on its details, its instructions or one starter file. Agents read it with get_open_comments(template=...)."""
    check_name(name)
    if name not in BUILTIN and not os.path.isdir(_tdir(root, name)):
        raise ValueError(f"no template named '{name}'")
    text = (text or "").strip()
    if not text:
        raise ValueError("write the comment first")
    t = target if isinstance(target, dict) else {}
    kind = t.get("kind") if t.get("kind") in ("details", "instructions", "file") else "instructions"
    row = {"id": "t" + os.urandom(4).hex(), "type": ctype if ctype in COMMENT_TYPES else "Other", "text": text[:2000], "status": "open",
           "target": {"kind": kind, **({"file": str(t.get("file", ""))[:200]} if kind == "file" else {})}, "author": actor, "via": via, "ts": time.time()}
    if name in BUILTIN and not os.path.isfile(os.path.join(_tdir(root, name), "template.json")):
        materialize(root, name)  # comments live in the template's folder
    rows = comments(root, name) + [row]
    _save_comments(root, name, rows)
    return row


def set_comment(root, name, cid, status=None, reply=None, delete=False):
    rows = comments(root, name)
    for c in rows:
        if c.get("id") == cid:
            if delete:
                rows.remove(c)
            else:
                if status in ("open", "done"):
                    c["status"] = status
                if reply is not None:
                    c["reply"], c["replyAt"] = str(reply)[:1000], time.strftime("%-d %b")
            _save_comments(root, name, rows)
            return c
    raise ValueError(f"no comment with id '{cid}'")
