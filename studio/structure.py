"""Slide structure: move, duplicate, delete and add slides in deck.json, safely.

Every operation list is applied to a copy, the copy is validated by building it, and only then is deck.json written
(the previous file is kept as deck.json.bak). If anything fails nothing is written and the reason is returned.
Edits and comments follow slide ids, so they stay attached to the slides they were made on.

ops: {"op": "move", "id": X, "after": Y | "before": Y}
     {"op": "dup", "id": X}                      copy of X placed right after it, id X-copy, X-copy-2, ...
     {"op": "delete", "id": X}
     {"op": "add", "after": Y, "title": "...", "id": "optional"}   a blank placeholder slide next to Y
     {"op": "add", "after": Y, "slide": {...}}   a finished slide (id, title, layout, props) next to Y
     {"op": "replace", "id": X, "slide": {...}}  swap the content of slide X; its id and section stay
A slide takes the section of the slide it is placed next to.
"""
import copy
import json
import os
import re

from . import build as B

LOCK_NOTE = "slides must stay in section order; a section cannot be left empty"


class OpError(ValueError):
    pass


def _idx(slides, sid):
    if sid == "cover":
        raise OpError("the cover is always the first page; place slides after the contents or another slide")
    for i, s in enumerate(slides):
        if s["id"] == sid:
            return i
    raise OpError(f"no slide with id '{sid}'")


def _new_id(slides, base):
    base = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-") or "slide"
    ids = {s["id"] for s in slides}
    if base not in ids:
        return base
    n = 2
    while f"{base}-{n}" in ids:
        n += 1
    return f"{base}-{n}"


def _place(slides, slide, i, side):
    """Insert `slide` before or after index i. A slide with its own tag (contents, summary) stays outside the sections;
    any other slide takes the section of its new neighbour. Section order is then checked by the validation in apply()."""
    nb = slides[i]
    if not (slide.get("tag") and not slide.get("section")):
        if nb.get("section"):
            slide["section"] = nb["section"]
        elif not slide.get("section"):
            raise OpError(f"'{nb['id']}' is not inside a section; put the new slide next to a slide that is")
    slides.insert(i + (1 if side == "after" else 0), slide)


def apply_to_spec(spec, ops, copies=None):
    """copies, when given, is filled with (original id, new id) for every duplicated slide."""
    slides = spec["slides"]
    for o in ops:
        kind = o.get("op")
        if kind == "move":
            i = _idx(slides, o["id"])
            side = "after" if "after" in o else "before"
            target = o.get(side)
            if target == o["id"]:
                continue
            s = slides.pop(i)
            _place(slides, s, _idx(slides, target), side)
        elif kind == "dup":
            i = _idx(slides, o["id"])
            c = copy.deepcopy(slides[i])
            c["id"] = _new_id(slides, o["id"] + "-copy")
            c["label"] = c.get("label", c["id"]) + " (copy)"
            slides.insert(i + 1, c)
            if copies is not None:
                copies.append((o["id"], c["id"]))
        elif kind == "delete":
            i = _idx(slides, o["id"])
            if slides[i]["id"] == spec["meta"].get("home"):
                raise OpError(f"'{o['id']}' is the deck's home slide and cannot be deleted")
            slides.pop(i)
        elif kind == "replace":
            i = _idx(slides, o["id"])
            new = copy.deepcopy(o["slide"])
            new["id"] = slides[i]["id"]
            new.setdefault("label", slides[i].get("label", new["id"]))
            for k in ("section", "tag"):
                if k in slides[i]:
                    new[k] = slides[i][k]
            slides[i] = new
        elif kind == "add" and o.get("slide"):
            i = _idx(slides, o["after"])
            new = copy.deepcopy(o["slide"])
            if not new.get("title") or not new.get("layout"):
                raise OpError("a new slide needs a title and a layout")
            new["id"] = _new_id(slides, new.get("id") or new["title"])
            new.setdefault("label", new["title"][:40])
            _place(slides, new, i, "after")
        elif kind == "add":
            i = _idx(slides, o["after"])
            title = o.get("title") or "TODO: a one-sentence claim for this slide"
            s = {"id": _new_id(slides, o.get("id") or (o["title"] if o.get("title") else "new-slide")), "label": (o.get("title") or "New slide")[:40],
                 "title": title, "layout": "blocks",
                 "props": {"blocks": [{"type": "banner", "html": "TODO: the one thing to take away from this slide"},
                                      {"type": "bullets", "items": ["TODO: first point", "TODO: second point"]}]}}
            _place(slides, s, i, "after")
        else:
            raise OpError(f"unknown operation '{kind}'")
    return spec


def follow_edits(deck_dir, new_ids, copies):
    """Keep edits.json right after slides were added. A new slide that takes the id of one deleted earlier does not get the boxes that were added to that one,
    and a duplicated slide gets the hand edits, text boxes and pictures of the slide it came from. Returns {slide id: its edits} for the new slides."""
    path = os.path.join(deck_dir, "edits.json")
    if not new_ids or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        edits = json.load(f)
    before = json.dumps(edits)
    for sid in new_ids:
        for k in [k for k, v in edits.items() if k.startswith(sid + ":") and isinstance(v, dict) and v.get("add")]:
            del edits[k]
    for old, sid in copies:
        for k, v in list(edits.items()):
            if k.startswith(old + ":"):
                edits[sid + k[len(old):]] = copy.deepcopy(v)
    if json.dumps(edits) != before:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(edits, f, indent=1, ensure_ascii=False)
        os.replace(path + ".tmp", path)
    return {sid: {k: v for k, v in edits.items() if k.startswith(sid + ":")} for sid in new_ids}


def apply(deck_dir, ops):
    """Apply ops to deck.json. Returns {"slides": [ids]} or raises OpError with a plain-language reason."""
    path = os.path.join(deck_dir, "deck.json")
    raw = open(path, encoding="utf-8").read()
    try:
        before = B.render(deck_dir).pieces
    except Exception:  # noqa: BLE001  an old deck that does not render still gets its change; the page then reloads
        before = {}
    copies = []
    spec = apply_to_spec(json.loads(raw), ops, copies)
    after = None
    try:
        B.Deck(spec, deck_dir)  # sections contiguous and non-empty, ids unique, section names known
        tmp = os.path.join(deck_dir, ".validate")
        os.makedirs(tmp, exist_ok=True)
        json.dump(spec, open(os.path.join(tmp, "deck.json"), "w", encoding="utf-8"))
        for d in ("assets",):
            if os.path.isdir(os.path.join(deck_dir, d)) and not os.path.exists(os.path.join(tmp, d)):
                os.symlink(os.path.abspath(os.path.join(deck_dir, d)), os.path.join(tmp, d))
        after = B.render(tmp)  # links such as link_to and {{page:id}} must still resolve
    except (ValueError, KeyError) as e:
        msg = str(e).strip("'")
        if "contiguous" in msg or "has no slides" in msg:
            msg += f" ({LOCK_NOTE})"
        raise OpError(msg)
    finally:
        import shutil
        shutil.rmtree(os.path.join(deck_dir, ".validate"), ignore_errors=True)
    open(path + ".bak", "w", encoding="utf-8").write(raw)
    json.dump(spec, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    old_ids = {s["id"] for s in json.loads(raw)["slides"]}
    new_edits = follow_edits(deck_dir, [s["id"] for s in spec["slides"] if s["id"] not in old_ids], copies)
    B.build(deck_dir)
    out = {"slides": [s["id"] for s in spec["slides"]]}
    if new_edits:
        out["edits"] = new_edits
    if after is not None and before:
        # what an open page needs to update itself without reloading: the markup of only the slides that changed (a new slide, or a page number that moved)
        out["slide_html"] = {k: v for k, v in after.pieces.items() if before.get(k) != v}
        out["secs"] = after.secs
    return out
