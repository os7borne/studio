"""The changes file: edits and comments in one JSON file, for moving them between a deck opened from disk and its folder.

A deck opened by double-click cannot write to its folder, so the editor offers "Download changes". `studio import`
merges that file back into the deck folder. `studio export` goes the other way: it bakes the saved edits into the HTML.
"""
import json
import os

VERSION = 1


def _load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def merge_into(deck_dir, changes):
    """Merge a changes file into edits.json and comments.json. Imported values win. Returns counts."""
    if changes.get("studio") != VERSION or not isinstance(changes.get("edits", {}), dict) or not isinstance(changes.get("comments", []), list):
        raise ValueError("not a studio changes file (expected {\"studio\": 1, \"edits\": {...}, \"comments\": [...]})")
    ep, cp = os.path.join(deck_dir, "edits.json"), os.path.join(deck_dir, "comments.json")
    edits = _load(ep, {})
    n_e = len(changes.get("edits", {}))
    edits.update(changes.get("edits", {}))
    for k in [k for k, v in edits.items() if v is None]:
        del edits[k]
    comments = {c["id"]: c for c in _load(cp, []) if "id" in c}
    for c in changes.get("comments", []):
        if "id" in c:
            comments[c["id"]] = c
    json.dump(edits, open(ep, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(list(comments.values()), open(cp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return {"edits": n_e, "comments": len(changes.get("comments", []))}


def export_html(deck_dir, view_only=False, comments=False):
    """The built deck with the saved edits baked in, so a copy of the file shows the final state with no server."""
    from . import build as B
    r = B.render(deck_dir)
    baked = {"edits": _load(os.path.join(deck_dir, "edits.json"), {}), "comments": _load(os.path.join(deck_dir, "comments.json"), []) if comments else []}
    inject = f"const BAKED={json.dumps(baked, ensure_ascii=False)};const VIEW_ONLY={'true' if view_only else 'false'};"
    return r.html.replace("<script>const BAKED=null;const VIEW_ONLY=false;", "<script>" + inject.replace("</", "<\\/"), 1)
