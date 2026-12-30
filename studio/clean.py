"""Clean the HTML people type, paste or send into a doc or deck, so a saved item can never run a script in someone else's browser.

clean_html(text)   keeps formatting (bold, links, lists, images, tables, simple SVG icons) and removes scripts, event handlers, frames,
                   forms and links that are not web, mail, phone or page links. Text with nothing to remove is returned exactly as it was.
clean_block(b)     the same for every text in a doc block or a slide, and keeps settings from breaking out of the attribute they are put in.
clean_edits(d)     the same for a deck's saved edits (edits.json), including the text boxes and pictures people add to a slide.
"""
import html
import re
from html.parser import HTMLParser

TAGS = set("a abbr b blockquote br cite code col colgroup del div em figcaption figure h1 h2 h3 h4 h5 h6 hr i img ins li mark ol p pre q s section small span strike strong "
           "sub sup table tbody td tfoot th thead tr u ul font svg g path circle ellipse rect line polyline polygon text tspan".split())
DROP = {"script", "style", "iframe", "object", "template", "noscript", "noembed", "noframes", "textarea", "title", "xmp", "math", "foreignobject", "select", "audio", "video", "canvas"}
ATTRS = set("class style href src alt title width height colspan rowspan align target rel start type role color size face id lang dir "
            "viewbox fill stroke stroke-width stroke-linecap stroke-linejoin stroke-dasharray stroke-opacity fill-opacity fill-rule clip-rule opacity transform d x y x1 y1 x2 y2 cx cy r rx ry dx dy points "
            "text-anchor font-size font-weight font-family preserveaspectratio xmlns".split())
VOID = {"br", "hr", "img", "col"}
# Only text made of plainly written tags is passed through untouched; anything odd is rebuilt, so the browser reads what was checked here.
PLAIN = re.compile(r'(?:[^<>]|</?[a-zA-Z][a-zA-Z0-9]*(?:\s+[a-zA-Z][\w-]*(?:="[^"<>]*")?)*\s*/?>)*')
# Settings that end up inside an attribute, not between tags
SETTINGS = {"style", "cols", "src", "align", "variant", "kind", "h", "w", "max_h", "gap", "id", "cls", "bg", "color", "size", "icon", "tone", "layout", "label_layout", "width", "height"}


def safe_url(value, image=False):
    v = re.sub(r"[\x00-\x20\x7f]+", "", html.unescape(str(value or ""))).lower()
    if image and re.match(r"data:image/(png|jpeg|gif|webp);", v):
        return True
    m = re.match(r"([^/?#]*?):", v)
    return not m or m.group(1) in (("http", "https") if image else ("http", "https", "mailto", "tel"))


class _Clean(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.skip, self.changed = [], 0, False

    def handle_starttag(self, tag, attrs, close=False):
        if tag in DROP:
            self.changed = True
            if not close:
                self.skip += 1
            return
        if self.skip:
            return
        if tag not in TAGS:
            self.changed = True
            return
        keep = []
        for k, v in attrs:
            ok = k in ATTRS or re.fullmatch(r"(data|aria)-[a-z0-9-]+", k)
            if ok and k in ("href", "src"):
                ok = safe_url(v, image=k == "src")
            if ok and k == "style":
                ok = not re.search(r"expression\s*\(|javascript:|@import|behavior\s*:|-moz-binding", v or "", re.I)
            if ok:
                keep.append(k if v is None else f'{k}="{html.escape(v, quote=True)}"')
            else:
                self.changed = True
        self.out.append("<" + " ".join([tag] + keep) + ("/>" if close and tag not in VOID else ">"))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs, close=True)

    def handle_endtag(self, tag):
        if tag in DROP:
            self.changed = True
            self.skip = max(0, self.skip - 1)
        elif not self.skip:
            if tag in TAGS and tag not in VOID:
                self.out.append(f"</{tag}>")
            else:
                self.changed = True

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def handle_entityref(self, name):
        if not self.skip:
            self.out.append(f"&{name};")

    def handle_charref(self, name):
        if not self.skip:
            self.out.append(f"&#{name};")

    def handle_comment(self, d):
        self.changed = True

    handle_decl = handle_pi = unknown_decl = handle_comment


def clean_html(text):
    if not isinstance(text, str) or not re.search(r"<[a-zA-Z/!?]", text):
        return text
    p = _Clean()
    p.feed(text)
    p.close()
    return text if not p.changed and PLAIN.fullmatch(text) else "".join(p.out)


def clean_block(v, key=None):
    if isinstance(v, str):
        return re.sub(r'["<>]', "", v) if key in SETTINGS else clean_html(v)
    if isinstance(v, list):
        return [clean_block(x, key) for x in v]
    if isinstance(v, dict):
        if v.get("type") in ("chart", "diagram"):   # their labels are plain text, escaped where they are drawn; only the source line is HTML
            return {k: clean_block(x, k) if k == "source" or k in SETTINGS else x for k, x in v.items()}
        return {k: clean_block(x, k) for k, x in v.items()}
    return v


PICTURE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,119}\.(png|jpe?g|gif)", re.I)   # a file in the deck's own assets folder, never a path or an address


def clean_edit(e):
    """One saved edit. Raises ValueError when it is not something the page could have saved."""
    if not isinstance(e, dict):
        raise ValueError("an edit is an object")
    e = dict(e)
    if isinstance(e.get("h"), str):
        e["h"] = clean_html(e["h"])
    if "add" in e and e["add"] not in ("text", "image"):
        raise ValueError("an added box is text or image")
    if "src" in e and not PICTURE.fullmatch(str(e["src"])):
        raise ValueError("a picture is the name of a file in the assets folder")
    if e.get("add") == "image" and "src" not in e:
        raise ValueError("an added picture needs src")
    return e


def clean_edits(data):
    return {k: clean_edit(e) for k, e in data.items()}
