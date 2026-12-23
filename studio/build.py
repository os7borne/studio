"""Builds a deck: decks/<name>/deck.json + a theme + the engine -> one HTML file."""
import json
import os
import re

from . import components, layouts

HERE = os.path.dirname(os.path.abspath(__file__))


class Deck:
    """Everything a layout may ask about the deck: page numbers, sections, labels. Nothing is typed by hand."""

    def __init__(self, spec, deck_dir="."):
        self.spec = spec
        self.deck_dir = deck_dir
        self.current = ""
        self.warnings = []
        self.slides = spec["slides"]
        self.sections = spec["sections"]
        ids = [s["id"] for s in self.slides]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate slide ids: " + ", ".join(sorted({i for i in ids if ids.count(i) > 1})))
        self._page = {s["id"]: n for n, s in enumerate(self.slides, 2)}  # the cover is page 1
        self._page["cover"] = 1
        tags = {s["tag"] for s in self.sections}
        for s in self.slides:
            if s.get("section") and s["section"] not in tags:
                raise ValueError(f"slide '{s['id']}' names unknown section '{s['section']}'")
        for sec in self.sections:
            pg = [self._page[s["id"]] for s in self.slides if s.get("section") == sec["tag"]]
            if not pg:
                raise ValueError(f"section '{sec['tag']}' has no slides")
            if pg != list(range(pg[0], pg[0] + len(pg))):
                raise ValueError(f"slides of section '{sec['tag']}' are not contiguous")

    def warn(self, msg):
        self.warnings.append(msg)
        print("warning:", msg)

    def page(self, slide_id):
        if slide_id not in self._page:
            raise KeyError(f"no slide with id '{slide_id}'")
        return self._page[slide_id]

    def section_slides(self, tag):
        return [s for s in self.slides if s.get("section") == tag]

    def section_pages(self, tag):
        pg = [self.page(s["id"]) for s in self.section_slides(tag)]
        return pg[0], pg[-1]

    def resolve(self, html):
        return re.sub(r"\{\{page:([a-z0-9-]+)\}\}", lambda m: str(self.page(m.group(1))), html)


def load_theme(name, deck_dir):
    for d in (os.path.join(deck_dir, "themes"), os.path.join(HERE, "themes")):
        p = os.path.join(d, name + ".json")
        if os.path.exists(p):
            return json.load(open(p))
    raise FileNotFoundError(f"theme '{name}' not found")


def theme_root(theme):
    return ":root{" + ";".join(f"--{k}:{v}" for k, v in theme["tokens"].items()) + "}"


def render_slide(s, deck):
    out = layouts.render(s["layout"], s.get("props", {}), deck)
    if isinstance(out, str):
        out = {"body": out}
    return out


class Rendered:
    """A built deck held in memory: the full HTML plus each slide's parts, for building and for `check`."""

    def __init__(self, spec, theme, deck, html, slides, errors):
        self.spec, self.theme, self.deck, self.html, self.slides, self.errors = spec, theme, deck, html, slides, errors


def render(deck_dir, collect_errors=False):
    """Render a deck without writing anything. With collect_errors, a slide that fails becomes an error entry instead of stopping the build."""
    spec = json.load(open(os.path.join(deck_dir, "deck.json"), encoding="utf-8"))
    theme = load_theme(spec["meta"].get("theme", "default"), deck_dir)
    components.configure(theme)
    deck = Deck(spec, deck_dir)
    css = open(os.path.join(HERE, "engine", "style.css"), encoding="utf-8").read().replace("/*{{THEME_ROOT}}*/", theme_root(theme))
    js = "".join(open(os.path.join(HERE, "engine", f), encoding="utf-8").read() for f in ("viz.js", "pill.js", "runtime.js"))
    meta = spec["meta"]
    errors = []
    cover = deck.resolve(layouts.render(spec["cover"]["layout"], spec["cover"]["props"], deck))
    html = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 64 64%22%3E%3Crect width=%2264%22 height=%2264%22 rx=%2214%22 fill=%22%231A4F9C%22/%3E%3Cg stroke=%22%23fff%22 stroke-opacity=%22.14%22 stroke-width=%22.5%22 fill=%22none%22%3E%3Cpath d=%22M8 6V58M6 8H58%22/%3E%3Cpath d=%22M16 6V58M6 16H58%22/%3E%3Cpath d=%22M24 6V58M6 24H58%22/%3E%3Cpath d=%22M32 6V58M6 32H58%22/%3E%3Cpath d=%22M40 6V58M6 40H58%22/%3E%3Cpath d=%22M48 6V58M6 48H58%22/%3E%3Cpath d=%22M56 6V58M6 56H58%22/%3E%3C/g%3E%3Cg stroke=%22%23fff%22 stroke-opacity=%22.55%22 stroke-width=%22.7%22 fill=%22none%22%3E%3Ccircle cx=%2232%22 cy=%2232%22 r=%2221%22 stroke-dasharray=%222 1.6%22/%3E%3Cpath d=%22M6 16.7H58M6 47.3H58%22 stroke-dasharray=%223 2%22/%3E%3Cpath d=%22M10 10v5M10 10h5M54 10v5M54 10h-5M10 54v-5M10 54h5M54 54v-5M54 54h-5%22 stroke-opacity=%22.8%22/%3E%3C/g%3E%3Cpath transform=%22translate%2818.89 46.59%29 scale%280.0285 -0.0285%29%22 d=%22M498 1050Q582 1050 645 1038Q709 1025 775 1000L816 721H784L620 993L711 905Q656 954 606 975Q556 995 499 995Q412 995 367 963Q322 932 322 868Q322 832 340 803Q357 774 411 746Q464 718 574 684Q655 659 711 625Q766 591 800 548Q833 505 848 453Q863 401 863 339Q863 232 804 149Q746 67 643 20Q540 -26 405 -26Q305 -26 234 -11Q163 4 111 29L57 350H94L284 28L223 86Q250 67 282 54Q313 42 347 35Q381 29 414 29Q501 29 559 72Q617 115 617 202Q617 236 605 264Q592 292 564 316Q535 341 486 363Q437 386 363 407Q264 437 202 478Q139 519 109 577Q80 635 80 711Q80 814 134 890Q188 966 283 1008Q377 1050 498 1050Z%22 fill=%22%23fff%22/%3E%3C/svg%3E"><title>{meta["title"]}</title>',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            _share_tags(meta, len(spec["slides"]) + 1),
            f'<link rel="preconnect" href="https://fonts.googleapis.com"><link href="{theme["fonts_href"]}" rel="stylesheet">',
            f"<style>{css}</style></head><body class='mode-present'><div id='stage'>", cover]
    tags = {s["tag"]: s for s in deck.sections}
    parts = []
    pieces = {"cover": cover}   # each slide's own markup by id, for a page that is already open to update itself
    for n, s in enumerate(deck.slides, 2):
        deck.current = s["id"]
        try:
            r = render_slide(s, deck)
            body = deck.resolve(r["body"])
        except Exception as e:  # noqa: BLE001
            if not collect_errors:
                raise
            errors.append((s["id"], f"{type(e).__name__}: {e}"))
            r, body = {}, '<div style="color:#990000;font-size:20px">This slide failed to render</div>'
        tag = tags[s["section"]]["tag"] if s.get("section") else s["tag"]
        back = "" if tag in ("CONTENTS", "SUMMARY") else f'<a class="back" data-go="{deck.page(spec["meta"]["home"])}">&larr; Back to Contents</a>'
        cls = r.get("cls", s.get("cls", ""))
        one = (f'<section class="slide {cls}" data-sid="{s["id"]}"><div class="tag" data-go="{deck.page(meta["home"])}">{tag}</div>'
                    f'<div class="title{" sm" if s.get("small") else ""}">{s["title"]}</div>'
                    f'<div class="body">{body}</div>{back}<div class="footer">{theme["chrome"]["footer"]}</div>'
                    f'<div class="pn"><a data-go="-1">&lsaquo;</a>{n}<a data-go="+1">&rsaquo;</a></div></section>')
        html.append(one)
        pieces[s["id"]] = one
        parts.append({"id": s["id"], "page": n, "title": s["title"], "tag": tag, "body": body, "layout": s["layout"], "spec": s})
    secs = json.dumps([[sec["name"], deck.section_pages(sec["tag"])[0], deck.section_pages(sec["tag"])[1]] for sec in deck.sections])
    chk = json.dumps({"scale": theme.get("type_scale", {}).get("scale", []), "exceptions": theme.get("type_scale", {}).get("exceptions", {})})
    sp = os.path.join(deck_dir, "sources.json")
    sources = json.dumps(json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else None, ensure_ascii=False).replace("</", "<\\/")
    html.append(f'</div><div class="nav">{theme["chrome"]["nav_hint"]}</div><script>const BAKED=null;const VIEW_ONLY=false;const SOURCES={sources};const SECS={secs};const DECK_CHECK={chk};{js}</script></body></html>')
    r = Rendered(spec, theme, deck, "\n".join(html), parts, errors)
    r.pieces, r.secs = pieces, json.loads(secs)
    return r


def _share_tags(meta, pages):
    """Title and description for browser tabs, bookmarks and link previews: the deck's own name, not a generic one."""
    import re
    q = lambda t: re.sub(r"<[^>]+>", "", str(t)).replace("&", "&amp;").replace('"', "&quot;")
    title, desc = q(meta["title"]), q(meta.get("description") or f"{pages} slides")
    return (f'<meta name="description" content="{desc}"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="studio"><meta name="twitter:card" content="summary">')


def build(deck_dir, out_path=None):
    r = render(deck_dir)
    out_path = out_path or os.path.join(deck_dir, r.spec["meta"].get("output", "deck.html"))
    open(out_path, "w", encoding="utf-8").write(r.html)
    sync_notes(deck_dir, ["cover"] + [s["id"] for s in r.deck.slides])
    return len(r.deck.slides) + 1, out_path


def sync_notes(deck_dir, ids):
    """Keep saved edits and comments attached to the right slides when slides are added, moved or removed."""
    ep = os.path.join(deck_dir, "edits.json")
    if os.path.exists(ep):
        ed = json.load(open(ep))
        mig = {}
        for k, v in ed.items():
            a, b = k.split(":", 1)
            mig[(ids[int(a)] + ":" + b) if a.isdigit() and int(a) < len(ids) else k] = v
        if mig != ed:
            json.dump(mig, open(ep, "w"), indent=1, ensure_ascii=False)
    cp = os.path.join(deck_dir, "comments.json")
    if os.path.exists(cp):
        cm = json.load(open(cp))
        for c in cm:
            if not c.get("slideId") and 1 <= c.get("slide", 0) <= len(ids):
                c["slideId"] = ids[c["slide"] - 1]
            if c.get("slideId") in ids:
                c["slide"] = ids.index(c["slideId"]) + 1
                c.pop("orphan", None)
            else:
                c["orphan"] = True
        json.dump(cm, open(cp, "w"), indent=1, ensure_ascii=False)
