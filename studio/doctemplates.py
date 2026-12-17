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

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
BUILTIN = {
    "deck-blank": {"kind": "deck", "label": "Blank deck", "description": "Cover, contents and one placeholder slide per section.",
                   "instructions": "Follow the studio guide (resource studio://guide). Ask for the audience, the decision the deck should drive, the sections, the facts and files you may use. Show an outline of one-sentence claims for approval before building. Record every file, link and answer in sources with add_source."},
}
from . import docs as _docs  # noqa: E402  (the built-in doc templates live next to the doc code)
for _n, (_label, _desc) in _docs.TEMPLATES.items():
    BUILTIN[_n] = {"kind": "doc", "label": _label, "description": _desc, "instructions": _docs.DOC_INSTRUCTIONS}


def _dir(root):
    return os.path.join(root, "templates")


def check_name(name):
    if not isinstance(name, str) or not NAME.match(name):
        raise ValueError("a name is lower case letters, digits, - or _, up to 64 characters, starting with a letter or digit")
    return name


def list_templates(root):
    out = [{"name": n, "kind": t["kind"], "label": t["label"], "description": t["description"], "builtin": True} for n, t in BUILTIN.items()]
    d = _dir(root)
    if os.path.isdir(d):
        for n in sorted(os.listdir(d)):
            try:
                m = json.load(open(os.path.join(d, n, "template.json"), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if n in BUILTIN:
                continue
            out.append({"name": n, "kind": m.get("kind", "document"), "label": m.get("label", n), "description": m.get("description", ""), "builtin": False})
    return out


def get_template(root, name):
    check_name(name)
    if name in BUILTIN and not os.path.isdir(os.path.join(_dir(root), name)):
        t = BUILTIN[name]
        return {"name": name, "kind": t["kind"], "label": t["label"], "description": t["description"], "instructions": t["instructions"], "starter": []}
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
    return {"name": name, "kind": m.get("kind", "document"), "label": m.get("label", name), "description": m.get("description", ""), "instructions": ins, "starter": sorted(files)}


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
    if not os.path.isdir(d) or not any(os.path.isfile(os.path.join(d, f)) for f in ("deck.json", "doc.json", "studio.json")):
        raise ValueError(f"no item named '{name}'")
    return _trash(root, d, "item-" + name)


def add_template(root, name, kind, label, description, instructions, starter_files=None):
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
    else:
        os.makedirs(folder)
        sd = os.path.join(_dir(root), template, "starter")
        if os.path.isdir(sd):
            shutil.copytree(sd, folder, dirs_exist_ok=True)
        if t["kind"] == "doc" and os.path.exists(os.path.join(folder, "doc.json")):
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
