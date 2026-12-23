"""The library: one page that lists everything studio has made, with search.

Each kind of item (today only "deck") registers a detector and a describer. A new kind, such as a doc or a sheet,
calls `register_kind` and its items then appear on the same page with no change to the page itself.

describe(folder) returns: {title, summary, search (list of {anchor, label, text}), color, stats{...}, open (path inside the folder)}
"""
import json
import os
import threading
import time

KINDS = {}


def register_kind(name, label, detect, describe):
    KINDS[name] = {"label": label, "detect": detect, "describe": describe}


# ---------------------------------------------------------------- the deck kind
def _is_deck(folder):
    return os.path.isfile(os.path.join(folder, "deck.json"))


def _read(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return default




_PENDING = {}                 # folder -> page name, pictures waiting to be drawn in the background
_PLOCK = threading.Lock()
_WORKER = [None]


def _drain():
    """Draw the waiting pictures one at a time, off the request that asked for them."""
    while True:
        with _PLOCK:
            if not _PENDING:
                _WORKER[0] = None
                return
            folder, html_name = next(iter(_PENDING.items()))
        try:
            _thumb(folder, html_name, now=True)
        except Exception:  # noqa: BLE001
            pass
        with _PLOCK:
            _PENDING.pop(folder, None)


def _queue(folder, html_name):
    with _PLOCK:
        _PENDING[folder] = html_name
        if _WORKER[0] is None:
            _WORKER[0] = threading.Thread(target=_drain, daemon=True)
            _WORKER[0].start()


_NOW = [True]   # False while the server lists the library: pictures are then drawn in the background


def _thumb(folder, html_name, bg=None, now=None):
    """A picture of the first slide, page or tab, drawn by the same renderer as PNG export. Returns its file name, or None (the page then draws a plain card).
    Kept next to the item and redrawn only when its page is newer."""
    html = os.path.join(folder, html_name)
    png = os.path.join(folder, "thumb-cover-v2.png")
    if not os.path.exists(html):
        return None
    if os.path.exists(png) and os.path.getmtime(png) >= os.path.getmtime(html):
        return "thumb-cover-v2.png"
    if now is None:
        now = _NOW[0]
    try:
        from . import render as RD
        if not RD.available():
            return "thumb-cover-v2.png" if os.path.exists(png) else None
        if not now:   # a library request does not wait for Chrome: show the old picture (or a plain card) now, draw the new one in the background
            _queue(folder, html_name)
            return "thumb-cover-v2.png" if os.path.exists(png) else None
        data = RD.cover(folder)
        tmp = png + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, png)
        for old in ("thumb.png", "thumb-cover.png"):   # earlier versions: the first could come out blank, the second was drawn too small
            if os.path.exists(os.path.join(folder, old)):
                os.remove(os.path.join(folder, old))
        return "thumb-cover-v2.png"
    except Exception:  # noqa: BLE001
        return "thumb-cover-v2.png" if os.path.exists(png) else None


def _describe_deck(folder):
    from . import build as B, check as K
    spec = _read(os.path.join(folder, "deck.json"), None)
    if spec is None:
        raise ValueError("deck.json is not valid JSON")
    out = spec["meta"].get("output", "deck.html")
    html = os.path.join(folder, out)
    deck_json = os.path.join(folder, "deck.json")
    if not os.path.exists(html) or os.path.getmtime(html) < max(os.path.getmtime(deck_json), os.path.getmtime(os.path.join(B.HERE, "engine", "runtime.js")), os.path.getmtime(os.path.join(B.HERE, "engine", "pill.js"))):
        B.build(folder)  # keep the page the library opens in step with deck.json
    r = B.render(folder, collect_errors=True)
    findings = []
    K.static_checks(folder, r, findings, inline_scale=False)
    comments = _read(os.path.join(folder, "comments.json"), [])
    search = [{"anchor": 1, "label": "Cover", "text": K._text(" ".join(str(v) for v in spec["cover"]["props"].values() if isinstance(v, str)))}]
    for p in r.slides:
        search.append({"anchor": p["page"], "label": K._text(p["title"]) or p["id"], "text": K._text(p["body"])})
    bg = spec["cover"]["props"].get("background", {})
    sources = _read(os.path.join(folder, "sources.json"), None)
    return {"title": K._text(spec["meta"]["title"]), "summary": f'{len(r.slides) + 1} slides, {len(spec["sections"])} sections',
            "reference": bool(spec["meta"].get("template")), "description": K._text(str(spec["meta"].get("description") or "")),
            "search": search, "color": bg.get("color", "#073763"), "open": out, "thumb": _thumb(folder, out, bg), "sources": sources,
            "cover_title": K._text(str(spec["cover"]["props"].get("title", ""))),
            "modified": os.path.getmtime(deck_json),
            "stats": {"slides": len(r.slides) + 1, "open_comments": sum(1 for c in comments if c.get("status") != "done"),
                      "errors": sum(1 for f in findings if f["severity"] == "error"),
                      "warnings": sum(1 for f in findings if f["severity"] == "warn")}}


def _is_item(folder):
    return os.path.isfile(os.path.join(folder, "studio.json")) and not _is_deck(folder) and not _is_doc(folder) and not os.path.isfile(os.path.join(folder, "sheet.json"))


def _describe_item(folder):
    """Any other kind of document: a folder with studio.json {kind, kind_label, title, open?} and optionally sources.json."""
    meta = _read(os.path.join(folder, "studio.json"), {})
    entry = meta.get("open")
    return {"kind": meta.get("kind", "document"), "kind_label": meta.get("kind_label", "Document"), "title": meta.get("title") or os.path.basename(folder),
            "summary": meta.get("summary", ""), "search": [], "color": meta.get("color", "#073763"), "open": entry if entry and os.path.exists(os.path.join(folder, entry)) else None,
            "modified": max(os.path.getmtime(os.path.join(folder, f)) for f in os.listdir(folder)) if os.listdir(folder) else os.path.getmtime(folder),
            "thumb": None, "sources": _read(os.path.join(folder, "sources.json"), None), "stats": {}}


def _is_doc(folder):
    return os.path.isfile(os.path.join(folder, "doc.json"))


def _describe_doc(folder):
    from . import docs
    return docs.describe(folder)


register_kind("deck", "Deck", _is_deck, _describe_deck)
register_kind("doc", "Doc", _is_doc, _describe_doc)
def _is_sheet(folder):
    return os.path.isfile(os.path.join(folder, "sheet.json"))


def _describe_sheet(folder):
    from . import sheet
    return sheet.describe(folder)


register_kind("sheet", "Sheet", _is_sheet, _describe_sheet)
register_kind("item", "Document", _is_item, _describe_item)


def _history(folder):
    from . import history as H
    return H.summary(folder)


# ---------------------------------------------------------------- scanning
def scan(root, background=False):
    """List every item under root (one level of folders). A folder that fails to read is shown with its error, never hidden."""
    items = []
    _NOW[0] = not background
    for name in sorted(os.listdir(root)):
        folder = os.path.join(root, name)
        if not os.path.isdir(folder) or name.startswith((".", "_")):
            continue
        for kind, k in KINDS.items():
            if not k["detect"](folder):
                continue
            item = {"id": name, "kind": kind, "kind_label": k["label"]}
            try:
                item.update(k["describe"](folder))
                item["history"] = _history(folder)
                if kind in ("doc", "sheet") and item.get("open") and not item.get("thumb"):
                    item["thumb"] = _thumb(folder, item["open"])
                with _PLOCK:
                    if folder in _PENDING:
                        item["thumb_pending"] = True
                item["open"] = f"{name}/{item['open']}" if item.get("open") else None
                if item.get("thumb"):
                    try:
                        item["thumb_v"] = int(os.path.getmtime(os.path.join(folder, item["thumb"])))   # the page asks for the picture by this number, so the browser can keep it
                    except OSError:
                        pass
                    item["thumb"] = f"{name}/{item['thumb']}"
            except Exception as e:  # noqa: BLE001
                item.update({"title": name, "summary": "", "search": [], "color": "#595959", "open": None, "modified": os.path.getmtime(folder),
                             "stats": {}, "error": f"{type(e).__name__}: {e}"})
            items.append(item)
            break
    items.sort(key=lambda i: -i["modified"])
    # references (for example the slide-design gallery) are starting points for agents, so they live in the Templates view, not the home list
    refs = [i for i in items if i.get("reference")]
    items = [i for i in items if not i.get("reference")]
    return {"generated": time.time(), "kinds": {k: v["label"] for k, v in KINDS.items()}, "items": items, "references": refs}


PAGE = os.path.join(os.path.dirname(__file__), "engine", "studio.html")


def page_html(data=None):
    """The library page. With data, the listing is embedded so the file works opened from disk."""
    html = open(PAGE, encoding="utf-8").read()
    return html.replace("/*{{LIBRARY_DATA}}*/null", json.dumps(data) if data is not None else "null")


def write_static(root, out=None):
    out = out or os.path.join(root, "studio.html")
    open(out, "w", encoding="utf-8").write(page_html(scan(root)))
    return out
