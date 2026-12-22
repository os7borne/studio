"""A doc as a native Word file (.docx), written straight from doc.json with the standard library (a .docx is a zip of XML).

What stays editable in Word:
  headings use Heading 1-3 (so the navigation pane and a table of contents work), lists are real Word lists, tables are real tables
  with a repeating header row, bold / italic / links are real runs, bar, column, line, area, pie and donut charts are native Word charts
  whose data opens in Excel, the footer carries the page number fields, and the document properties hold the title and author.

What is not carried over (and is listed in the export report): diagrams and the other chart kinds are written as their text or data table,
because a picture needs a browser to draw them; cards, columns and similar layouts are written as plain paragraphs and lists.

    build(folder) -> (bytes, notes)
"""
import datetime
import io
import json
import os
import re
import zipfile
from html.parser import HTMLParser
from xml.sax.saxutils import escape as _esc

from . import exporter as EX
from . import formulas as F

PT_PER_PX = 0.4801          # a design px on the 1240px-wide A4 page, in points (595.3pt / 1240px)
EMU_PER_PX = int(PT_PER_PX * 12700)
PAGE_W, PAGE_H = 11906, 16838
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 864, 1060, 1060   # 90px, 110px, 110px
TEXT_W = PAGE_W - 2 * MARGIN_X                          # twips
TEXT_PX = 1060

NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
      'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"')


def hp(px):
    """Design pixels to Word half-points, rounded to the nearest half point."""
    return max(2, int(round(px * PT_PER_PX * 2)))


def tw(px):
    return int(round(px * PT_PER_PX * 20))


_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def x(s):
    return _esc(_BAD.sub("", str(s)), {'"': "&quot;"})


def hexcol(c, default="000000"):
    c = str(c or "").strip().lstrip("#")
    if re.fullmatch(r"[0-9A-Fa-f]{3}", c):
        c = "".join(ch * 2 for ch in c)
    return c.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", c) else default


def font_pair(stack, fallback):
    """'"DM Serif Text",Georgia,serif' -> ('DM Serif Text', 'Georgia')"""
    parts = [p.strip().strip("\"'") for p in str(stack or "").split(",") if p.strip()]
    parts = [p for p in parts if p.lower() not in ("serif", "sans-serif", "monospace")]
    return (parts[0] if parts else fallback, parts[1] if len(parts) > 1 else None)


# ------------------------------------------------------------------ the package being built
class Pkg:
    def __init__(self, folder, theme, notes):
        self.folder, self.theme, self.notes = folder, theme, notes
        self.rels = []          # (id, type, target, external)
        self.media = {}         # name -> bytes
        self.charts = []        # (chart xml, workbook bytes)
        self.numbering = []     # extra w:num xml
        self.next_num = 3
        self.next_id = 1
        self.docpr = 1
        self.tok = theme.get("tokens", {})
        self.link_ids = {}

    def rid(self, typ, target, external=False):
        i = f"rId{len(self.rels) + 10}"
        self.rels.append((i, typ, target, external))
        return i

    def link(self, url):
        if url not in self.link_ids:
            self.link_ids[url] = self.rid("http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", url, True)
        return self.link_ids[url]

    def pr_id(self):
        self.docpr += 1
        return self.docpr

    def color(self, name, default):
        return hexcol(self.tok.get(name), default)


# ------------------------------------------------------------------ text: inline HTML to runs
class _Runs(HTMLParser):
    def __init__(self, pkg, base=None):
        super().__init__(convert_charrefs=True)
        self.pkg, self.out, self.st, self.base = pkg, [], [], dict(base or {})

    def cur(self):
        d = dict(self.base)
        for tag, a in self.st:
            if tag in ("b", "strong"):
                d["b"] = True
            elif tag in ("i", "em"):
                d["i"] = True
            elif tag == "u":
                d["u"] = True
            elif tag in ("s", "strike", "del"):
                d["strike"] = True
            elif tag == "sup":
                d["va"] = "superscript"
            elif tag == "sub":
                d["va"] = "subscript"
            elif tag == "a" and a.get("href"):
                d["href"] = a["href"]
            elif tag == "span":
                m = re.search(r"(?<![-\w])color\s*:\s*(#[0-9A-Fa-f]{3,6})", a.get("style", ""))
                if m:
                    d["color"] = hexcol(m.group(1))
                m = re.search(r"background(?:-color)?\s*:\s*(#[0-9A-Fa-f]{3,6})", a.get("style", ""))
                if m:
                    d["bg"] = hexcol(m.group(1))
        return d

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.out.append(("br", {}))
        elif tag in ("p", "div") and self.out and self.out[-1][0] != "br":
            self.out.append(("br", {}))
        elif tag in ("b", "strong", "i", "em", "u", "s", "strike", "del", "sup", "sub", "a", "span"):
            self.st.append((tag, dict(attrs)))

    def handle_endtag(self, tag):
        for k in range(len(self.st) - 1, -1, -1):
            if self.st[k][0] == tag:
                del self.st[k:]
                break

    def handle_data(self, d):
        if d:
            self.out.append((d, self.cur()))


def runs_from_html(pkg, html_text, base=None):
    s = "" if html_text is None else str(html_text)
    if "<" not in s and "&" not in s:
        return [(re.sub(r"\s+", " ", s), dict(base or {}))] if s else []
    p = _Runs(pkg, base)
    p.feed(s)
    p.close()
    return [(t, a) for t, a in p.out if t]


def _rpr(a, extra=""):
    s = ""
    if a.get("href"):
        s += '<w:rStyle w:val="Hyperlink"/>'
    if a.get("b"):
        s += "<w:b/>"
    if a.get("i"):
        s += "<w:i/>"
    if a.get("strike"):
        s += "<w:strike/>"
    if a.get("color"):
        s += f'<w:color w:val="{a["color"]}"/>'
    if a.get("sz"):
        s += f'<w:sz w:val="{a["sz"]}"/><w:szCs w:val="{a["sz"]}"/>'
    if a.get("u"):
        s += '<w:u w:val="single"/>'
    if a.get("bg"):
        s += f'<w:shd w:val="clear" w:color="auto" w:fill="{a["bg"]}"/>'
    if a.get("va"):
        s += f'<w:vertAlign w:val="{a["va"]}"/>'
    return f"<w:rPr>{s}{extra}</w:rPr>" if (s or extra) else ""


def runs_xml(pkg, runs):
    out = []
    for text, a in runs:
        if text == "br":
            out.append("<w:r><w:br/></w:r>")
            continue
        r = f'<w:r>{_rpr(a)}<w:t xml:space="preserve">{x(text)}</w:t></w:r>'
        out.append(f'<w:hyperlink r:id="{pkg.link(a["href"])}">{r}</w:hyperlink>' if a.get("href") and re.match(r"^(https?://|mailto:)", a["href"], re.I) else r)
    return "".join(out)


def _jc(b):
    return b.get("align") if b.get("align") in ("center", "right") else None


def _ind(b):
    try:
        n = max(0, min(4, int(b.get("indent") or 0)))
    except (TypeError, ValueError):
        n = 0
    return f'w:left="{n * 720}"' if n else None


def para(pkg, runs, style=None, jc=None, num=None, keep_next=False, page_break=False, border=None, ind=None, spacing=None, raw_runs=None):
    ppr = ""
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    if page_break:
        ppr += "<w:pageBreakBefore/>"
    if num is not None:
        ppr += f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{num}"/></w:numPr>'
    if border:
        ppr += f"<w:pBdr>{border}</w:pBdr>"
    if spacing:
        ppr += f"<w:spacing {spacing}/>"
    if ind:
        ppr += f"<w:ind {ind}/>"
    if jc:
        ppr += f'<w:jc w:val="{jc}"/>'
    body = raw_runs if raw_runs is not None else runs_xml(pkg, runs)
    return f"<w:p>{'<w:pPr>' + ppr + '</w:pPr>' if ppr else ''}{body}</w:p>"


# ------------------------------------------------------------------ pictures
def img_size(data):
    """(width, height) in pixels of a PNG, JPEG or GIF, or None."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")
        if data[:2] == b"\xff\xd8":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                m = data[i + 1]
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
                i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    except (IndexError, ValueError):
        pass
    return None


def _find_asset(folder, src):
    root = os.path.realpath(os.path.join(folder, "assets"))
    cands = [src] if re.search(r"\.\w+$", src) else [src + e for e in (".png", ".jpg", ".jpeg", ".gif", ".svg")]
    for c in cands:
        p = os.path.realpath(os.path.join(root, c))
        if p.startswith(root + os.sep) and os.path.isfile(p):
            return p
    return None


def picture(pkg, src, alt="", max_h=250, h=None, align="center"):
    path = _find_asset(pkg.folder, src)
    if not path:
        pkg.notes.append(f"image '{src}' was not found in the doc's assets")
        return None
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".gif"):
        pkg.notes.append(f"image '{src}' is {ext[1:].upper() or 'an unsupported type'}, which Word cannot embed here; left out")
        return None
    data = open(path, "rb").read()
    size = img_size(data)
    if not size or not size[0] or not size[1]:
        pkg.notes.append(f"image '{src}' could not be read; left out")
        return None
    w, hh = size
    if h:
        scale = h / hh
    else:
        scale = min(1.0, max_h / hh, TEXT_PX / w)
    if w * scale > TEXT_PX:
        scale = TEXT_PX / w
    cx, cy = int(w * scale * EMU_PER_PX), int(hh * scale * EMU_PER_PX)
    name = f"image{len(pkg.media) + 1}{ext}"
    pkg.media[name] = data
    rid = pkg.rid("http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", "media/" + name)
    n = pkg.pr_id()
    drawing = (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Picture {n}" descr="{x(alt)}"/>'
               '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
               f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="{x(os.path.basename(path))}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
    return para(pkg, None, style="Figure", jc=align, raw_runs=drawing)


# ------------------------------------------------------------------ tables
def _fr(cols_css, n):
    nums = re.findall(r"([\d.]+)fr", str(cols_css or ""))
    if len(nums) == n:
        v = [float(a) for a in nums]
        return [t / sum(v) for t in v]
    px = re.findall(r"([\d.]+)px", str(cols_css or ""))
    if len(px) == n and not re.search(r"fr|auto|%", str(cols_css)):
        v = [float(a) for a in px]
        return [t / sum(v) for t in v]
    return [1.0 / n] * n


def table(pkg, b, page_break=False):
    cols = [str(c) for c in b.get("columns", [])]
    rows = b.get("rows", [])
    n = len(cols)
    if not n:
        return ""
    widths = [max(300, int(TEXT_W * f)) for f in _fr(b.get("cols"), n)]
    widths[-1] += TEXT_W - sum(widths)
    al = b.get("align") or (["left"] + ["center"] * (n - 1))
    al = (list(al) + ["left"] * n)[:n]
    jc = lambda a: {"left": "left", "right": "right", "center": "center"}.get(a, "left")
    hr, hc, total = b.get("highlight_row"), b.get("highlight_col"), b.get("total")
    label = b.get("label_col", True)
    navy = hexcol("#1B3A66")
    out = [f'<w:tbl><w:tblPr><w:tblStyle w:val="StudioTable"/><w:tblW w:w="{TEXT_W}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
           '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr>',
           "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"]

    def cell(w, content, fill=None, bold=False, color=None, jcv="left", top_border=False, first_para_break=False):
        runs = runs_from_html(pkg, content, {**({"b": True} if bold else {}), **({"color": color} if color else {})})
        tcpr = f'<w:tcW w:w="{w}" w:type="dxa"/>'
        if top_border:
            tcpr += '<w:tcBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="1B3A66"/></w:tcBorders>'
        if fill:
            tcpr += f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
        tcpr += '<w:vAlign w:val="center"/>'
        return f"<w:tc><w:tcPr>{tcpr}</w:tcPr>{para(pkg, runs, style='TableText', jc=jc(jcv), page_break=first_para_break)}</w:tc>"

    out.append('<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="560" w:hRule="atLeast"/><w:tblHeader/></w:trPr>'
               + "".join(cell(widths[j], c, fill=("0049C7" if hc == j else navy), bold=True, color="FFFFFF", jcv=al[j], first_para_break=(page_break and j == 0)) for j, c in enumerate(cols)) + "</w:tr>")
    for i, r in enumerate(rows):
        r = [("" if v is None else v) for v in r]
        r = (r + [""] * n)[:n]
        is_tot = bool(total) and i == len(rows) - 1
        out.append('<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="560" w:hRule="atLeast"/></w:trPr>')
        for j, v in enumerate(r):
            fill = "DBE5F8" if (hr == i or hc == j) else ("F1F5FB" if i % 2 == 1 else None)
            bold = bool(is_tot or hr == i or hc == j or (label and False))
            out.append(cell(widths[j], v, fill=fill, bold=bold, jcv=al[j], top_border=is_tot))
        out.append("</w:tr>")
    out.append("</w:tbl>")
    if b.get("source"):
        out.append(para(pkg, runs_from_html(pkg, b["source"]), style="Note", spacing='w:before="60"'))
    else:
        out.append(para(pkg, [], style="Normal", spacing='w:before="0" w:after="0" w:line="120" w:lineRule="exact"'))
    return "".join(out)


# ------------------------------------------------------------------ charts (native Word charts with their data in an embedded workbook)
def _numfmt(sp):
    pre, suf = str(sp.get("prefix", "") or ""), str(sp.get("suffix", "") or "")
    dec = sp.get("decimals")
    if dec is None:
        vals = []
        for s in sp.get("series", []):
            vals += [v for v in s.get("values", []) if isinstance(v, (int, float))]
        for s in sp.get("slices", []):
            if isinstance(s.get("value"), (int, float)):
                vals.append(s["value"])
        dec = 1 if any(float(v) % 1 for v in vals) else 0
    body = "#,##0" + ("." + "0" * int(dec) if int(dec) > 0 else "")
    q = lambda t: ('"' + t.replace('"', "") + '"') if t else ""
    return f"{q(pre)}{body}{q(suf)}"


def _workbook(head, rows):
    from . import sheet as SH, xlsx as XL
    spec = SH.new_spec("Chart data", "Sheet1")
    SH.set_range(spec, "Sheet1", "A1", [head] + rows)
    SH.set_cells(spec, "Sheet1", {f"{F.col_letters(j + 1)}1": {"v": h, "s": {"b": True}} for j, h in enumerate(head)})
    return XL.export_bytes(spec)


def _cache_str(vals):
    return f'<c:strCache><c:ptCount val="{len(vals)}"/>' + "".join(f'<c:pt idx="{i}"><c:v>{x(v)}</c:v></c:pt>' for i, v in enumerate(vals)) + "</c:strCache>"


def _cache_num(vals, fmt):
    return (f'<c:numCache><c:formatCode>{x(fmt)}</c:formatCode><c:ptCount val="{len(vals)}"/>'
            + "".join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(vals) if isinstance(v, (int, float))) + "</c:numCache>")


def _sp(fill=None, line=None):
    s = ""
    if fill:
        s += f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
    if line:
        s += f'<a:ln w="28575" cap="rnd"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill><a:round/></a:ln>'
    else:
        s += "<a:ln><a:noFill/></a:ln>" if fill else ""
    return f"<c:spPr>{s}</c:spPr>"


def _txpr(size=800, color="595959", bold=False):
    return (f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{size}" b="{1 if bold else 0}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>')


def chart_part(pkg, b, raw=False):
    """The native chart for a chart block, or None (the caller then writes the data as a table).
    raw=True returns (chart xml, embedded workbook bytes, description) for another package (PowerPoint) instead of a Word drawing."""
    from . import viz
    kind = b.get("chart")
    meta = viz.CHARTS.get(kind)
    if not meta:
        return None
    extra = {}
    if "alias" in meta:
        extra = dict(meta.get("extra", {}))
        kind, meta = meta["alias"], viz.CHARTS[meta["alias"]]
    sp = {k: v for k, v in b.items() if k not in ("type", "chart", "width", "height", "source", "style")}
    sp.update(extra)
    if kind == "column":
        kind = "bar"
    if str(sp.get("data", "")).startswith("file:"):
        return None
    tok = lambda i: pkg.color(f"viz-{(i % 5) + 1}", "0049C7")
    fmt = _numfmt(sp)
    w, h = int(b.get("width", meta.get("w", 620))), int(b.get("height", meta.get("h", 360)))
    scale = min(1.0, TEXT_PX / w)
    cx, cy = int(w * scale * EMU_PER_PX), int(h * scale * EMU_PER_PX)
    if kind in ("bar", "line", "area") and isinstance(sp.get("categories"), list) and isinstance(sp.get("series"), list) and sp["series"]:
        cats = [str(c) for c in sp["categories"]]
        S = sp["series"]
        n = len(cats)
        head = [""] + [str(s.get("name", f"Series {k + 1}")) for k, s in enumerate(S)]
        rows = [[cats[i]] + [S[k]["values"][i] if i < len(S[k].get("values", [])) else None for k in range(len(S))] for i in range(n)]
        many = len(S) > 1
        sers = ""
        for k, s in enumerate(S):
            col = F.col_letters(k + 2)
            vals = [rows[i][k + 1] for i in range(n)]
            color = tok(k)
            dpt = ""
            if kind == "bar" and not many and sp.get("highlight") is not None:
                hl = sp["highlight"] if isinstance(sp["highlight"], list) else [sp["highlight"]]
                dpt = "".join(f'<c:dPt><c:idx val="{i}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/>{_sp(tok(0) if i in hl else tok(1))}</c:dPt>' for i in range(n))
                color = tok(1)
            if kind == "bar":
                shape = _sp(color) + "<c:invertIfNegative val=\"0\"/>" + dpt
            elif kind == "line":
                shape = _sp(None, color) + '<c:marker><c:symbol val="circle"/><c:size val="6"/>' + _sp(color) + "</c:marker>"
            else:
                shape = _sp(color)
            lbl = (f'<c:dLbls><c:numFmt formatCode="{x(fmt)}" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>{_txpr(800, "000000", True)}'
                   + ('<c:dLblPos val="outEnd"/>' if kind == "bar" and sp.get("mode") != "stack" else "") + '<c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>') if kind != "area" else ""
            sers += (f'<c:ser><c:idx val="{k}"/><c:order val="{k}"/><c:tx><c:strRef><c:f>Sheet1!${col}$1</c:f>{_cache_str([head[k + 1]])}</c:strRef></c:tx>{shape}{lbl}'
                     f'<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${n + 1}</c:f>{_cache_str(cats)}</c:strRef></c:cat>'
                     f'<c:val><c:numRef><c:f>Sheet1!${col}$2:${col}${n + 1}</c:f>{_cache_num(vals, fmt)}</c:numRef></c:val>' + ('<c:smooth val="0"/>' if kind == "line" else "") + "</c:ser>")
        hz = sp.get("orientation") == "h"
        stack = sp.get("mode") == "stack"
        if kind == "bar":
            plot = (f'<c:barChart><c:barDir val="{"bar" if hz else "col"}"/><c:grouping val="{"stacked" if stack else "clustered"}"/><c:varyColors val="0"/>{sers}'
                    f'<c:gapWidth val="60"/>{"<c:overlap val=" + chr(34) + "100" + chr(34) + "/>" if stack else ""}<c:axId val="111"/><c:axId val="222"/></c:barChart>')
        elif kind == "line":
            plot = f'<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}<c:marker val="1"/><c:axId val="111"/><c:axId val="222"/></c:lineChart>'
        else:
            plot = f'<c:areaChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}<c:axId val="111"/><c:axId val="222"/></c:areaChart>'
        show_val_axis = (kind != "bar") or sp.get("axis") is True
        grid = '<c:majorGridlines><c:spPr><a:ln w="6350"><a:solidFill><a:srgbClr val="EEEEEE"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>' if show_val_axis else ""
        axes = (f'<c:catAx><c:axId val="111"/><c:scaling><c:orientation val="{"maxMin" if hz else "minMax"}"/></c:scaling><c:delete val="0"/><c:axPos val="{"l" if hz else "b"}"/><c:numFmt formatCode="General" sourceLinked="0"/>'
                '<c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:spPr><a:ln w="12700"><a:solidFill><a:srgbClr val="9E9E9E"/></a:solidFill></a:ln></c:spPr>'
                f'{_txpr(800)}<c:crossAx val="222"/><c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="0"/></c:catAx>'
                f'<c:valAx><c:axId val="222"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="{0 if show_val_axis else 1}"/><c:axPos val="{"b" if hz else "l"}"/>{grid}'
                f'<c:numFmt formatCode="{x(fmt)}" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{_txpr(800)}'
                '<c:crossAx val="111"/><c:crosses val="' + ("max" if hz else "autoZero") + '"/><c:crossBetween val="between"/></c:valAx>')
        legend = f'<c:legend><c:legendPos val="t"/><c:overlay val="0"/>{_txpr(800)}</c:legend>' if many else ""
        desc = f"{kind} chart of {', '.join(head[1:])} by {', '.join(cats[:6])}"
    elif kind in ("pie", "donut") and isinstance(sp.get("slices"), list) and sp["slices"]:
        Sl = sp["slices"]
        cats = [str(s.get("label", "")) for s in Sl]
        vals = [s.get("value") for s in Sl]
        n = len(cats)
        head = ["", str(sp.get("name") or "Value")]
        rows = [[cats[i], vals[i]] for i in range(n)]
        dpt = "".join(f'<c:dPt><c:idx val="{i}"/><c:bubble3D val="0"/><c:spPr><a:solidFill><a:srgbClr val="{tok(i)}"/></a:solidFill><a:ln w="19050"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:ln></c:spPr></c:dPt>' for i in range(n))
        lbl = (f'<c:dLbls><c:numFmt formatCode="{x(fmt)}" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>{_txpr(800, "FFFFFF" if kind == "donut" else "000000", True)}'
               '<c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/><c:showLeaderLines val="0"/></c:dLbls>')
        ser = (f'<c:ser><c:idx val="0"/><c:order val="0"/><c:tx><c:strRef><c:f>Sheet1!$B$1</c:f>{_cache_str([head[1]])}</c:strRef></c:tx>{dpt}{lbl}'
               f'<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${n + 1}</c:f>{_cache_str(cats)}</c:strRef></c:cat><c:val><c:numRef><c:f>Sheet1!$B$2:$B${n + 1}</c:f>{_cache_num(vals, fmt)}</c:numRef></c:val></c:ser>')
        plot = (f'<c:doughnutChart><c:varyColors val="1"/>{ser}<c:firstSliceAng val="0"/><c:holeSize val="58"/></c:doughnutChart>' if kind == "donut"
                else f'<c:pieChart><c:varyColors val="1"/>{ser}<c:firstSliceAng val="0"/></c:pieChart>')
        axes, legend = "", f'<c:legend><c:legendPos val="r"/><c:overlay val="0"/>{_txpr(800)}</c:legend>'
        desc = f"{kind} chart of {', '.join(cats[:6])}"
    else:
        return None
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
           '<c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/>'
           f'<c:plotArea><c:layout/>{plot}{axes}<c:spPr><a:noFill/></c:spPr></c:plotArea>{legend}<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
           '<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr><c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr/></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
           '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>')
    if raw:
        return xml, _workbook(head, rows), desc
    idx = len(pkg.charts) + 1
    pkg.charts.append((xml, _workbook(head, rows)))
    rid = pkg.rid("http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart", f"charts/chart{idx}.xml")
    n = pkg.pr_id()
    drawing = (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Chart {idx}" descr="{x(desc)}"/><wp:cNvGraphicFramePr/>'
               f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart r:id="{rid}"/></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
    return para(pkg, None, style="Figure", jc="center", raw_runs=drawing, keep_next=bool(b.get("source")))


# ------------------------------------------------------------------ markdown-ish lines (from the exporter's text walker) to paragraphs, for blocks with no Word equivalent
_INL = re.compile(r"(\*\*(.+?)\*\*|\*(.+?)\*|\[(.+?)\]\((.+?)\))")


def md_runs(text, base=None):
    out, pos = [], 0
    base = dict(base or {})
    for m in _INL.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], dict(base)))
        if m.group(2) is not None:
            out.append((m.group(2), {**base, "b": True}))
        elif m.group(3) is not None:
            out.append((m.group(3), {**base, "i": True}))
        else:
            out.append((m.group(4), {**base, "href": m.group(5)}))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], dict(base)))
    return [(t.replace("  \n", "\n"), a) for t, a in out if t]


def from_lines(pkg, lines, bullet_num, page_break=False):
    """Paragraphs, lists and tables from the Markdown the exporter writes for any block."""
    out, i = [], 0
    first = [page_break]

    def pb():
        v = first[0]
        first[0] = False
        return v
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.startswith("|"):
            blk = []
            while i < len(lines) and lines[i].startswith("|"):
                blk.append(lines[i])
                i += 1
            cells = lambda s: [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s.strip().strip("|"))]
            rows = [cells(r) for r in blk if not re.fullmatch(r"\|[\s\-:|]+\|", r.strip())]
            if rows:
                out.append(table(pkg, {"columns": rows[0], "rows": rows[1:], "align": ["left"] * len(rows[0])}, page_break=pb()))
        elif ln.startswith("- "):
            out.append(para(pkg, md_runs(ln[2:]), style="ListBullet", num=bullet_num, page_break=pb()))
            i += 1
        elif ln.startswith("> "):
            out.append(para(pkg, md_runs(ln[2:].lstrip("- ") if ln[2:].startswith("- ") else ln[2:]), style="Banner", page_break=pb()))
            i += 1
        elif re.match(r"^#{2,6} ", ln):
            lv = min(3, max(1, len(ln.split(" ")[0]) - 1))
            out.append(para(pkg, md_runs(ln.split(" ", 1)[1]), style=f"Heading{lv}", keep_next=True, page_break=pb()))
            i += 1
        elif ln.strip() == "---":
            out.append(para(pkg, [], style="Rule", page_break=pb()))
            i += 1
        elif ln.startswith("!["):
            m = re.match(r"!\[(.*?)\]\(assets/(.+?)\)", ln)
            if m:
                p = picture(pkg, m.group(2), m.group(1))
                if p:
                    out.append(p)
            i += 1
        elif re.fullmatch(r"\*[^*].*\*", ln.strip()):
            out.append(para(pkg, md_runs(ln.strip()[1:-1], {"i": True}), style="Note", page_break=pb()))
            i += 1
        else:
            out.append(para(pkg, md_runs(ln), style="Normal", page_break=pb()))
            i += 1
    return "".join(out)


# ------------------------------------------------------------------ styles and the other parts
def styles_xml(pkg):
    tk = pkg.tok
    navy, blue, grey_t, grey, grey_l = (hexcol(tk.get(k), d) for k, d in (("navy", "073763"), ("blue", "0049C7"), ("grey-text", "595959"), ("grey", "9E9E9E"), ("grey-light", "EEEEEE")))
    body, _ = font_pair(tk.get("font-body"), "Calibri")
    disp, _ = font_pair(tk.get("font-display"), "Georgia")
    ink = hexcol(tk.get("ink"), "000000")

    def style(sid, name, based="Normal", nxt=None, ppr="", rpr="", typ="paragraph", q=True, ui=None):
        return (f'<w:style w:type="{typ}" w:styleId="{sid}"><w:name w:val="{name}"/>' + (f'<w:basedOn w:val="{based}"/>' if based else "") + (f'<w:next w:val="{nxt}"/>' if nxt else "")
                + (f'<w:uiPriority w:val="{ui}"/>' if ui else "") + ("<w:qFormat/>" if q else "") + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + (f"<w:rPr>{rpr}</w:rPr>" if rpr else "") + "</w:style>")
    rf = lambda f: f'<w:rFonts w:ascii="{x(f)}" w:hAnsi="{x(f)}" w:eastAsia="{x(f)}" w:cs="{x(f)}"/>'
    sz = lambda px: f'<w:sz w:val="{hp(px)}"/><w:szCs w:val="{hp(px)}"/>'
    s = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', f'<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">',
         f'<w:docDefaults><w:rPrDefault><w:rPr>{rf(body)}{sz(20)}<w:lang w:val="en-GB" w:eastAsia="en-US" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>'
         '<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="372" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>',
         f'<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/><w:rPr><w:color w:val="{ink}"/></w:rPr></w:style>',
         '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/><w:uiPriority w:val="1"/><w:semiHidden/></w:style>',
         '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:uiPriority w:val="99"/><w:semiHidden/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/>'
         '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>',
         style("Title", "Title", nxt="Subtitle", ppr='<w:keepNext/><w:spacing w:before="0" w:after="120" w:line="264" w:lineRule="auto"/>', rpr=f'{rf(disp)}<w:color w:val="{navy}"/>{sz(56)}', ui=10),
         style("Subtitle", "Subtitle", nxt="Normal", ppr='<w:spacing w:before="0" w:after="120" w:line="300" w:lineRule="auto"/>', rpr=f'<w:color w:val="{grey_t}"/>{sz(32)}', ui=11),
         style("DocMeta", "Document Meta", ppr=f'<w:spacing w:before="120" w:after="0" w:line="240" w:lineRule="auto"/>', rpr=f'<w:color w:val="{grey_t}"/>{sz(18)}'),
         style("Heading1", "heading 1", nxt="Normal", ppr='<w:keepNext/><w:keepLines/><w:spacing w:before="280" w:after="140" w:line="288" w:lineRule="auto"/><w:outlineLvl w:val="0"/>', rpr=f'{rf(disp)}<w:color w:val="{navy}"/>{sz(40)}', ui=9),
         style("Heading2", "heading 2", nxt="Normal", ppr='<w:keepNext/><w:keepLines/><w:spacing w:before="200" w:after="120" w:line="288" w:lineRule="auto"/><w:outlineLvl w:val="1"/>', rpr=f'{rf(disp)}<w:color w:val="{ink}"/>{sz(32)}', ui=9),
         style("Heading3", "heading 3", nxt="Normal", ppr='<w:keepNext/><w:keepLines/><w:spacing w:before="160" w:after="80" w:line="288" w:lineRule="auto"/><w:outlineLvl w:val="2"/>', rpr=f'<w:b/><w:bCs/><w:color w:val="{blue}"/>{sz(20)}', ui=9),
         style("Lead", "Lead", ppr='<w:spacing w:after="160" w:line="288" w:lineRule="auto"/>', rpr=f'<w:color w:val="{grey_t}"/>'),
         style("ListBullet", "List Bullet", ppr='<w:spacing w:after="80" w:line="360" w:lineRule="auto"/><w:contextualSpacing w:val="0"/>', ui=36),
         style("ListNumber", "List Number", ppr='<w:spacing w:after="80" w:line="360" w:lineRule="auto"/>', ui=36),
         style("Quote", "Quote", nxt="Normal", ppr=f'<w:pBdr><w:left w:val="single" w:sz="16" w:space="10" w:color="{blue}"/></w:pBdr><w:spacing w:before="120" w:after="40" w:line="312" w:lineRule="auto"/><w:ind w:left="340"/>', rpr=f'{rf(disp)}{sz(32)}', ui=29),
         style("QuoteBy", "Quote Attribution", ppr=f'<w:pBdr><w:left w:val="single" w:sz="16" w:space="10" w:color="{blue}"/></w:pBdr><w:spacing w:before="0" w:after="160"/><w:ind w:left="340"/>', rpr=f'<w:color w:val="{grey_t}"/>{sz(18)}'),
         style("Banner", "Callout", ppr='<w:spacing w:before="60" w:after="160" w:line="300" w:lineRule="auto"/>', rpr=f'<w:b/><w:bCs/><w:color w:val="{grey_t}"/>'),
         style("Note", "Source Note", ppr='<w:spacing w:before="40" w:after="140" w:line="260" w:lineRule="auto"/>', rpr=f'<w:i/><w:iCs/><w:color w:val="{grey}"/>{sz(14)}'),
         style("Rule", "Rule", ppr=f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="{grey_l}"/></w:pBdr><w:spacing w:before="60" w:after="120" w:line="120" w:lineRule="exact"/>'),
         style("Figure", "Figure", ppr='<w:keepNext/><w:spacing w:before="60" w:after="60" w:line="240" w:lineRule="auto"/>'),
         style("TableText", "Table Text", ppr='<w:spacing w:before="40" w:after="40" w:line="264" w:lineRule="auto"/>', rpr=sz(20)),
         style("Footer", "footer", ppr='<w:tabs><w:tab w:val="right" w:pos="%d"/></w:tabs><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>' % TEXT_W, rpr=f'<w:color w:val="{grey}"/>{sz(14)}', q=False, ui=99),
         '<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:uiPriority w:val="99"/><w:rPr><w:color w:val="1155CC"/><w:u w:val="single"/></w:rPr></w:style>',
         '<w:style w:type="table" w:styleId="StudioTable"><w:name w:val="Studio Table"/><w:basedOn w:val="TableNormal"/><w:uiPriority w:val="59"/><w:tblPr><w:tblBorders>'
         '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="B9C0CA"/></w:tblBorders><w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="173" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/><w:right w:w="173" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>',
         "</w:styles>"]
    return "".join(s)


def numbering_xml(pkg):
    blue = pkg.color("blue", "0049C7")
    bullet = ('<w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="–"/><w:lvlJc w:val="left"/>'
              f'<w:pPr><w:ind w:left="{tw(22)}" w:hanging="{tw(22)}"/></w:pPr><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:hint="default"/><w:b/><w:color w:val="{blue}"/></w:rPr></w:lvl></w:abstractNum>')
    dec = ('<w:abstractNum w:abstractNumId="2"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
           f'<w:pPr><w:ind w:left="{tw(34)}" w:hanging="{tw(34)}"/></w:pPr></w:lvl></w:abstractNum>')
    nums = '<w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num>' + "".join(pkg.numbering)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' + bullet + dec + nums + "</w:numbering>")


def new_numbered(pkg):
    n = pkg.next_num
    pkg.next_num += 1
    pkg.numbering.append(f'<w:num w:numId="{n}"><w:abstractNumId w:val="2"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>')
    return n


def font_table(pkg):
    tk = pkg.tok
    out = ""
    for stack, fb, fam in ((tk.get("font-body"), "Calibri", "swiss"), (tk.get("font-display"), "Georgia", "roman")):
        name, alt = font_pair(stack, fb)
        out += f'<w:font w:name="{x(name)}">' + (f'<w:altName w:val="{x(alt)}"/>' if alt else "") + f'<w:family w:val="{fam}"/></w:font>'
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:fonts xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">{out}</w:fonts>'


def footer_xml(pkg, text):
    def fld(code):
        return (f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {code} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                '<w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')
    body = (f'<w:r><w:t xml:space="preserve">{x(text)}</w:t></w:r><w:r><w:tab/></w:r><w:r><w:t xml:space="preserve">Page </w:t></w:r>{fld("PAGE")}<w:r><w:t xml:space="preserve"> of </w:t></w:r>{fld("NUMPAGES")}')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr>{body}</w:p></w:ftr>')


def plain_text(s):
    return EX.plain(s)


# ------------------------------------------------------------------ the document
def build(folder):
    from .build import load_theme
    spec = EX._load(folder, "doc.json")
    if spec is None:
        raise EX.ExportError("not a doc")
    meta = spec.get("meta", {})
    theme = load_theme(meta.get("theme", "default"), folder)
    notes = []
    pkg = Pkg(folder, theme, notes)
    body = []
    pending_break = False
    text_only = {}
    walker = EX.Walker(notes)

    def take_break():
        nonlocal pending_break
        v, pending_break = pending_break, False
        return v

    # the title block
    body.append(para(pkg, runs_from_html(pkg, meta.get("title", "Document")), style="Title"))
    if meta.get("subtitle"):
        body.append(para(pkg, runs_from_html(pkg, meta["subtitle"]), style="Subtitle"))
    by = " · ".join(str(v) for v in (meta.get("author"), meta.get("date")) if v)
    if by:
        body.append(para(pkg, [(by, {})], style="DocMeta"))
    body.append(para(pkg, [], style="Rule", border=f'<w:bottom w:val="single" w:sz="18" w:space="1" w:color="{pkg.color("navy", "073763")}"/>', ind=f'w:right="{TEXT_W - tw(120)}"', spacing='w:before="120" w:after="200" w:line="120" w:lineRule="exact"'))
    bullet_num = 1
    for b in spec.get("blocks", []):
        t = b.get("type")
        pbk = take_break()
        try:
            if t == "pagebreak":
                pending_break = True
            elif t == "heading":
                lv = min(3, max(1, int(b.get("level", 2))))
                body.append(para(pkg, runs_from_html(pkg, b.get("html", "")), style=f"Heading{lv}", keep_next=True, jc=_jc(b), page_break=pbk))
            elif t == "paragraph":
                body.append(para(pkg, runs_from_html(pkg, b.get("html", "")), style="Normal", jc=_jc(b), ind=_ind(b), page_break=pbk))
            elif t == "lead":
                body.append(para(pkg, runs_from_html(pkg, b.get("html", "")), style="Lead", page_break=pbk))
            elif t == "note":
                body.append(para(pkg, runs_from_html(pkg, b.get("html", "")), style="Note", jc="center" if b.get("align") == "center" else None, page_break=pbk))
            elif t == "banner":
                v = b.get("variant")
                if b.get("icon"):
                    notes.append("a callout's round icon is not carried over")
                navy = pkg.color("navy", "073763")
                runs = [(tx, {**a, "color": navy} if a.get("b") and not a.get("color") else a) for tx, a in runs_from_html(pkg, b.get("html", ""))]
                body.append(para(pkg, runs, style="Banner", jc="center" if v in ("centered", "center-text") else None, page_break=pbk))
            elif t == "quote":
                body.append(para(pkg, runs_from_html(pkg, b.get("html", "")), style="Quote", jc=_jc(b), ind=_ind(b), page_break=pbk))
                if b.get("by"):
                    body.append(para(pkg, runs_from_html(pkg, b["by"]), style="QuoteBy"))
            elif t == "rule":
                body.append(para(pkg, [], style="Rule", page_break=pbk))
            elif t in ("bullets", "numbered"):
                items = b.get("items", [])
                num = bullet_num if t == "bullets" else new_numbered(pkg)
                for k, it in enumerate(items):
                    txt = it if isinstance(it, str) else (it.get("html") or it.get("text") or "")
                    body.append(para(pkg, runs_from_html(pkg, txt), style="ListBullet" if t == "bullets" else "ListNumber", num=num, page_break=(pbk and k == 0)))
            elif t == "table" and isinstance(b.get("columns"), list) and isinstance(b.get("rows"), list):
                body.append(table(pkg, b, page_break=pbk))
            elif t == "image":
                p = picture(pkg, str(b.get("src", "")), plain_text(b.get("alt", "")), max_h=int(b.get("max_h", 250)), h=b.get("h"), align="center")
                if p:
                    body.append(p if not pbk else p.replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1))
            elif t == "chart":
                p = chart_part(pkg, b)
                if p:
                    body.append(p if not pbk else p.replace("<w:pPr>", "<w:pPr><w:pageBreakBefore/>", 1))
                    if b.get("source"):
                        body.append(para(pkg, runs_from_html(pkg, b["source"]), style="Note"))
                else:
                    notes.append(f"a {b.get('chart')} chart was written as a data table (Word has no native chart for it)")
                    body.append(from_lines(pkg, walker.lines(b), bullet_num, page_break=pbk))
            else:
                text_only[t] = text_only.get(t, 0) + 1
                body.append(from_lines(pkg, walker.lines(b), bullet_num, page_break=pbk))
        except (ValueError, KeyError, TypeError) as e:
            notes.append(f"a {t} block could not be written ({type(e).__name__}: {e}) and was skipped")
    for t, n in sorted(text_only.items()):
        notes.append(f"{n} {t} block(s) were written as plain paragraphs and lists, with no picture (diagrams and layouts need the server renderer)")
    notes += [m for m in walker.notes if "image" not in m and not m.startswith("a diagram")]
    sect = (f'<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="{PAGE_W}" w:h="{PAGE_H}"/>'
            f'<w:pgMar w:top="{MARGIN_TOP}" w:right="{MARGIN_X}" w:bottom="{MARGIN_BOTTOM}" w:left="{MARGIN_X}" w:header="500" w:footer="{tw(52) - 200}" w:gutter="0"/></w:sectPr>')
    document = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>{"".join(body)}{sect}</w:body></w:document>'

    footer_text = (theme.get("chrome") or {}).get("footer") or ""
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
          '<Default Extension="png" ContentType="image/png"/><Default Extension="jpg" ContentType="image/jpeg"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="gif" ContentType="image/gif"/>'
          '<Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
          '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
          '<Override PartName="/word/fontTable.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml"/>'
          '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
          + "".join(f'<Override PartName="/word/charts/chart{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>' for i in range(1, len(pkg.charts) + 1))
          + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
          '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                 '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                 '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>')
    R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
    drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             f'<Relationship Id="rIdStyles" Type="{R}styles" Target="styles.xml"/><Relationship Id="rIdNum" Type="{R}numbering" Target="numbering.xml"/>'
             f'<Relationship Id="rIdSettings" Type="{R}settings" Target="settings.xml"/><Relationship Id="rIdFonts" Type="{R}fontTable" Target="fontTable.xml"/>'
             f'<Relationship Id="rIdFooter" Type="{R}footer" Target="footer1.xml"/>'
             + "".join(f'<Relationship Id="{i}" Type="{t}" Target="{x(tg)}"' + (' TargetMode="External"' if ext else "") + "/>" for i, t, tg, ext in pkg.rels) + "</Relationships>")
    settings = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:zoom w:percent="100"/>'
                '<w:defaultTabStop w:val="720"/><w:characterSpacingControl w:val="doNotCompress"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>')
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{x(plain_text(meta.get("title", "")))}</dc:title><dc:subject>{x(plain_text(meta.get("subtitle", "")))}</dc:subject><dc:creator>{x(meta.get("author") or "studio")}</dc:creator>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created><dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified></cp:coreProperties>')
    app = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>studio</Application></Properties>'

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/_rels/document.xml.rels", drels)
        z.writestr("word/styles.xml", styles_xml(pkg))
        z.writestr("word/numbering.xml", numbering_xml(pkg))
        z.writestr("word/settings.xml", settings)
        z.writestr("word/fontTable.xml", font_table(pkg))
        z.writestr("word/footer1.xml", footer_xml(pkg, footer_text))
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app)
        for name, data in pkg.media.items():
            z.writestr("word/media/" + name, data)
        for i, (cxml, wb) in enumerate(pkg.charts, 1):
            z.writestr(f"word/charts/chart{i}.xml", cxml)
            z.writestr(f"word/charts/_rels/chart{i}.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       f'<Relationship Id="rId1" Type="{R}package" Target="../embeddings/Microsoft_Excel_Sheet{i}.xlsx"/></Relationships>')
            z.writestr(f"word/embeddings/Microsoft_Excel_Sheet{i}.xlsx", wb)
    notes.append("fonts: headings use the theme's display font; where it is not installed Word substitutes the fallback named in the file")
    return buf.getvalue(), sorted(set(notes))
