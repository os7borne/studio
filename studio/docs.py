"""Docs: A4 documents made of blocks that flow across pages.

A doc is a folder with doc.json:

    {"meta": {"title", "subtitle", "author", "date", "theme", "output": "doc.html"},
     "blocks": [{"id": "intro", "type": "heading", "level": 1, "html": "..."}, {"id": "p1", "type": "paragraph", "html": "..."}, ...]}

Any block a slide can use (table, chart, diagram, cards, banner, image ...) works here too, plus the text blocks in this file.
The browser measures each block and flows it onto A4 pages (the same page you print or save as PDF). Blocks never split across
pages; a `pagebreak` block forces a new page. Edit operations mirror the slide ones in structure.py:
add / replace / move / dup / delete, and `meta`.
"""
import copy
import html
import json
import os
import re
import shutil

from . import blocks as K, components, history
from .blocks import block, _st
from .clean import clean_block, clean_html
from .security import keep_owner
from .build import HERE, load_theme, theme_root, _share_tags


class OpError(Exception):
    pass


# ------------------------------------------------------------------ text blocks only docs use
def _al(b):
    """Block alignment (left is the default) and indent (0 to 4 steps of 0.5 inch) as an inline style."""
    st = []
    if b.get("align") in ("center", "right"):
        st.append(f"text-align:{b['align']}")
    n = _indent(b)
    if n:
        st.append(f"margin-left:{n * 36}px")
    return f' style="{";".join(st)}"' if st else ""


def _indent(b):
    try:
        return max(0, min(4, int(b.get("indent") or 0)))
    except (TypeError, ValueError):
        return 0


@block("heading", doc="Heading. level 1 (section), 2 (sub-section) or 3 (small heading). align: left (default) | center | right.", props={"level": "1|2|3", "html": "html", "align": "left|center|right"}, group="doc")
def heading(b, ctx):
    lv = min(3, max(1, int(b.get("level", 2))))
    return f'<h{lv + 1} class="dh dh{lv}"{_al(b)}>{b["html"]}</h{lv + 1}>'


@block("paragraph", doc="A paragraph of body text. Inline <b>, <i>, <u>, <a> and <span style=\"color:#RRGGBB\"> allowed. align: left (default) | center | right.", props={"html": "html", "align": "left|center|right", "indent": "0 to 4"}, group="doc")
def paragraph(b, ctx):
    return f'<p class="dp"{_al(b)}>{b["html"]}</p>'


@block("numbered", doc="Numbered list.", props={"items": "[html]"}, group="doc")
def numbered(b, ctx):
    return '<ol class="dol">' + "".join(f"<li>{x}</li>" for x in b["items"]) + "</ol>"


@block("quote", doc="Pull quote with an optional attribution. align: left (default) | center | right.", props={"html": "html", "by": "attribution (optional)", "align": "left|center|right"}, group="doc")
def quote(b, ctx):
    by = f'<div class="dqby">{b["by"]}</div>' if b.get("by") else ""
    return f'<blockquote class="dq"{_al(b)}><p>{b["html"]}</p>{by}</blockquote>'


@block("rule", doc="A thin horizontal line.", props={}, group="doc")
def rule(b, ctx):
    return '<hr class="drule">'


@block("pagebreak", doc="Start a new page here.", props={}, group="doc")
def pagebreak(b, ctx):
    return '<div class="dpb" data-pagebreak="1"></div>'


EDITABLE = {"heading": "html", "paragraph": "html", "quote": "html", "note": "html", "lead": "html", "banner": "html"}
LISTS = {"bullets", "numbered"}

# What "+ Add" creates, and what an agent can copy. Every one is valid as written.
STARTERS = {
    "heading": {"type": "heading", "level": 2, "html": "New heading"},
    "paragraph": {"type": "paragraph", "html": "Write here."},
    "bullets": {"type": "bullets", "items": ["First point", "Second point"]},
    "numbered": {"type": "numbered", "items": ["First step", "Second step"]},
    "quote": {"type": "quote", "html": "A sentence worth pulling out.", "by": ""},
    "callout": {"type": "banner", "html": "The one thing to take away."},
    "note": {"type": "note", "html": "Source or footnote."},
    "table": {"type": "table", "columns": ["Item", "Value"], "rows": [["First", "1"], ["Second", "2"]]},
    "chart": {"type": "chart", "chart": "bar", "categories": ["A", "B", "C"], "series": [{"name": "Series", "values": [3, 5, 4]}], "source": "Source: ..."},
    "diagram": {"type": "diagram", "diagram": "process", "steps": [{"label": "Step one", "sub": ""}, {"label": "Step two", "sub": ""}]},
    "rule": {"type": "rule"},
    "pagebreak": {"type": "pagebreak"},
}


# ------------------------------------------------------------------ a document's content
def is_doc(folder):
    return os.path.isfile(os.path.join(folder, "doc.json"))


def slug(text, fallback="block"):
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", str(text)).lower()).strip("-")[:30]
    return s or fallback


def _ids(blocks):
    return [b.get("id") for b in blocks]


def _new_id(blocks, base):
    base, n, have = slug(base), 2, set(_ids(blocks))
    cand = base
    while cand in have:
        cand, n = f"{base}-{n}", n + 1
    return cand


def ensure_ids(spec):
    seen = set()
    for b in spec["blocks"]:
        if not b.get("id") or b["id"] in seen:
            b["id"] = _new_id([x for x in spec["blocks"] if x is not b and x.get("id")], b.get("type", "block"))
        seen.add(b["id"])
    return spec


def _idx(blocks, bid):
    for i, b in enumerate(blocks):
        if b.get("id") == bid:
            return i
    raise OpError(f"no block with id '{bid}'")


def _valid(b):
    if not isinstance(b, dict) or b.get("type") not in K.BLOCKS:
        raise OpError(f"unknown block type '{b.get('type') if isinstance(b, dict) else b}'. Available: {', '.join(sorted(K.BLOCKS))}")


def apply_to_spec(spec, ops):
    bl = spec["blocks"]
    for o in ops:
        kind = o.get("op")
        if kind == "meta":
            for k, v in (o.get("meta") or {}).items():
                if k in ("title", "subtitle", "author", "date", "description"):
                    spec["meta"][k] = clean_html(str(v))
        elif kind == "replace":
            i = _idx(bl, o["id"])
            _valid(o["block"])
            new = clean_block(o["block"])
            new["id"] = bl[i]["id"]
            bl[i] = new
        elif kind == "add":
            _valid(o["block"])
            new = clean_block(copy.deepcopy(o["block"]))
            new["id"] = _new_id(bl, new.get("id") or new.get("html") or new["type"])
            at = 0 if o.get("after") in (None, "", "start") else _idx(bl, o["after"]) + 1
            bl.insert(at, new)
        elif kind == "move":
            i = _idx(bl, o["id"])
            side = "after" if "after" in o else "before"
            if o.get(side) == o["id"]:
                continue
            b = bl.pop(i)
            j = _idx(bl, o[side])
            bl.insert(j + (1 if side == "after" else 0), b)
        elif kind == "dup":
            i = _idx(bl, o["id"])
            c = copy.deepcopy(bl[i])
            c["id"] = _new_id(bl, o["id"] + "-copy")
            bl.insert(i + 1, c)
        elif kind == "delete":
            bl.pop(_idx(bl, o["id"]))
        elif kind == "blocks":  # put the whole block list back (the editor's Undo and Redo)
            new = o.get("blocks")
            if not isinstance(new, list) or not new:
                raise OpError("blocks must be a non-empty list")
            for b in new:
                _valid(b)
            bl[:] = clean_block(copy.deepcopy(new))
        else:
            raise OpError(f"unknown operation '{kind}'")
    return spec


def apply(folder, ops):
    """Apply ops to doc.json, validating by building a copy first. Raises OpError with a plain reason; nothing is written on failure."""
    path = os.path.join(folder, "doc.json")
    spec = json.load(open(path, encoding="utf-8"))
    before = {b["id"]: json.dumps(b, sort_keys=True) for b in ensure_ids(spec)["blocks"]}
    spec = apply_to_spec(spec, ops)
    parts = {}
    render_html(spec, folder, parts=parts)  # raises if any block fails to render
    bak = path + ".bak"
    shutil.copyfile(path, bak)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1, ensure_ascii=False)
    os.replace(path + ".tmp", path)   # in one step, so there is never a moment without a doc.json
    keep_owner(path)
    build(folder)
    # what a page that is already open needs to update itself without reloading: the new block list, and the markup of only the blocks that are new or changed
    now = {b["id"]: json.dumps(b, sort_keys=True) for b in spec["blocks"]}
    changed = {bid: h for bid, h in parts.items() if before.get(bid) != now[bid]}
    return {"blocks": _ids(spec["blocks"]), "spec_blocks": spec["blocks"], "html": changed}


# ------------------------------------------------------------------ rendering
class Ctx:
    def __init__(self, deck_dir):
        self.deck_dir, self.current, self.warnings = deck_dir, "doc", []

    def warn(self, msg):
        self.warnings.append(msg)


def render_html(spec, folder, errors=None, parts=None):
    """The whole doc as one HTML page. With `errors` (a list), a block that fails renders as a red box and is reported instead of raising. With `parts` (a dict), it is filled with each block's markup by id."""
    meta = spec["meta"]
    theme = load_theme(meta.get("theme", "default"), folder)
    components.configure(theme)
    ctx = Ctx(folder)
    ensure_ids(spec)
    out = []
    for b in spec["blocks"]:
        try:
            _valid(b)
            inner = K.BLOCKS[b["type"]]["fn"](b, ctx)
        except Exception as e:  # noqa: BLE001
            if errors is None:
                raise OpError(f"block '{b.get('id')}': {type(e).__name__}: {e}")
            errors.append((b.get("id"), f"{type(e).__name__}: {e}"))
            inner = '<div style="color:#990000;font-size:20px">This block failed to render</div>'
        ed = EDITABLE.get(b.get("type"), "")
        one = f'<div class="blk" data-bid="{html.escape(str(b["id"]))}" data-type="{b["type"]}" data-ed="{ed}">{inner}</div>'
        out.append(one)
        if parts is not None:
            parts[b["id"]] = one
    css = open(os.path.join(HERE, "engine", "style.css"), encoding="utf-8").read().replace("/*{{THEME_ROOT}}*/", theme_root(theme))
    css += open(os.path.join(HERE, "engine", "doc.css"), encoding="utf-8").read()
    js = "".join(open(os.path.join(HERE, "engine", f), encoding="utf-8").read() for f in ("viz.js", "pill.js", "doc.js"))
    data = json.dumps({"spec": spec, "starters": STARTERS, "editable": EDITABLE, "lists": sorted(LISTS), "footer": theme["chrome"]["footer"]}, ensure_ascii=False).replace("</", "<\\/")
    q = lambda t: html.escape(re.sub(r"<[^>]+>", "", str(t)), quote=True)
    return "\n".join([
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 64 64%22%3E%3Crect width=%2264%22 height=%2264%22 rx=%2214%22 fill=%22%231A4F9C%22/%3E%3Cg stroke=%22%23fff%22 stroke-opacity=%22.14%22 stroke-width=%22.5%22 fill=%22none%22%3E%3Cpath d=%22M8 6V58M6 8H58%22/%3E%3Cpath d=%22M16 6V58M6 16H58%22/%3E%3Cpath d=%22M24 6V58M6 24H58%22/%3E%3Cpath d=%22M32 6V58M6 32H58%22/%3E%3Cpath d=%22M40 6V58M6 40H58%22/%3E%3Cpath d=%22M48 6V58M6 48H58%22/%3E%3Cpath d=%22M56 6V58M6 56H58%22/%3E%3C/g%3E%3Cg stroke=%22%23fff%22 stroke-opacity=%22.55%22 stroke-width=%22.7%22 fill=%22none%22%3E%3Ccircle cx=%2232%22 cy=%2232%22 r=%2221%22 stroke-dasharray=%222 1.6%22/%3E%3Cpath d=%22M6 16.7H58M6 47.3H58%22 stroke-dasharray=%223 2%22/%3E%3Cpath d=%22M10 10v5M10 10h5M54 10v5M54 10h-5M10 54v-5M10 54h5M54 54v-5M54 54h-5%22 stroke-opacity=%22.8%22/%3E%3C/g%3E%3Cpath transform=%22translate%2818.89 46.59%29 scale%280.0285 -0.0285%29%22 d=%22M498 1050Q582 1050 645 1038Q709 1025 775 1000L816 721H784L620 993L711 905Q656 954 606 975Q556 995 499 995Q412 995 367 963Q322 932 322 868Q322 832 340 803Q357 774 411 746Q464 718 574 684Q655 659 711 625Q766 591 800 548Q833 505 848 453Q863 401 863 339Q863 232 804 149Q746 67 643 20Q540 -26 405 -26Q305 -26 234 -11Q163 4 111 29L57 350H94L284 28L223 86Q250 67 282 54Q313 42 347 35Q381 29 414 29Q501 29 559 72Q617 115 617 202Q617 236 605 264Q592 292 564 316Q535 341 486 363Q437 386 363 407Q264 437 202 478Q139 519 109 577Q80 635 80 711Q80 814 134 890Q188 966 283 1008Q377 1050 498 1050Z%22 fill=%22%23fff%22/%3E%3C/svg%3E"><title>{q(meta["title"])}</title>',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        _share_tags({"title": meta["title"], "description": meta.get("description") or meta.get("subtitle") or "A document"}, 0).replace("0 slides", "document"),
        f'<link rel="preconnect" href="https://fonts.googleapis.com"><link href="{theme["fonts_href"]}" rel="stylesheet">',
        f"<style>{css}</style></head><body class='doc'>",
        '<div id="bar" class="edtb"></div><div id="flow">' + "".join(out) + '</div><div id="pages"></div><div id="toast"></div>',
        f"<script>const DOCDATA={data};{js}</script></body></html>"])


def build(folder):
    spec = json.load(open(os.path.join(folder, "doc.json"), encoding="utf-8"))
    out = spec["meta"].get("output", "doc.html")
    html_text = render_html(spec, folder)
    with open(os.path.join(folder, out), "w", encoding="utf-8") as f:
        f.write(html_text)
    return len(spec["blocks"]), os.path.join(folder, out)


# ------------------------------------------------------------------ checks (static: what is knowable without a browser)
def check(folder):
    spec = json.load(open(os.path.join(folder, "doc.json"), encoding="utf-8"))
    errors, findings = [], []
    render_html(spec, folder, errors)
    for bid, msg in errors:
        findings.append({"block": bid, "severity": "error", "rule": "render", "message": msg})
    for b in spec["blocks"]:
        text = json.dumps(b, ensure_ascii=False)
        if "TODO" in text:
            findings.append({"block": b["id"], "severity": "warn", "rule": "todo", "message": "still contains TODO text"})
        if b["type"] == "chart" and not b.get("source"):
            findings.append({"block": b["id"], "severity": "warn", "rule": "chart-source", "message": "chart has no source line"})
    heads = [b for b in spec["blocks"] if b["type"] == "heading"]
    if not heads:
        findings.append({"block": "*", "severity": "info", "rule": "headings", "message": "no headings: long documents are easier to scan with some"})
    if not (spec["meta"].get("title") or "").strip() or "TODO" in spec["meta"].get("title", ""):
        findings.append({"block": "*", "severity": "warn", "rule": "title", "message": "the document has no real title"})
    try:
        cm = json.load(open(os.path.join(folder, "comments.json"), encoding="utf-8"))
    except (OSError, ValueError):
        cm = []
    open_cm = [c for c in cm if c.get("status") != "done"]
    if open_cm:
        findings.append({"block": "*", "severity": "info", "rule": "open-comments", "message": f"{len(open_cm)} open comment(s) on: " + ", ".join(sorted({str(c.get('blockId')) for c in open_cm}))})
    c = {s: sum(1 for f in findings if f["severity"] == s) for s in ("error", "warn", "info")}
    return {"counts": c, "findings": findings}


# ------------------------------------------------------------------ starting a doc
def H(level, text):
    return {"type": "heading", "level": level, "html": text}


def P(text):
    return {"type": "paragraph", "html": text}


LAYOUTS = {
    "doc-blank": [H(1, "TODO: first heading"), P("TODO: write here.")],
    "memo": [
        {"type": "table", "columns": ["Memo", ""], "cols": "1fr 4fr", "align": ["left", "left"], "rows": [["To", "TODO: recipient"], ["From", "TODO: author"], ["Date", "TODO: date"], ["Subject", "TODO: one line"]]},
        {"type": "banner", "html": "TODO: the decision or action this memo asks for, in one sentence"},
        H(2, "Background"), P("TODO: why this is on the table now."),
        H(2, "Recommendation"), {"type": "bullets", "items": ["TODO: first recommendation", "TODO: second recommendation"]},
        H(2, "Next steps"), {"type": "numbered", "items": ["TODO: who does what by when"]}],
    "research-note": [
        {"type": "banner", "html": "TODO: the finding in one sentence"},
        H(1, "Summary"), P("TODO: three or four sentences a busy reader can stop at."),
        H(1, "What we looked at"), P("TODO: question, scope and sources used."),
        H(1, "Findings"), {"type": "bullets", "items": ["TODO: finding one", "TODO: finding two"]},
        H(1, "What it means"), P("TODO: implications, caveats and open questions."),
        {"type": "note", "html": "TODO: sources"}],
    "report": [
        H(1, "Executive summary"), P("TODO: the answer first, then the three things behind it."),
        H(1, "Background"), P("TODO: context the reader needs."),
        H(1, "Analysis"), P("TODO: the work, with a table or chart where numbers help."),
        {"type": "pagebreak"},
        H(1, "Recommendations"), {"type": "numbered", "items": ["TODO: recommendation one", "TODO: recommendation two"]},
        H(1, "Appendix"), {"type": "note", "html": "TODO: sources and detail"}],
}
TEMPLATES = {
    "doc-blank": ("Blank doc", "An A4 document with a title and one section."),
    "memo": ("Memo", "A one-page memo: to, from, date, subject, the ask, background, recommendation, next steps."),
    "research-note": ("Research note", "A research note: the finding first, then scope, findings and what it means."),
    "report": ("Report", "A multi-page report: summary, background, analysis, recommendations, appendix."),
}
DOC_INSTRUCTIONS = ("Follow the studio guide (resource studio://guide), section 'Docs'. Ask for the reader, what they must decide or do after reading, "
                    "the length, and the facts and files you may use. Invent nothing: where a fact is missing, ask. Fill the starter blocks with add_block / update_block, "
                    "remove what is not needed, replace every TODO, then run check_doc and tell the user what is still open.")


def scaffold(name, title, items_root, layout="doc-blank", theme="default"):
    folder = os.path.join(items_root, name)
    if os.path.exists(folder):
        raise FileExistsError(f"{name} already exists; pick another name")
    if layout not in LAYOUTS:
        raise ValueError(f"unknown doc layout '{layout}'. Available: {', '.join(LAYOUTS)}")
    title = title or name.replace("-", " ").replace("_", " ").title()
    spec = {"meta": {"title": title, "subtitle": "", "author": "", "date": "", "theme": theme, "output": "doc.html"},
            "blocks": copy.deepcopy(LAYOUTS[layout])}
    ensure_ids(spec)
    os.makedirs(os.path.join(folder, "assets"))
    with open(os.path.join(folder, "doc.json"), "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1, ensure_ascii=False)
    for fn, empty in (("comments.json", "[]"),):
        with open(os.path.join(folder, fn), "w") as f:
            f.write(empty)
    try:
        build(folder)
    except Exception:
        import shutil
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def describe(folder):
    from . import check as KC
    spec = json.load(open(os.path.join(folder, "doc.json"), encoding="utf-8"))
    out = spec["meta"].get("output", "doc.html")
    p = os.path.join(folder, "doc.json")
    h = os.path.join(folder, out)
    if not os.path.exists(h) or os.path.getmtime(h) < max(os.path.getmtime(p), os.path.getmtime(os.path.join(HERE, "engine", "doc.js")), os.path.getmtime(os.path.join(HERE, "engine", "pill.js")), os.path.getmtime(os.path.join(HERE, "engine", "doc.css"))):
        build(folder)
    text = []
    heads = [KC._text(b.get("html", "")) for b in spec["blocks"] if b["type"] == "heading"]
    for b in spec["blocks"]:
        text.append({"anchor": 0, "label": KC._text(b.get("html", "")) or b["type"], "text": KC._text(json.dumps(b, ensure_ascii=False))})
    r = check(folder)
    srcp = os.path.join(folder, "sources.json")
    try:
        sources = json.load(open(srcp, encoding="utf-8"))
    except (OSError, ValueError):
        sources = None
    try:
        comments = json.load(open(os.path.join(folder, "comments.json"), encoding="utf-8"))
    except (OSError, ValueError):
        comments = []
    return {"title": KC._text(spec["meta"]["title"]), "summary": f'{len(spec["blocks"])} blocks' + (f', {len(heads)} headings' if heads else ""),
            "search": text, "color": "#073763", "open": out, "thumb": None, "sources": sources, "modified": os.path.getmtime(p),
            "stats": {"blocks": len(spec["blocks"]), "open_comments": sum(1 for c in comments if c.get("status") != "done"),
                      "errors": r["counts"]["error"], "warnings": r["counts"]["warn"]}}
