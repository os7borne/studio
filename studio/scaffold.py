"""studio new: create a starter deck that builds and opens straight away.

The starter has a cover, a contents slide and one placeholder slide per section. Placeholder text starts with TODO,
so `studio check` keeps flagging it until it is replaced.
"""
import json
import os
import re

from . import build as B


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "slide"


def scaffold(name, title=None, sections=None, theme="default", root="decks"):
    """Create <root>/<name>/ (or <name> if it contains a slash). Returns the deck folder."""
    folder = name if os.sep in name or "/" in name else os.path.join(root, name)
    if os.path.exists(folder):
        raise FileExistsError(f"{folder} already exists; pick another name or delete it first")
    if not os.path.exists(os.path.join(B.HERE, "themes", theme + ".json")) and not os.path.exists(os.path.join(folder, "themes", theme + ".json")):
        raise ValueError(f"unknown theme '{theme}'")
    title = title or name.replace("-", " ").replace("_", " ").title()
    sections = sections or ["Context", "Approach", "Next steps"]
    tags, slides, seen = [], [], set()
    slides.append({"id": "contents", "tag": "CONTENTS", "label": "Contents", "title": "Contents", "layout": "section-index", "props": {}})
    for n in sections:
        sid = slug(n)
        if sid in seen or sid in ("cover", "contents"):
            raise ValueError(f"section name '{n}' gives a duplicate slide id '{sid}'")
        seen.add(sid)
        tag = n.upper()
        tags.append({"tag": tag, "name": n})
        slides.append({"id": sid, "section": tag, "label": n, "layout": "blocks",
                       "title": f"TODO: a one-sentence claim for the {n} slide",
                       "props": {"blocks": [{"type": "banner", "html": "TODO: the one thing to take away from this slide"},
                                            {"type": "bullets", "items": ["TODO: first point", "TODO: second point", "TODO: third point"]}]}})
    deck = {"meta": {"title": title, "theme": theme, "home": "contents", "output": "deck.html"},
            "cover": {"layout": "cover", "props": {"title": title, "subtitle": "TODO: subtitle or date", "link_text": "Contents &rarr;", "link_to": "contents",
                                                   "background": {"color": B.load_theme(theme, folder)["tokens"]["navy"]}}},
            "sections": tags, "slides": slides}
    os.makedirs(os.path.join(folder, "assets"))
    with open(os.path.join(folder, "deck.json"), "w", encoding="utf-8") as f:
        json.dump(deck, f, indent=1, ensure_ascii=False)
    for fn, empty in (("edits.json", "{}"), ("comments.json", "[]")):
        with open(os.path.join(folder, fn), "w") as f:
            f.write(empty)
    B.build(folder)
    return folder
