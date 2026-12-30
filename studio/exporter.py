"""Export decks, docs and sheets to other formats, written straight from studio's own data (never converted from a PDF).

    export(folder, fmt, tab=None) -> Result(data, content_type, filename, notes)

Formats today: md (Markdown), html (one self-contained file), and for sheets xlsx and csv.
`notes` lists anything that could not be carried over, so nobody is surprised by the file.
"""
import base64
import html as _html
import json
import mimetypes
import os
import re
from html.parser import HTMLParser

from . import formulas as F

FORMATS = {"doc": ("docx", "pdf", "png", "md", "html"), "deck": ("pptx", "pdf", "png", "md", "html"), "sheet": ("xlsx", "csv", "pdf", "png", "md", "html")}
TYPES = {"pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation", "pdf": "application/pdf", "png": "image/png", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "md": "text/markdown; charset=utf-8", "html": "text/html; charset=utf-8", "csv": "text/csv; charset=utf-8",
         "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
MAX_INLINE_FILE = 8 * 1024 * 1024
MAX_INLINE_TOTAL = 40 * 1024 * 1024
MAX_MD_ROWS = 500


class ExportError(ValueError):
    pass


class Result:
    def __init__(self, data, content_type, filename, notes):
        self.data, self.content_type, self.filename, self.notes = data, content_type, filename, notes


def kind_of(folder):
    for k, f in (("deck", "deck.json"), ("doc", "doc.json"), ("sheet", "sheet.json")):
        if os.path.isfile(os.path.join(folder, f)):
            return k
    return None


def formats_for(folder):
    return list(FORMATS.get(kind_of(folder), ()))


def _load(folder, name, default=None):
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


# ------------------------------------------------------------------ HTML text -> Markdown
class _Md(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.href = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("b", "strong"):
            self.out.append("**")
        elif tag in ("i", "em"):
            self.out.append("*")
        elif tag == "br":
            self.out.append("  \n")
        elif tag == "a":
            self.href.append(a.get("href") or "")
            self.out.append("[")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in ("p", "div"):
            self.out.append("\n\n")
        elif tag == "sup":
            self.out.append("^")

    def handle_endtag(self, tag):
        if tag in ("b", "strong"):
            self.out.append("**")
        elif tag in ("i", "em"):
            self.out.append("*")
        elif tag == "a" and self.href:
            h = self.href.pop()
            self.out.append("](" + h + ")" if h else "]")

    def handle_data(self, d):
        self.out.append(d)


def inline_md(text):
    """A text field holding a little HTML (bold, italic, links, line breaks) as Markdown."""
    if text is None:
        return ""
    s = str(text)
    if "<" not in s and "&" not in s:
        return " ".join(s.split()) if "\n" not in s else s.strip()
    p = _Md()
    p.feed(s)
    p.close()
    out = "".join(p.out).replace("****", "").replace("**  \n**", "  \n")
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", out)).strip()


def plain(text):
    s = re.sub(r"<[^>]+>", " ", str(text or ""))
    return " ".join(_html.unescape(s).split())


# ------------------------------------------------------------------ pulling readable text out of any block or slide
SKIP = {"id", "type", "icon", "size", "src", "style", "cols", "align", "variant", "highlight", "width", "height", "flow", "gap", "lift", "color", "bg", "link_to",
        "layout", "cls", "small", "max_h", "max_w", "emphasis", "kind", "weight", "background", "fit", "radius", "pos", "x", "y", "w", "h", "level", "theme", "chart", "center_icon", "mark", "dim", "annex", "link", "target", "to", "from"}
HEADS = ("heading", "title", "label", "name", "section", "tag")


def _texty(s):
    s = s.strip()
    if not s or not re.search(r"[A-Za-z0-9]", s):
        return False
    if re.fullmatch(r"#[0-9A-Fa-f]{3,8}|[\w./-]+\.(png|jpe?g|gif|svg|webp|pdf|mp4)|https?://\S+|-?\d+(\.\d+)?(px|%|em|fr)?", s):
        return False
    return True


def _pipe(rows, header):
    def cell(x):
        return inline_md(x).replace("|", "\\|").replace("\n", " ").strip()
    n = max([len(header)] + [len(r) for r in rows] or [0])
    if not n:
        return []
    head = [cell(h) for h in header] + [""] * (n - len(header))
    out = ["| " + " | ".join(head) + " |", "|" + "|".join([" --- "] * n) + "|"]
    for r in rows:
        r = [cell(x) for x in r] + [""] * (n - len(r))
        out.append("| " + " | ".join(r) + " |")
    return out


def _chart_lines(b, notes):
    kind = b.get("chart") or "chart"
    pre, suf = b.get("prefix", ""), b.get("suffix", "")
    out = [f"*{str(kind).title()} chart*"] if b.get("chart") else []
    if b.get("title"):
        out[0:0] = ["**" + inline_md(b["title"]) + "**"]
    if isinstance(b.get("categories"), list) and isinstance(b.get("series"), list):
        head = [""] + [str(s.get("name", "")) for s in b["series"]]
        rows = []
        for i, c in enumerate(b["categories"]):
            rows.append([str(c)] + [f"{pre}{s['values'][i]}{suf}" if i < len(s.get("values", [])) else "" for s in b["series"]])
        out += [""] + _pipe(rows, head)
    elif isinstance(b.get("slices"), list):
        out += [""] + _pipe([[s.get("label", ""), f"{pre}{s.get('value', '')}{suf}"] for s in b["slices"]], ["", "Value"])
    elif isinstance(b.get("steps") or b.get("stages"), list):
        items = b.get("steps") or b.get("stages")
        out += [""] + _pipe([[str(i.get("label", "")), f"{pre}{i.get('value', '')}{suf}"] for i in items if isinstance(i, dict)], ["", "Value"])
    else:
        notes.append(f"a {kind} chart's data could not be written as a table")
    if b.get("source"):
        out += ["", "*" + inline_md(b["source"]) + "*"]
    return out


def html_block_lines(raw):
    """A raw html block as Markdown lines: style and script are dropped, a definition list becomes 'Term: text' lines, lists stay lists."""
    s = re.sub(r"(?is)<(style|script)\b.*?</\1>", "", str(raw))
    s = re.sub(r"(?is)<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", r"<p><b>\1</b>: \2</p>", s)
    text = inline_md(s)
    out = []
    for ln in text.split("\n"):
        ln = ln.strip()
        if ln:
            out += [ln] if ln.startswith("- ") else ["", ln]
    return out


class Walker:
    """Reads text out of arbitrary block/slide JSON, in document order, as Markdown lines."""

    def __init__(self, notes, edits=None, assets=None):
        self.notes, self.edits, self.hits, self.assets = notes, edits or {}, 0, assets

    def text(self, s):
        p = plain(s)
        if p in self.edits:
            self.hits += 1
            return inline_md(self.edits[p])
        return inline_md(s)

    def lines(self, node, bullet=False):
        out = []
        if isinstance(node, list):
            for x in node:
                if isinstance(x, str):
                    if _texty(x):
                        out.append("- " + self.text(x))
                elif isinstance(x, (dict, list)):
                    out += self.lines(x, bullet=True)
            return out
        if not isinstance(node, dict):
            return out
        t = node.get("type")
        if t == "table" or ("columns" in node and "rows" in node and isinstance(node["rows"], list)):
            cols = [self.text(c) for c in node.get("columns", [])]
            rows = [[self.text(c) if isinstance(c, str) else str(c) for c in r] for r in node["rows"] if isinstance(r, list)]
            return [""] + (_pipe(rows, cols) if cols else _pipe(rows[1:], rows[0]) if rows else []) + [""]
        if node.get("chart") or t == "chart":
            return [""] + _chart_lines(node, self.notes) + [""]
        if t == "image" or ("src" in node and t in (None, "image") and str(node.get("src", "")).lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp"))):
            alt = plain(node.get("alt") or node.get("caption") or "")
            self.notes.append(f"image '{node.get('src')}' is referenced, not included")
            return ["", f"![{alt}](assets/{node.get('src')})", ""]
        if t == "html":
            return html_block_lines(node.get("html", ""))
        if t == "diagram":
            self.notes.append("a diagram is exported as its text only")
        if t == "rule":
            return ["", "---", ""]
        if t == "heading":
            return ["", "#" * (int(node.get("level", 2)) + 1 if str(node.get("level", 2)).isdigit() else 3) + " " + self.text(node.get("html", "")), ""]
        if t == "bullets" and isinstance(node.get("items"), list):
            return [""] + [("- " + self.text(i if isinstance(i, str) else i.get("text", i.get("html", "")))) for i in node["items"]] + [""]
        if t == "numbered" and isinstance(node.get("items"), list):
            return [""] + [f"{n}. " + self.text(i if isinstance(i, str) else i.get("text", i.get("html", ""))) for n, i in enumerate(node["items"], 1)] + [""]
        if t == "quote":
            q = ["", "> " + self.text(node.get("html", ""))]
            if node.get("by"):
                q.append("> - " + self.text(node["by"]))
            return q + [""]
        if t == "banner":
            return ["", "> **" + self.text(node.get("html", "")).replace("**", "") + "**", ""]
        # a general block: its own short texts on one line (a card's heading and sub), then its children
        own, kids = [], []
        for k, v in node.items():
            if k in SKIP:
                continue
            if isinstance(v, str):
                if _texty(v):
                    own.append((k, self.text(v)))
            elif isinstance(v, (dict, list)):
                kids.append(v)
        if own:
            head = next(((k, v) for k, v in own if k in HEADS), None)
            if head and len(own) > 1:
                rest = [v for k, v in own if (k, v) != head]
                line = "**" + head[1].replace("**", "") + "**: " + " - ".join(rest)
            else:
                line = " - ".join(v for _, v in own)
            out += ["- " + line] if bullet else ["", line]
        for v in kids:
            out += self.lines(v, bullet=bullet if isinstance(v, dict) else False)
        return out


def _tidy(lines):
    out, blank = [], True
    for ln in lines:
        if ln == "":
            if not blank:
                out.append("")
            blank = True
        else:
            out.append(ln)
            blank = False
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ Markdown, per kind
def markdown(folder):
    k = kind_of(folder)
    notes = []
    if k == "doc":
        spec = _load(folder, "doc.json")
        m = spec.get("meta", {})
        w = Walker(notes)
        # paragraphs, leads and notes carry their text in "html"
        lines = ["# " + plain(m.get("title", "Document"))] + ([""] + ["*" + plain(m["subtitle"]) + "*"] if m.get("subtitle") else [])
        by = " - ".join(plain(v) for v in (m.get("author"), m.get("date")) if v)
        if by:
            lines += ["", by]
        for b in spec.get("blocks", []):
            t = b.get("type")
            if t in ("paragraph", "lead"):
                lines += ["", w.text(b.get("html", ""))]
            elif t == "note":
                lines += ["", "*" + w.text(b.get("html", "")) + "*"]
            elif t in ("pagebreak",):
                continue
            else:
                lines += w.lines(b)
        text = _tidy(lines)
    elif k == "deck":
        spec = _load(folder, "deck.json")
        edits = _load(folder, "edits.json", {}) or {}
        emap = {plain(e["o"]): e["h"] for e in edits.values() if isinstance(e, dict) and e.get("o") and e.get("h")}
        w = Walker(notes, emap)
        m = spec.get("meta", {})
        cover = (spec.get("cover") or {}).get("props", {})
        lines = ["# " + w.text(cover.get("title") or m.get("title", "Deck"))]
        if cover.get("subtitle"):
            lines += ["", w.text(cover["subtitle"]).replace("  \n", "  \n")]
        added = {}   # text boxes and pictures people put on a slide in the browser
        for key, e in edits.items():
            if isinstance(e, dict) and e.get("add") == "text" and plain(e.get("h", "")):
                added.setdefault(key.split(":")[0], []).extend(["", w.text(e["h"])])
            elif isinstance(e, dict) and e.get("add") == "image":
                added.setdefault(key.split(":")[0], []).extend(["", f"![](assets/{e.get('src')})"])
        lines += added.get("cover", [])
        for n, s in enumerate(spec.get("slides", []), 2):
            tag = s.get("section") or s.get("tag") or ""
            lines += ["", f"## {n - 1}. " + w.text(s.get("title") or s.get("label") or s.get("id", "")), ""]
            if tag:
                lines += ["*" + plain(tag) + "*", ""]
            lines += w.lines(s.get("props", {})) + added.get(s.get("id"), [])
        if w.hits:
            notes.append(f"{w.hits} saved text edit(s) applied")
        text = _tidy(lines)
        notes.append("moves, resizes and speaker positions are not part of Markdown")
    elif k == "sheet":
        from . import sheet as SH
        spec = SH.load(folder)
        v = SH.view(spec)
        lines = ["# " + plain(v["title"] or "Sheet")]
        for t in v["tabs"]:
            lines += ["", "## " + t["name"], ""]
            rows, cols = t["rows"], t["ncols"]
            if not rows or not cols:
                lines.append("*Empty tab*")
                continue
            grid = [[(t["cells"].get(F.ref_name(r, c)) or {}).get("t", "") for c in range(1, cols + 1)] for r in range(1, min(rows, MAX_MD_ROWS) + 1)]
            grid = [r for r in grid if any(x != "" for x in r)]
            lines += _pipe(grid[1:], grid[0]) if grid else ["*Empty tab*"]
            if rows > MAX_MD_ROWS:
                notes.append(f"tab '{t['name']}' has {rows} rows; only the first {MAX_MD_ROWS} are in the Markdown")
        notes.append("values are shown as formatted; formulas, colours and widths are not part of Markdown (use xlsx for those)")
        text = _tidy(lines)
    else:
        raise ExportError("not a deck, doc or sheet")
    return text, sorted(set(notes))


# ------------------------------------------------------------------ one self-contained HTML file
_URL = re.compile(r"""(?P<pre>\b(?:src|href|poster)=["']|url\(["']?)(?P<u>[^"')\s>]+)""")


def inline_assets(page, folder, notes):
    """Replace links to files in the item's folder with data: URIs, so the HTML travels alone."""
    total = [0]
    root = os.path.realpath(folder)
    seen = {}

    def one(m):
        u = m.group("u")
        if re.match(r"^(?:[a-z][a-z0-9+.-]*:|//|#|/)", u, re.I) or ".." in u.split("/"):
            return m.group(0)
        path = os.path.realpath(os.path.join(folder, u.split("?")[0].split("#")[0]))
        if not path.startswith(root + os.sep) or not os.path.isfile(path):
            return m.group(0)
        if path.lower().endswith((".html", ".json", ".py")):
            return m.group(0)
        if path in seen:
            return m.group("pre") + seen[path]
        size = os.path.getsize(path)
        if size > MAX_INLINE_FILE or total[0] + size > MAX_INLINE_TOTAL:
            notes.append(f"'{u}' is too large to embed and is still a link")
            return m.group(0)
        total[0] += size
        mt = mimetypes.guess_type(path)[0] or "application/octet-stream"
        uri = "data:" + mt + ";base64," + base64.b64encode(open(path, "rb").read()).decode()
        seen[path] = uri
        return m.group("pre") + uri
    return _URL.sub(one, page)


def html_page(folder):
    k = kind_of(folder)
    notes = ["web fonts load from the internet when the file is opened; offline, a similar font is used"]
    if k == "doc":
        from . import docs
        page = docs.render_html(_load(folder, "doc.json"), folder)
        page = page.replace("<script>const DOCDATA=", "<script>const STUDIO_STATIC=true;const DOCDATA=", 1)
    elif k == "sheet":
        from . import sheet as SH
        page = SH.render_html(SH.load(folder)).replace("<script>const SHEETDATA=", "<script>const STUDIO_STATIC=true;const SHEETDATA=", 1)
    elif k == "deck":
        from . import changes as C
        page = re.sub(r'(<img\b[^>]*?\s)(src="(assets/[^"]*)")', r'\1data-o="\3" \2', C.export_html(folder, True, False, embed=True))   # saved edits find a picture by its original address
    else:
        raise ExportError("not a deck, doc or sheet")
    return inline_assets(page, folder, notes), notes


# ------------------------------------------------------------------ the entry point
def export(folder, fmt, tab=None):
    k = kind_of(folder)
    if not k:
        raise ExportError("not a deck, doc or sheet")
    fmt = (fmt or "").lower().lstrip(".")
    if fmt not in FORMATS[k]:
        raise ExportError(f"a {k} can be exported as {', '.join(FORMATS[k])}")
    name = os.path.basename(os.path.abspath(folder))
    if fmt in ("pdf", "png"):
        from . import render as RN
        return RN.render(folder, fmt)
    if fmt == "pptx":
        from . import pptx_export as PX
        data, notes = PX.build(folder)
        return Result(data, TYPES[fmt], name + ".pptx", notes)
    if fmt == "docx":
        from . import docx_export as DX
        data, notes = DX.build(folder)
        return Result(data, TYPES[fmt], name + ".docx", notes)
    if fmt == "md":
        text, notes = markdown(folder)
        return Result(text.encode("utf-8"), TYPES[fmt], name + ".md", notes)
    if fmt == "html":
        page, notes = html_page(folder)
        return Result(page.encode("utf-8"), TYPES[fmt], name + ".html", notes)
    from . import sheet as SH, xlsx as XL
    spec = SH.load(folder)
    if fmt == "csv":
        try:
            text = XL.export_csv(spec, tab)
        except (SH.SheetError, ValueError) as e:
            raise ExportError(str(e))
        return Result(text.encode("utf-8-sig"), TYPES[fmt], name + (f"-{re.sub(r'[^A-Za-z0-9_-]+', '-', tab)}" if tab else "") + ".csv", ["only one tab is in a CSV; formulas are written as their values"])
    comments = _load(folder, "comments.json", [])
    data = XL.export_bytes(spec, comments)
    n = sum(len(v) for v in XL._notes(comments, spec["tabs"]).values())
    return Result(data, TYPES[fmt], name + ".xlsx", [f"{n} open comment(s) became Excel notes on their cells"] if n else [])
