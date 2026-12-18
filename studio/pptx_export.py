"""A deck as a native PowerPoint file (.pptx), written with the standard library (a .pptx is a zip of XML) from what a real browser laid out.

Each slide is measured in the browser (see pptx_extract.py) and rebuilt as native PowerPoint objects at the same positions:
  text is real, editable text boxes (the slide title is the title placeholder, so the outline view and slide navigator work);
  cards, panels, pills, rules and bars are real shapes with their fills, borders, rounded corners and shadows;
  tables are real PowerPoint tables; bar, column, line, area, pie and donut charts are native charts whose data opens in Excel;
  icons and diagrams are pictures, kept as SVG (recolourable in PowerPoint) with a PNG for older versions;
  the theme's colours and fonts are the file's theme, so new shapes you add match.

What does not carry over, listed in the report: web fonts that are not installed (PowerPoint substitutes), CSS effects with no PowerPoint
equivalent (blur, blend modes, inner shadows), the other chart kinds (waterfall, funnel, scatter) which become pictures, and bullet lists, which are
one text box per item rather than one list.

    build(folder) -> (bytes, notes)
"""
import base64
import datetime
import hashlib
import io
import math
import re
import time
import zipfile
from xml.sax.saxutils import escape as _esc

from . import docx_export as DX
from . import exporter as EX
from . import pptx_extract as X
from . import render as RN

SLIDE_W, SLIDE_H = 12192000, 6858000          # 13.333 x 7.5 in
SRC_W = 1440.0                                # the page's design width, in px
EPX = SLIDE_W / SRC_W                         # EMU per px
LIMIT = 420                                   # seconds for a whole deck
MAX_SLIDES = 250

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def E(v):
    return int(round(float(v) * EPX))


def esc(s):
    return _esc(_BAD.sub("", str(s)), {'"': "&quot;"})


def sz(px):
    """CSS px to hundredths of a point (1440px = 960pt)."""
    return max(100, min(400000, int(round(float(px) * 66.667))))


def alpha(a):
    return f'<a:alpha val="{int(round(max(0, min(1, a)) * 100000))}"/>' if a is not None and a < 0.999 else ""


def solid(c, a=1.0):
    return f'<a:solidFill><a:srgbClr val="{c}">{alpha(a)}</a:srgbClr></a:solidFill>'


class Fonts:
    """Which font names are serif, so a font that is not installed is replaced by a similar kind (pitchFamily) rather than a default."""

    def __init__(self, theme):
        tok = theme.get("tokens", {})
        self.display = DX.font_pair(tok.get("font-display"), "Georgia")[0]
        self.body = DX.font_pair(tok.get("font-body"), "Calibri")[0]
        stack = str(tok.get("font-display", "")).lower()
        self.serif = {self.display.lower()} if "serif" in stack and "sans-serif" not in stack else set()
        self.serif |= {"georgia", "times new roman", "cambria", "garamond", "palatino"}

    def xml(self, name, tag="latin"):
        n = (name or "").strip() or self.body
        pf = "18" if n.lower() in self.serif else "34"
        return f'<a:{tag} typeface="{esc(n)}" pitchFamily="{pf}" charset="0"/>'


# ------------------------------------------------------------------ one slide being written
class SlideW:
    def __init__(self, fonts, media):
        self.fonts, self.media = fonts, media
        self.shapes, self.rels, self.next = [], [], 2
        self.title = ""

    def id(self):
        self.next += 1
        return self.next

    def rel(self, typ, target, external=False):
        rid = f"rId{len(self.rels) + 2}"        # rId1 is the layout
        self.rels.append((rid, typ, target, external))
        return rid

    def link(self, url):
        for rid, t, tg, ext in self.rels:
            if ext and tg == url:
                return rid
        return self.rel(REL + "hyperlink", url, True)

    # ---- text
    def run_xml(self, r):
        if r.get("br"):
            return "<a:br><a:rPr lang=\"en-US\"/></a:br>"
        attrs = f'lang="en-US" sz="{sz(r["s"])}" b="{1 if r["b"] else 0}" i="{1 if r["i"] else 0}"'
        if r.get("u"):
            attrs += ' u="sng"'
        if r.get("st"):
            attrs += ' strike="sngStrike"'
        if r.get("ls"):
            attrs += f' spc="{int(round(r["ls"] * 66.667))}"'
        if r.get("sup"):
            attrs += ' baseline="30000"'
        elif r.get("sub"):
            attrs += ' baseline="-25000"'
        inner = solid(DX.hexcol(r["c"]), r.get("ca", 1)) + self.fonts.xml(r["f"]) + self.fonts.xml(r["f"], "cs")
        if r.get("href"):
            inner += f'<a:hlinkClick r:id="{self.link(r["href"])}"/>'
        return f'<a:r><a:rPr {attrs} dirty="0">{inner}</a:rPr><a:t>{esc(r["t"])}</a:t></a:r>'

    def para_xml(self, runs, algn, lh, end_sz=None, ind=0):
        if not runs:
            return f'<a:p><a:pPr algn="{algn}"/><a:endParaRPr lang="en-US" sz="{sz(end_sz or 14)}"/></a:p>'
        hang = f' marL="0" indent="{E(ind)}"' if ind else ""
        ppr = f'<a:pPr{hang} algn="{algn}"><a:lnSpc><a:spcPts val="{int(round(lh * 66.667))}"/></a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft></a:pPr>'
        return f'<a:p>{ppr}{"".join(self.run_xml(r) for r in runs)}</a:p>'

    def text(self, it):
        x, w = it["x"], it["w"]
        wrap = "none" if it["lines"] == 1 else "square"
        if it["lines"] > 1:                     # a little slack, since PowerPoint's line breaks can differ from the browser's
            extra = w * 0.03
            if it["algn"] == "ctr":
                x, w = x - extra / 2, w + extra
            elif it["algn"] == "r":
                x, w = x - extra, w + extra
            else:
                w += extra
        else:                                   # one line never wraps; keep the box at least as wide as the text
            w = max(w, 1)
        i = self.id()
        ph = '<p:nvPr><p:ph type="title"/></p:nvPr>' if it.get("title") else "<p:nvPr/>"
        cnv = '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>' if it.get("title") else '<p:cNvSpPr txBox="1"/>'
        name = "Title" if it.get("title") else f"Text {i}"
        body = self.para_xml(it["runs"], it["algn"], it["lh"], ind=it.get("ind", 0))
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/>{cnv}{ph}</p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(it["y"])}"/><a:ext cx="{E(w)}" cy="{E(it["h"])}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="{wrap}" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t" rtlCol="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>{body}</p:txBody></p:sp>')
        if it.get("title"):
            self.title = "".join(r.get("t", " ") for r in it["runs"]).strip()

    # ---- shapes
    @staticmethod
    def fill_xml(f):
        if not f:
            return "<a:noFill/>"
        if "grad" in f:
            g = f["grad"]
            gs = "".join(f'<a:gs pos="{int(round(s["p"] * 1000))}"><a:srgbClr val="{s["c"]}">{alpha(s["a"])}</a:srgbClr></a:gs>' for s in g["stops"])
            return f'<a:gradFill rotWithShape="1"><a:gsLst>{gs}</a:gsLst><a:lin ang="{int(((g["ang"] - 90) % 360) * 60000)}" scaled="0"/></a:gradFill>'
        return solid(f["c"], f.get("a", 1))

    def shape(self, it):
        x, y, w, h = it["x"], it["y"], it["w"], it["h"]
        ln = it.get("line")
        if ln:                                   # a CSS border is inside the box; a PowerPoint line is centred on the edge
            half = ln["w"] / 2
            x, y, w, h = x + half, y + half, max(0.5, w - ln["w"]), max(0.5, h - ln["w"])
            dash = f'<a:prstDash val="{ln["dash"]}"/>' if ln.get("dash") else ""
            line = f'<a:ln w="{E(ln["w"])}">{solid(ln["c"], ln.get("a", 1))}{dash}</a:ln>'
        else:
            line = "<a:ln><a:noFill/></a:ln>"
        sh = it.get("shadow")
        eff = ""
        if sh:
            dist = math.hypot(sh["x"], sh["y"])
            ang = int((math.degrees(math.atan2(sh["y"], sh["x"])) % 360) * 60000)
            eff = (f'<a:effectLst><a:outerShdw blurRad="{E(sh["b"])}" dist="{E(dist)}" dir="{ang}" algn="ctr" rotWithShape="0">'
                   f'<a:srgbClr val="{sh["c"]}">{alpha(sh["a"])}</a:srgbClr></a:outerShdw></a:effectLst>')
        geom = it["geom"]
        av = "<a:avLst/>"
        if geom == "roundRect":
            av = f'<a:avLst><a:gd name="adj" fmla="val {int(min(0.5, it["adj"]) * 100000)}"/></a:avLst>'
        rot = f' rot="{int(it["rot"]) * 60000}"' if it.get("rot") else ""
        i = self.id()
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{geom.capitalize()} {i}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm{rot}><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm><a:prstGeom prst="{geom}">{av}</a:prstGeom>'
            f'{self.fill_xml(it.get("fill"))}{line}{eff}</p:spPr></p:sp>')

    # ---- pictures
    def picture(self, it, png, svg=None):
        i = self.id()
        rid = self.rel(REL + "image", "../media/" + self.media.add("png", png))
        ext = ""
        if svg:
            srid = self.rel(REL + "image", "../media/" + self.media.add("svg", svg))
            ext = (f'<a:extLst><a:ext uri="{{96DAC541-7B7A-43D3-8B79-37D633B846F1}}"><asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" r:embed="{srid}"/></a:ext></a:extLst>')
        descr = esc(it.get("alt") or "")
        self.shapes.append(
            f'<p:pic><p:nvPicPr><p:cNvPr id="{i}" name="Picture {i}" descr="{descr}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}">{ext}</a:blip><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{E(it["x"])}" y="{E(it["y"])}"/><a:ext cx="{E(it["w"])}" cy="{E(it["h"])}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')

    # ---- charts
    def chart(self, it, chart_no, desc):
        i = self.id()
        rid = self.rel(REL + "chart", f"../charts/chart{chart_no}.xml")
        self.shapes.append(
            f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{i}" name="Chart {i}" descr="{esc(it.get("alt") or desc)}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{E(it["x"])}" y="{E(it["y"])}"/><a:ext cx="{E(it["w"])}" cy="{E(it["h"])}"/></p:xfrm>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="{rid}"/></a:graphicData></a:graphic></p:graphicFrame>')

    # ---- tables
    def table(self, it):
        self._share_edges(it)
        cols = it["cols"]
        ncol = len(cols)
        grid = "".join(f'<a:gridCol w="{E(c)}"/>' for c in cols)
        trs = []
        for row in it["rows"]:
            tcs, col = [], 0
            for c in sorted(row["cells"], key=lambda c: c["c0"]):
                while col < c["c0"] and col < ncol:       # a gap in the row
                    tcs.append(self._tc(None))
                    col += 1
                span = max(1, min(c["span"], ncol - col))
                tcs.append(self._tc(c, span))
                tcs += [self._tc(None, 1, merged=True) for _ in range(span - 1)]
                col += span
            while col < ncol:
                tcs.append(self._tc(None))
                col += 1
            trs.append(f'<a:tr h="{E(row["h"])}">{"".join(tcs)}</a:tr>')
        i = self.id()
        self.shapes.append(
            f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{i}" name="Table {i}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{E(it["x"])}" y="{E(it["y"])}"/><a:ext cx="{E(it["w"])}" cy="{E(it["h"])}"/></p:xfrm>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr/><a:tblGrid>{grid}</a:tblGrid>{"".join(trs)}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')

    @staticmethod
    def _share_edges(it):
        """PowerPoint draws a line shared by two cells from one of them, so a border set on only one side of the edge can vanish: give both sides the same border."""
        rows = it["rows"]
        for i in range(len(rows) - 1):
            below = {c["c0"]: c for c in rows[i + 1]["cells"]}
            for c in rows[i]["cells"]:
                d = below.get(c["c0"])
                if not d:
                    continue
                if c["b"][2] and not d["b"][0]:
                    d["b"][0] = c["b"][2]
                elif d["b"][0] and not c["b"][2]:
                    c["b"][2] = d["b"][0]
        for row in rows:
            cs = sorted(row["cells"], key=lambda c: c["c0"])
            for a, b in zip(cs, cs[1:]):
                if a["b"][1] and not b["b"][3]:
                    b["b"][3] = a["b"][1]
                elif b["b"][3] and not a["b"][1]:
                    a["b"][1] = b["b"][3]

    def _tc(self, c, span=1, merged=False):
        if merged:
            return '<a:tc hMerge="1"><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></a:txBody><a:tcPr/></a:tc>'
        if c is None:
            return '<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></a:txBody><a:tcPr/></a:tc>'
        t, r, b, l = c["pad"]
        end = c["runs"][0]["s"] if c["runs"] and not c["runs"][0].get("br") else 14
        para = self.para_xml(c["runs"], c["algn"], c["lh"], end)

        def edge(tag, bd):
            if not bd:
                return f'<a:{tag} w="0"><a:noFill/></a:{tag}>'
            return f'<a:{tag} w="{E(bd["w"])}" cap="flat" cmpd="sng" algn="ctr">{solid(bd["c"], bd.get("a", 1))}<a:prstDash val="solid"/></a:{tag}>'
        bt, br_, bb, bl = c["b"]
        fill = solid(c["fill"]["c"], c["fill"].get("a", 1)) if c.get("fill") else "<a:noFill/>"
        gs = f' gridSpan="{span}"' if span > 1 else ""
        return (f'<a:tc{gs}><a:txBody><a:bodyPr/><a:lstStyle/>{para}</a:txBody>'
                f'<a:tcPr marL="{E(l)}" marR="{E(r)}" marT="{E(t)}" marB="{E(b)}" anchor="{c["va"]}">{edge("lnL", bl)}{edge("lnR", br_)}{edge("lnT", bt)}{edge("lnB", bb)}{fill}</a:tcPr></a:tc>')

    def xml(self, head):
        bg = ""
        if head.get("bg"):
            bg = f'<p:bg><p:bgPr>{solid(head["bg"])}<a:effectLst/></p:bgPr></p:bg>'
        elif head.get("bgGrad"):
            bg = f'<p:bg><p:bgPr>{self.fill_xml({"grad": head["bgGrad"]})}<a:effectLst/></p:bgPr></p:bg>'
        name = esc(self.title or "Slide")
        return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sld {NS}><p:cSld name="{name}">{bg}<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
                + "".join(self.shapes) + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


class Media:
    def __init__(self):
        self.files = {}

    def add(self, ext, data):
        name = hashlib.sha1(data).hexdigest()[:16] + "." + ext
        self.files[name] = data
        return name


# ------------------------------------------------------------------ pictures from the page
def _capture(pg, it, mode, pad=0):
    """A PNG of one element with a transparent background (the element, or only its own paint without its children)."""
    pg.send("Emulation.setDefaultBackgroundColorOverride", {"color": {"r": 0, "g": 0, "b": 0, "a": 0}})
    rect = pg.eval(f"({X.CAPTURE_PREP})({it['id']},'{mode}')")
    if not rect or rect[2] < 1 or rect[3] < 1:
        pg.eval(f"({X.CAPTURE_PREP})(0,'off')")
        return None
    if pad:                                   # the page lets diagram text run past its box, so take a margin and keep it on the slide
        x0, y0 = max(0, rect[0] - pad), max(0, rect[1] - pad)
        x1, y1 = min(SRC_W, rect[0] + rect[2] + pad), min(SRC_W * 9 / 16, rect[1] + rect[3] + pad)
        rect = [x0, y0, x1 - x0, y1 - y0]
    scale = 2.0
    while rect[2] * rect[3] * scale * scale > 5_000_000 and scale > 1:
        scale -= 0.5
    try:
        it.update(x=rect[0], y=rect[1], w=rect[2], h=rect[3])
        return pg.shot(rect[0], rect[1], rect[2], rect[3], scale)
    finally:
        pg.eval(f"({X.CAPTURE_PREP})(0,'off')")


def _png_size(data):
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _raw_image(src):
    m = re.match(r"data:image/(png|jpeg);base64,(.*)$", src, re.S)
    if not m:
        return None
    try:
        return m.group(1), base64.b64decode(m.group(2))
    except ValueError:
        return None


# ------------------------------------------------------------------ package parts
def _theme_xml(pkg, fonts):
    c = pkg.color
    cols = [("dk1", c("ink", "000000")), ("lt1", "FFFFFF"), ("dk2", c("navy", "1F2A44")), ("lt2", c("panel", "EEF5FC")), ("accent1", c("blue", "0049C7")),
            ("accent2", c("navy", "073763")), ("accent3", c("viz-2", "C9DAF8")), ("accent4", c("viz-4", "9E9E9E")), ("accent5", c("viz-5", "5F7F9F")),
            ("accent6", c("viz-pos", "1B7F3B")), ("hlink", c("blue-link", "1155CC")), ("folHlink", c("pill-year-fg", "351C75"))]
    scheme = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in cols)
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="studio"><a:themeElements>'
            f'<a:clrScheme name="studio">{scheme}</a:clrScheme>'
            f'<a:fontScheme name="studio"><a:majorFont>{fonts.xml(fonts.display)}<a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont>{fonts.xml(fonts.body)}<a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
            '<a:fmtScheme name="studio"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
            '<a:lnStyleLst><a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
            '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
            '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>'
            '</a:themeElements></a:theme>')


def _ph(i, name, typ, x, y, w, h, idx=None):
    ix = f' idx="{idx}"' if idx is not None else ""
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="{typ}"{ix}/></p:nvPr></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
            f'<p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0"><a:normAutofit/></a:bodyPr><a:lstStyle/><a:p><a:r><a:rPr lang="en-US"/><a:t>{name}</a:t></a:r></a:p></p:txBody></p:sp>')


GRP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
       '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')


def _master_xml():
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldMaster {NS}><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>{GRP}'
            + _ph(2, "Title", "title", 30, 13, 1150, 90) + _ph(3, "Text", "body", 30, 118, 1380, 544, 1)
            + '</p:spTree></p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
            '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
            '<p:txStyles><p:titleStyle><a:lvl1pPr algn="l"><a:defRPr sz="2267" kern="1200"><a:solidFill><a:schemeClr val="tx2"/></a:solidFill><a:latin typeface="+mj-lt"/></a:defRPr></a:lvl1pPr></p:titleStyle>'
            '<p:bodyStyle><a:lvl1pPr marL="0" indent="0" algn="l"><a:defRPr sz="1333" kern="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="+mn-lt"/></a:defRPr></a:lvl1pPr></p:bodyStyle>'
            '<p:otherStyle><a:defPPr><a:defRPr lang="en-US"/></a:defPPr></p:otherStyle></p:txStyles></p:sldMaster>')


def _layout_xml():
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldLayout {NS} type="titleOnly" preserve="1"><p:cSld name="Title Only"><p:spTree>{GRP}'
            + _ph(2, "Title", "title", 30, 13, 1150, 90) + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')


def build(folder):
    from .build import load_theme
    spec = EX._load(folder, "deck.json")
    if spec is None:
        raise EX.ExportError("not a deck")
    meta = spec.get("meta", {})
    theme = load_theme(meta.get("theme", "default"), folder)
    fonts = Fonts(theme)
    notes = []
    pkg = DX.Pkg(folder, theme, notes)
    media = Media()
    slides = []               # (SlideW, head)
    charts = []               # (xml, workbook)
    totals = {"text": 0, "shape": 0, "pic": 0, "svg": 0, "chart": 0, "table": 0}
    fallback = {}
    cache = {}                # svg+size -> (png, svg)

    with RN.session(folder, limit=LIMIT) as (pg, snotes, kind):
        if kind != "deck":
            raise EX.ExportError("only a deck can be exported to PowerPoint")
        pg.wait_for(RN.READY, what="the deck")
        pg.eval(RN.FONTS, wait=True, timeout=40)
        n = pg.eval("document.querySelectorAll('.slide').length")
        if not n:
            raise EX.ExportError("the deck has no slides")
        if n > MAX_SLIDES:
            raise EX.ExportError(f"this deck has {n} slides; PowerPoint export is limited to {MAX_SLIDES}")
        for i in range(1, n + 1):
            pg.eval(f"location.hash='#{i}'")
            pg.wait_for(f"[...document.querySelectorAll('.slide')].findIndex(x=>x.classList.contains('on'))==={i - 1}", timeout=10, what=f"slide {i}")
            pg.eval("new Promise(r=>setTimeout(r,250))", wait=True)
            d = pg.eval(X.EXTRACT)
            if not d:
                continue
            sw = SlideW(fonts, media)
            head = d["head"]
            for it in d["items"]:
                k = it["k"]
                if k == "shape":
                    sw.shape(it)
                    totals["shape"] += 1
                elif k == "text":
                    sw.text(it)
                    totals["text"] += 1
                elif k == "table":
                    sw.table(it)
                    totals["table"] += 1
                elif k == "viz":
                    made = None
                    sp = it.get("spec")
                    decorated = isinstance(sp, dict) and (sp.get("callout") or sp.get("center"))   # a callout arrow or a donut's centre label has no native chart equivalent
                    if isinstance(sp, dict) and sp.get("kind") and not decorated:
                        b = dict(sp)
                        b["chart"] = sp["kind"]
                        try:
                            made = DX.chart_part(pkg, b, raw=True)
                        except (KeyError, ValueError, TypeError):
                            made = None
                    if made:
                        xml, wb, desc = made
                        xml = re.sub(r'sz="(\d+)"', lambda m: f'sz="{int(int(m.group(1)) * 1.5)}"', xml)
                        charts.append((xml, wb))
                        sw.chart(it, len(charts), desc)
                        totals["chart"] += 1
                    else:
                        kd = (sp or {}).get("kind", "chart") + (" (with a callout or centre label)" if decorated else "")
                        fallback[kd] = fallback.get(kd, 0) + 1
                        _add_pic(pg, sw, dict(it, svg=True), cache, totals, mode="on")
                elif k == "pic":
                    _add_pic(pg, sw, it, cache, totals, mode="self" if it.get("self") else "on")
            slides.append((sw, head))
    if fallback:
        notes.append("kept as pictures (PowerPoint has no matching native chart): " + ", ".join(f"{v} {k}" for k, v in sorted(fallback.items())))
    notes.append(f"{len(slides)} slides: {totals['text']} text boxes, {totals['shape']} shapes, {totals['table']} tables, {totals['chart']} native charts, {totals['pic']} pictures ({totals['svg']} as recolourable SVG)")
    notes.append("each bullet or list item is its own text box, so reflowing a list in PowerPoint is manual")
    notes.append(f"fonts: text uses the theme's fonts ({fonts.display}, {fonts.body}); a computer without them shows a similar font, and line breaks may shift slightly")
    notes += [m for m in snotes if "font" not in m]
    return _package(folder, meta, pkg, fonts, media, slides, charts), notes


def _add_pic(pg, sw, it, cache, totals, mode):
    totals["pic"] += 1
    if it.get("raw") and it.get("nw") and it.get("nh") and abs((it["nw"] / it["nh"]) / (it["w"] / max(it["h"], 0.1)) - 1) < 0.02:
        got = _raw_image(it["raw"])
        if got:
            ext, data = got
            rid = sw.rel(REL + "image", "../media/" + sw.media.add("png" if ext == "png" else "jpeg", data))
            i = sw.id()
            sw.shapes.append(
                f'<p:pic><p:nvPicPr><p:cNvPr id="{i}" name="Picture {i}" descr="{esc(it.get("alt") or "")}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
                f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
                f'<p:spPr><a:xfrm><a:off x="{E(it["x"])}" y="{E(it["y"])}"/><a:ext cx="{E(it["w"])}" cy="{E(it["h"])}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
            return
    svg = None
    if it.get("svg"):
        svg = pg.eval(f"({X.SVG_STANDALONE})({it['id']})")
    key = hashlib.sha1(((svg or "") + f"{it['w']:.0f}x{it['h']:.0f}" if svg else f"id{it['id']}-{it['x']}-{it['y']}").encode()).hexdigest()
    if svg and key in cache:
        png, rel = cache[key]
        it.update(x=it["x"] + rel[0], y=it["y"] + rel[1], w=it["w"] + rel[2], h=it["h"] + rel[3])
    else:
        before = (it["x"], it["y"], it["w"], it["h"])
        png = _capture(pg, it, mode, pad=28 if (svg is not None and "<text" in svg and mode == "on") else 0)
        if svg and png:
            cache[key] = (png, (it["x"] - before[0], it["y"] - before[1], it["w"] - before[2], it["h"] - before[3]))
    if not png:
        totals["pic"] -= 1
        return
    if svg and "<text" not in svg:        # text in an SVG is drawn with whatever font PowerPoint has and can clip, so those stay exact PNGs
        totals["svg"] += 1
        sw.picture(it, png, svg.encode("utf-8"))
    else:
        sw.picture(it, png)


def _package(folder, meta, pkg, fonts, media, slides, charts):
    ct = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>',
          '<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="svg" ContentType="image/svg+xml"/>',
          '<Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/>',
          '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
          '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
          '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
          '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
          '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>',
          '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>',
          '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>',
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
          '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>']
    for i in range(1, len(slides) + 1):
        ct.append(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>')
    for i in range(1, len(charts) + 1):
        ct.append(f'<Override PartName="/ppt/charts/chart{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>')
    ct.append("</Types>")
    R = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    root_rels = (R + f'<Relationship Id="rId1" Type="{REL}officeDocument" Target="ppt/presentation.xml"/>'
                 '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                 f'<Relationship Id="rId3" Type="{REL}extended-properties" Target="docProps/app.xml"/></Relationships>')
    prels = [f'<Relationship Id="rId1" Type="{REL}slideMaster" Target="slideMasters/slideMaster1.xml"/>',
             f'<Relationship Id="rId2" Type="{REL}theme" Target="theme/theme1.xml"/>',
             f'<Relationship Id="rId3" Type="{REL}presProps" Target="presProps.xml"/>',
             f'<Relationship Id="rId4" Type="{REL}viewProps" Target="viewProps.xml"/>',
             f'<Relationship Id="rId5" Type="{REL}tableStyles" Target="tableStyles.xml"/>']
    ids = []
    for i in range(1, len(slides) + 1):
        prels.append(f'<Relationship Id="rId{i + 10}" Type="{REL}slide" Target="slides/slide{i}.xml"/>')
        ids.append(f'<p:sldId id="{255 + i}" r:id="rId{i + 10}"/>')
    title = esc(DX.plain_text(meta.get("title") or "Deck"))
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pres = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
            f'<p:sldIdLst>{"".join(ids)}</p:sldIdLst><p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/><p:notesSz cx="6858000" cy="9144000"/>'
            '<p:defaultTextStyle><a:defPPr><a:defRPr lang="en-US"/></a:defPPr></p:defaultTextStyle></p:presentation>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "".join(ct))
        z.writestr("_rels/.rels", root_rels)
        z.writestr("docProps/core.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>{title}</dc:title><dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created><dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified></cp:coreProperties>')
        z.writestr("docProps/app.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>studio</Application><Slides>{len(slides)}</Slides></Properties>')
        z.writestr("ppt/presentation.xml", pres)
        z.writestr("ppt/_rels/presentation.xml.rels", R + "".join(prels) + "</Relationships>")
        z.writestr("ppt/slideMasters/slideMaster1.xml", _master_xml())
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", R + f'<Relationship Id="rId1" Type="{REL}slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="{REL}theme" Target="../theme/theme1.xml"/></Relationships>')
        z.writestr("ppt/slideLayouts/slideLayout1.xml", _layout_xml())
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", R + f'<Relationship Id="rId1" Type="{REL}slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>')
        z.writestr("ppt/theme/theme1.xml", _theme_xml(pkg, fonts))
        z.writestr("ppt/presProps.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentationPr {NS}/>')
        z.writestr("ppt/viewProps.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:viewPr {NS}><p:normalViewPr><p:restoredLeft sz="15620"/><p:restoredTop sz="94660"/></p:normalViewPr></p:viewPr>')
        z.writestr("ppt/tableStyles.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>')
        for i, (sw, head) in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", sw.xml(head))
            rel = f'<Relationship Id="rId1" Type="{REL}slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            for rid, typ, target, ext in sw.rels:
                rel += f'<Relationship Id="{rid}" Type="{typ}" Target="{esc(target)}"' + (' TargetMode="External"' if ext else "") + "/>"
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", R + rel + "</Relationships>")
        for i, (cxml, wb) in enumerate(charts, 1):
            z.writestr(f"ppt/charts/chart{i}.xml", cxml)
            z.writestr(f"ppt/charts/_rels/chart{i}.xml.rels", R + f'<Relationship Id="rId1" Type="{REL}package" Target="../embeddings/Microsoft_Excel_Sheet{i}.xlsx"/></Relationships>')
            z.writestr(f"ppt/embeddings/Microsoft_Excel_Sheet{i}.xlsx", wb)
        for name, data in media.files.items():
            z.writestr("ppt/media/" + name, data)
    return buf.getvalue()
