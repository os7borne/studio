"""Read and write .xlsx (Excel) and CSV for sheets. Standard library only: an .xlsx is a zip of XML files.

    data = export_bytes(spec)            sheet.json spec -> bytes of an .xlsx (formulas, cached values, formats, widths, frozen rows)
    spec, report = import_xlsx(path)     .xlsx -> a sheet spec, and a report of what could not be carried over
    spec, report = import_csv(path)      CSV -> a sheet spec
    text = export_csv(spec, tab)

An import never executes anything: formulas are stored as text and checked by our own engine, XML with a DOCTYPE or entities is refused,
and file sizes are capped. What studio cannot represent (charts, images, macros, merged cells, conditional formats ...) is listed in
report["notes"] instead of being dropped silently.
"""
import csv
import datetime
import io
import posixpath
import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

from . import formulas as F
from . import sheet as S

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PNS = "http://schemas.openxmlformats.org/package/2006/relationships"
MAX_FILE = 25 * 1024 * 1024
MAX_UNZIPPED = 150 * 1024 * 1024
MAX_MEMBER = 60 * 1024 * 1024

BUILTIN_FMT = {"General": 0, "0": 1, "0.00": 2, "#,##0": 3, "#,##0.00": 4, "0%": 9, "0.00%": 10}
IMPORT_FMT = {0: "General", 1: "0", 2: "0.00", 3: "#,##0", 4: "#,##0.00", 9: "0%", 10: "0.00%", 14: "yyyy-mm-dd", 15: "dd-mmm-yy", 16: "dd-mmm",
              17: "mmm-yy", 22: "yyyy-mm-dd", 37: "#,##0;(#,##0)", 38: "#,##0;(#,##0)", 39: "#,##0.00;(#,##0.00)", 40: "#,##0.00;(#,##0.00)", 41: "#,##0", 42: "#,##0", 43: "#,##0.00", 44: "#,##0.00",
              45: "General", 46: "General", 47: "General"}
ERRORS = {"#DIV/0!", "#REF!", "#NAME?", "#VALUE!", "#N/A", "#NUM!", "#NULL!"}


class XlsxError(ValueError):
    pass


# ====================================================================== export
def _c(tag, attrs=None, inner=None):
    a = "".join(f" {k}={quoteattr(str(v))}" for k, v in (attrs or {}).items())
    return f"<{tag}{a}/>" if inner is None else f"<{tag}{a}>{inner}</{tag}>"


def _argb(hex_):
    return "FF" + hex_.lstrip("#").upper()


def _border_xml(sides):
    """sides: any of l r t b. A thin dark line on each."""
    def side(tag, k):
        return f'<{tag} style="thin"><color rgb="FF1B2330"/></{tag}>' if k in sides else f"<{tag}/>"
    return f"<border>{side('left', 'l')}{side('right', 'r')}{side('top', 't')}{side('bottom', 'b')}<diagonal/></border>"


class _Styles:
    """Collects the distinct (format, bold, italic, colour, fill, alignment, underline, wrap, borders) combinations a sheet uses."""

    def __init__(self):
        self.xfs = [("General", False, False, None, None, None, False, False, "")]
        self.index = {self.xfs[0]: 0}

    def get(self, cell):
        st = cell.get("s", {})
        key = (cell.get("fmt") or "General", bool(st.get("b")), bool(st.get("i")), st.get("color"), st.get("bg"), st.get("al"), bool(st.get("u")), bool(st.get("wrap")), st.get("bd") or "")
        if key not in self.index:
            self.index[key] = len(self.xfs)
            self.xfs.append(key)
        return self.index[key]

    def xml(self):
        fonts, fills, custom, borders = [(False, False, None, False)], [None, "gray125"], {}, [""]
        xfs = []
        for fmt, b, i, color, bg, al, u, wrap, bd in self.xfs:
            fk = (b, i, color, u)
            if fk not in fonts:
                fonts.append(fk)
            fo = fonts.index(fk)
            fi = 0
            if bg:
                if bg not in fills:
                    fills.append(bg)
                fi = fills.index(bg)
            if bd not in borders:
                borders.append(bd)
            bi = borders.index(bd)
            if fmt in BUILTIN_FMT:
                nf = BUILTIN_FMT[fmt]
            else:
                if fmt not in custom:
                    custom[fmt] = 164 + len(custom)
                nf = custom[fmt]
            attrs = {"numFmtId": nf, "fontId": fo, "fillId": fi, "borderId": bi, "xfId": 0}
            if nf:
                attrs["applyNumberFormat"] = 1
            if fo:
                attrs["applyFont"] = 1
            if fi:
                attrs["applyFill"] = 1
            if bi:
                attrs["applyBorder"] = 1
            if al or wrap:
                attrs["applyAlignment"] = 1
                aa = {}
                if al:
                    aa["horizontal"] = al
                if wrap:
                    aa["wrapText"] = 1
                xfs.append(_c("xf", attrs, _c("alignment", aa)))
            else:
                xfs.append(_c("xf", attrs))
        fx = []
        for b, i, color, u in fonts:
            parts = ("<b/>" if b else "") + ("<i/>" if i else "") + ("<u/>" if u else "") + '<sz val="11"/>' + (_c("color", {"rgb": _argb(color)}) if color else "") + '<name val="Calibri"/>'
            fx.append(f"<font>{parts}</font>")
        fl = []
        for f in fills:
            if f is None:
                fl.append('<fill><patternFill patternType="none"/></fill>')
            elif f == "gray125":
                fl.append('<fill><patternFill patternType="gray125"/></fill>')
            else:
                fl.append(f'<fill><patternFill patternType="solid"><fgColor rgb="{_argb(f)}"/><bgColor indexed="64"/></patternFill></fill>')
        nf = "".join(_c("numFmt", {"numFmtId": i, "formatCode": code}) for code, i in custom.items())
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<styleSheet xmlns="{NS}">' + (f'<numFmts count="{len(custom)}">{nf}</numFmts>' if custom else "")
                + f'<fonts count="{len(fx)}">{"".join(fx)}</fonts><fills count="{len(fl)}">{"".join(fl)}</fills>'
                + f'<borders count="{len(borders)}">{"".join(_border_xml(b) for b in borders)}</borders>'
                '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                f'<cellXfs count="{len(xfs)}">{"".join(xfs)}</cellXfs>'
                '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


def _num(v):
    return repr(v) if isinstance(v, float) else str(v)


def _filter_xml(tab, book):
    """Excel's own filter: it lists the values that stay visible, not the hidden ones."""
    f = tab["filter"]
    r1, c1, r2, _ = S._box(f["range"])
    cols = ""
    for col, vals in sorted(f["hide"].items(), key=lambda kv: F.col_number(kv[0])):
        shown = {F.fmt_value(book.value(tab["name"], f"{col}{r}"), (tab["cells"].get(f"{col}{r}") or {}).get("fmt")) for r in range(r1 + 1, r2 + 1)} - set(vals)
        inner = "".join(_c("filter", {"val": v}) for v in sorted(shown - {""}))
        cols += _c("filterColumn", {"colId": F.col_number(col) - c1}, _c("filters", {"blank": 1} if "" in shown else None, inner))
    return _c("autoFilter", {"ref": f["range"]}, cols)


def _sheet_xml(tab, styles, strings, legacy_rid=None, book=None):
    rows = {}
    hidden = S.hidden_rows(book, tab) if book else set()
    for ref, cell in tab["cells"].items():
        p = F.parse_ref(ref)
        if p:
            rows.setdefault(p[0], []).append((p[1], ref, cell))
    out = []
    for r in sorted(rows):
        cs = []
        for _, ref, cell in sorted(rows[r]):
            attrs = {"r": ref}
            s = styles.get(cell)
            if s:
                attrs["s"] = s
            if "f" in cell:
                v = cell.get("c")
                inner = _c("f", None, escape(cell["f"]))
                if isinstance(v, bool):
                    attrs["t"] = "b"
                    inner += _c("v", None, "1" if v else "0")
                elif isinstance(v, (int, float)):
                    inner += _c("v", None, _num(v))
                elif isinstance(v, str) and v.startswith("#"):
                    attrs["t"] = "e"
                    inner += _c("v", None, escape(v if v in ERRORS else "#REF!"))
                elif isinstance(v, str):
                    attrs["t"] = "str"
                    inner += _c("v", None, escape(v))
                cs.append(_c("c", attrs, inner))
            elif "v" in cell:
                v = cell["v"]
                if isinstance(v, bool):
                    attrs["t"] = "b"
                    cs.append(_c("c", attrs, _c("v", None, "1" if v else "0")))
                elif isinstance(v, (int, float)):
                    cs.append(_c("c", attrs, _c("v", None, _num(v))))
                else:
                    attrs["t"] = "s"
                    cs.append(_c("c", attrs, _c("v", None, strings.add(str(v)))))
            else:
                cs.append(_c("c", attrs))
        out.append(_c("row", {"r": r, **({"hidden": 1} if r in hidden else {})}, "".join(cs)))
    fr, fc = tab.get("freeze", {}).get("rows", 0), tab.get("freeze", {}).get("cols", 0)
    if fr or fc:
        pane = {"topLeftCell": F.ref_name(fr + 1, fc + 1), "activePane": "bottomRight" if fr and fc else "bottomLeft" if fr else "topRight", "state": "frozen"}
        if fc:
            pane["xSplit"] = fc
        if fr:
            pane["ySplit"] = fr
        view = _c("sheetViews", None, _c("sheetView", {"workbookViewId": 0}, _c("pane", pane)))
    else:
        view = _c("sheetViews", None, _c("sheetView", {"workbookViewId": 0}))
    cols = ""
    if tab["cols"]:
        cx = "".join(_c("col", {"min": F.col_number(k), "max": F.col_number(k), "width": round(max(1, (v["w"] - 5) / 7), 2), "customWidth": 1})
                     for k, v in sorted(tab["cols"].items(), key=lambda kv: F.col_number(kv[0])))
        cols = _c("cols", None, cx)
    flt = _filter_xml(tab, book) if tab.get("filter") and book else ""
    # print setup: landscape, one page wide, and the page's own default row height and column width (24px rows, 100px columns)
    legacy = f'<legacyDrawing r:id="{legacy_rid}"/>' if legacy_rid else ""
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<worksheet xmlns="{NS}" xmlns:r="{RNS}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>{view}'
            '<sheetFormatPr defaultColWidth="13.57" defaultRowHeight="18" customHeight="1"/>'
            f'{cols}<sheetData>{"".join(out)}</sheetData>{flt}'
            '<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/><pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/>'
            f'{legacy}</worksheet>')


def _notes(comments, tabs):
    """Open cell comments ("Tab!A1") grouped by tab name -> {tab: [(ref, text)]}; only cells that exist as tabs are kept."""
    out = {}
    names = {t["name"] for t in tabs}
    for c in comments or []:
        if not isinstance(c, dict) or c.get("status") == "done":
            continue
        tab, _, ref = str(c.get("blockId", "")).rpartition("!")
        if tab in names and F.parse_ref(ref):
            who = str(c.get("author") or c.get("by") or "").strip()
            kind = str(c.get("type") or "").strip()
            head = (kind + (" - " + who if who else "")).strip()
            out.setdefault(tab, []).append((ref, (head + ": " if head else "") + str(c.get("text", ""))))
    return out


def _comments_xml(notes):
    body = "".join(f'<comment ref="{ref}" authorId="0"><text><r><rPr><sz val="9"/><rFont val="Tahoma"/></rPr><t xml:space="preserve">{escape(text)}</t></r></text></comment>' for ref, text in notes)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<comments xmlns="{NS}"><authors><author>studio</author></authors><commentList>{body}</commentList></comments>')


def _vml(notes):
    shapes = ""
    for i, (ref, _) in enumerate(notes):
        r, c = F.parse_ref(ref)
        shapes += (f'<v:shape id="_x0000_s{1025 + i}" type="#_x0000_t202" style="position:absolute;margin-left:80pt;margin-top:2pt;width:200pt;height:70pt;z-index:{i + 1};visibility:hidden" fillcolor="#ffffe1" o:insetmode="auto">'
                   '<v:fill color2="#ffffe1"/><v:shadow on="t" color="black" obscured="t"/><v:path o:connecttype="none"/><v:textbox style="mso-direction-alt:auto"><div style="text-align:left"></div></v:textbox>'
                   f'<x:ClientData ObjectType="Note"><x:MoveWithCells/><x:SizeWithCells/><x:Anchor>{c}, 15, {max(r - 1, 0)}, 2, {c + 3}, 15, {r + 4}, 4</x:Anchor><x:AutoFill>False</x:AutoFill><x:Row>{r - 1}</x:Row><x:Column>{c - 1}</x:Column></x:ClientData></v:shape>')
    return ('<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel">'
            '<o:shapelayout v:ext="edit"><o:idmap v:ext="edit" data="1"/></o:shapelayout>'
            '<v:shapetype id="_x0000_t202" coordsize="21600,21600" o:spt="202" path="m,l,21600r21600,l21600,xe"><v:stroke joinstyle="miter"/><v:path gradientshapeok="t" o:connecttype="rect"/></v:shapetype>'
            + shapes + '</xml>')


class _Strings:
    def __init__(self):
        self.items, self.index = [], {}

    def add(self, s):
        if s not in self.index:
            self.index[s] = len(self.items)
            self.items.append(s)
        return str(self.index[s])

    def xml(self):
        body = "".join(_c("si", None, _c("t", {"xml:space": "preserve"}, escape(s))) for s in self.items)
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<sst xmlns="{NS}" count="{len(self.items)}" uniqueCount="{len(self.items)}">{body}</sst>')


def export_bytes(spec, comments=None):
    """A sheet spec -> the bytes of an .xlsx file. comments: the sheet's comments.json list; open ones become Excel notes on their cells."""
    S.ensure(spec)
    b = S.recalc(spec)  # cached values are fresh
    styles, strings = _Styles(), _Strings()
    notes = _notes(comments, spec["tabs"])
    sheets = [_sheet_xml(t, styles, strings, "rId1" if t["name"] in notes else None, b) for t in spec["tabs"]]
    n = len(spec["tabs"])
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(n))
          + '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
          '<Default Extension="vml" ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>'
          + "".join(f'<Override PartName="/xl/comments{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.comments+xml"/>' for i, t in enumerate(spec["tabs"]) if t["name"] in notes)
          + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<Relationships xmlns="{PNS}"><Relationship Id="rId1" Type="{RNS}/officeDocument" Target="xl/workbook.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          f'<workbook xmlns="{NS}" xmlns:r="{RNS}"><bookViews><workbookView/></bookViews><sheets>'
          + "".join(_c("sheet", {"name": t["name"], "sheetId": i + 1, "r:id": f"rId{i + 1}"}) for i, t in enumerate(spec["tabs"]))
          + '</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' f'<Relationships xmlns="{PNS}">'
              + "".join(f'<Relationship Id="rId{i + 1}" Type="{RNS}/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(n))
              + f'<Relationship Id="rId{n + 1}" Type="{RNS}/styles" Target="styles.xml"/><Relationship Id="rId{n + 2}" Type="{RNS}/sharedStrings" Target="sharedStrings.xml"/></Relationships>')
    title = escape(str(spec["meta"].get("title", "")))
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + title + '</dc:title><dc:creator>studio</dc:creator></cp:coreProperties>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("docProps/core.xml", core)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", styles.xml())
        z.writestr("xl/sharedStrings.xml", strings.xml())
        for i, x in enumerate(sheets):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", x)
            nt = notes.get(spec["tabs"][i]["name"])
            if nt:
                z.writestr(f"xl/comments{i + 1}.xml", _comments_xml(nt))
                z.writestr(f"xl/drawings/vmlDrawing{i + 1}.vml", _vml(nt))
                z.writestr(f"xl/worksheets/_rels/sheet{i + 1}.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' f'<Relationships xmlns="{PNS}"><Relationship Id="rId1" Type="{RNS}/vmlDrawing" Target="../drawings/vmlDrawing{i + 1}.vml"/><Relationship Id="rId2" Type="{RNS}/comments" Target="../comments{i + 1}.xml"/></Relationships>')
    return buf.getvalue()


def export(folder, path=None):
    """Write <folder>/<name>.xlsx (or path). Returns the path."""
    import os
    spec = S.load(folder)
    path = path or os.path.join(folder, os.path.basename(os.path.normpath(folder)) + ".xlsx")
    import json
    try:
        with open(os.path.join(folder, "comments.json"), encoding="utf-8") as f:
            comments = json.load(f)
    except (OSError, ValueError):
        comments = []
    with open(path, "wb") as f:
        f.write(export_bytes(spec, comments))
    return path


def export_csv(spec, tab=None):
    """One tab as CSV text, with the values as shown (formats applied)."""
    S.ensure(spec)
    t = S._tab(spec, tab or spec["tabs"][0]["name"])
    b = S.recalc(spec)
    rows, cols = S.used_range(t)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    for r in range(1, rows + 1):
        line = []
        for c in range(1, cols + 1):
            ref = F.ref_name(r, c)
            cell = t["cells"].get(ref) or {}
            text = F.fmt_value(b.value(t["name"], ref), cell.get("fmt"))
            line.append("'" + text if text[:1] in "=+-@" and not _is_numberish(text) else text)  # a spreadsheet would run it as a formula
        w.writerow(line)
    return out.getvalue()


def _is_numberish(text):
    return bool(re.match(r"^[-+]?[\d,]*\.?\d+%?$", text))


# ====================================================================== import
def _parse(data, what):
    head = data[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in data[:65536].upper():
        raise XlsxError(f"{what} contains a DOCTYPE or entity declaration, which is not allowed")
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise XlsxError(f"{what} is not valid XML ({e})")


def _q(tag):
    return f"{{{NS}}}{tag}"


def _text_of(si):
    return "".join(t.text or "" for t in si.iter(_q("t")) if not _in_phonetic(si, t))


def _in_phonetic(si, t):
    for rph in si.iter(_q("rPh")):
        if t in list(rph.iter(_q("t"))):
            return True
    return False


def _clean_code(code):
    """An Excel number-format code -> one of ours, without colours or padding. A second section is kept only when it shows negatives in brackets."""
    parts = code.split(";")
    first = _clean_section(parts[0])
    neg = _clean_section(parts[1]) if len(parts) > 1 else ""
    return f"{first};{neg}" if "(" in neg and "(" not in first and first != "General" and re.search(r"[#0]", neg) else first


def _clean_section(code):
    code = re.sub(r"\[\$([^\-\]]*)(?:-[^\]]*)?\]", r"\1", code)
    code = re.sub(r"\[[^\]]*\]", "", code)
    code = re.sub(r"_.|\*.", "", code)
    code = code.replace("\\", "")
    low = re.sub(r'"[^"]*"', "", code).lower()
    if re.search(r"[hs]", low) and re.search(r"[ymd]", low):
        return "yyyy-mm-dd"
    if re.search(r"h|s(?!tring)", low) and not re.search(r"[#0]", low):
        return "General"
    if "e+" in low or "e-" in low or "?" in low or "/" in low and not re.search(r"[ymd]", low):
        return "General"
    return code.strip() or "General"


def _shift(formula, dr, dc):
    """Move the relative references in a shared formula by (dr, dc)."""
    parts = re.split(r'("(?:[^"]|"")*")', formula)

    def one(m):
        cd, col, rd, row = m.groups()
        c = F.col_number(col) + (0 if cd else dc)
        r = int(row) + (0 if rd else dr)
        if c < 1 or r < 1:
            return "#REF!"
        return f"{cd}{F.col_letters(c)}{rd}{r}"
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"(?<![A-Za-z0-9_.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![A-Za-z0-9_(])", one, parts[i])
    return "".join(parts)


def import_xlsx(path):
    """An .xlsx file -> (spec, report). A damaged, encrypted or unusual file raises XlsxError with a plain reason."""
    import zlib
    try:
        return _import_xlsx(path)
    except (zipfile.BadZipFile, zlib.error, KeyError, NotImplementedError, RuntimeError, OSError) as e:
        raise XlsxError(f"that file could not be read; it may be damaged or password-protected ({type(e).__name__})")


def _import_xlsx(path):
    import os
    if os.path.getsize(path) > MAX_FILE:
        raise XlsxError("that file is larger than 25 MB")
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise XlsxError("that is not an .xlsx file (it is not a zip). An old .xls file must be saved as .xlsx first")
    with z:
        infos = z.infolist()
        if sum(i.file_size for i in infos) > MAX_UNZIPPED or any(i.file_size > MAX_MEMBER for i in infos):
            raise XlsxError("that file expands to more than studio will open")
        names = set(z.namelist())
        if "xl/workbook.xml" not in names:
            raise XlsxError("that does not look like an Excel workbook (no xl/workbook.xml)")
        notes = []

        def read(n):
            return z.read(n)

        wb = _parse(read("xl/workbook.xml"), "workbook.xml")
        date1904 = (wb.find(_q("workbookPr")) is not None and wb.find(_q("workbookPr")).get("date1904") in ("1", "true"))
        rels = {}
        if "xl/_rels/workbook.xml.rels" in names:
            for r in _parse(read("xl/_rels/workbook.xml.rels"), "workbook rels"):
                tgt = r.get("Target", "")
                rels[r.get("Id")] = posixpath.normpath(tgt[1:] if tgt.startswith("/") else posixpath.join("xl", tgt))
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = [_text_of(si) for si in _parse(read("xl/sharedStrings.xml"), "sharedStrings").findall(_q("si"))]
        xfs, theme_used = _read_styles(read("xl/styles.xml") if "xl/styles.xml" in names else None)
        spec = {"meta": {"title": os.path.splitext(os.path.basename(path))[0].replace("_", " ").replace("-", " ").title(), "subtitle": "", "author": "", "date": "",
                         "theme": "default", "output": "sheet.html"}, "tabs": []}
        core = "docProps/core.xml"
        if core in names:
            try:
                tl = _parse(read(core), "core.xml").find("{http://purl.org/dc/elements/1.1/}title")
                if tl is not None and (tl.text or "").strip():
                    spec["meta"]["title"] = tl.text.strip()[:200]
            except XlsxError:
                pass
        sheets_el = wb.find(_q("sheets"))
        found = list(sheets_el) if sheets_el is not None else []
        if not found:
            raise XlsxError("that workbook has no sheets")
        stats = {"formulas_kept": 0, "static_formulas": [], "dropped_cells": 0, "renamed": [], "merged": 0}
        ids = 0
        for el in found:
            if len(spec["tabs"]) >= S.MAX_TABS:
                notes.append(f"only the first {S.MAX_TABS} tabs were imported")
                break
            rid = el.get(f"{{{RNS}}}id")
            part = rels.get(rid)
            if not part or part not in names or "worksheets/" not in part:
                notes.append(f"the tab '{el.get('name')}' is not a normal worksheet (a chart sheet or similar), so it was skipped")
                continue
            name = el.get("name") or f"Sheet{len(spec['tabs']) + 1}"
            clean = re.sub(r"[\[\]:*?/\\']", "-", name)[:31] or f"Sheet{len(spec['tabs']) + 1}"
            while any(t["name"].lower() == clean.lower() for t in spec["tabs"]):
                clean = (clean[:28] + "-" + str(len(spec["tabs"]) + 1))[:31]
            if clean != name:
                stats["renamed"].append((name, clean))
            if el.get("state") in ("hidden", "veryHidden"):
                notes.append(f"the tab '{name}' was hidden in Excel; it is shown here")
            ids += 1
            tab = {"id": f"t{ids}", "name": clean, "cols": {}, "freeze": {"rows": 0, "cols": 0}, "cells": {}}
            _read_sheet(_parse(read(part), part), tab, shared, xfs, date1904, stats, notes)
            spec["tabs"].append(tab)
        if not spec["tabs"]:
            raise XlsxError("no worksheets could be read from that file")
        if theme_used:
            notes.append("some colours came from the Excel theme and were simplified or left out")
        for prefix, label in (("xl/charts/", "charts"), ("xl/media/", "images"), ("xl/pivotTables/", "pivot tables"), ("xl/slicers/", "slicers")):
            if any(n.startswith(prefix) for n in names):
                notes.append(f"{label} in the file were not imported")
        if "xl/vbaProject.bin" in names:
            notes.append("macros were not imported (studio never runs macros)")
        if any(n.startswith("xl/comments") or n.startswith("xl/threadedComments") for n in names):
            notes.append("cell comments in the file were not imported")
        if wb.find(_q("definedNames")) is not None and len(list(wb.find(_q("definedNames")))):
            notes.append("named ranges were not imported; formulas that use them show #NAME?")
    spec_tabs = spec["tabs"]
    _settle_filters(spec)
    if stats["merged"]:
        notes.append(f"{stats['merged']} merged cell area(s) were un-merged")
    if stats["dropped_cells"]:
        notes.append(f"{stats['dropped_cells']} cells outside A1:{F.ref_name(F.MAX_ROWS, F.MAX_COLS)} were left out")
    for old, new in stats["renamed"]:
        notes.append(f"the tab '{old}' was renamed '{new}' because tab names cannot contain [ ] : * ? / \\ or '")
    # formulas our engine cannot run keep their last value from Excel instead
    for t in spec_tabs:
        for ref, cell in list(t["cells"].items()):
            if "f" not in cell:
                continue
            try:
                node = F.parse(cell["f"])
                bad = sorted(F.unknown_functions(node))
            except F.FormulaError:
                bad = ["(a formula studio cannot read)"]
            if bad:
                stats["static_formulas"].append(f"{t['name']}!{ref} ({', '.join(bad)})")
                cached = cell.pop("c", None)
                cell.pop("f")
                if cached is not None:
                    cell["v"] = cached
    cached_map = {(t["name"], r): c.get("c") for t in spec_tabs for r, c in t["cells"].items() if "f" in c}
    S.recalc(spec)
    diffs = []
    for t in spec_tabs:
        for ref, cell in t["cells"].items():
            old = cached_map.get((t["name"], ref))
            if "f" in cell and old is not None and F.is_num(old) and F.is_num(cell.get("c")):
                if abs(old - cell["c"]) > 1e-9 * max(1, abs(old)):
                    diffs.append(f"{t['name']}!{ref}")
    if stats["static_formulas"]:
        ex = ", ".join(stats["static_formulas"][:5]) + (" ..." if len(stats["static_formulas"]) > 5 else "")
        notes.append(f"{len(stats['static_formulas'])} formula(s) use functions studio does not have, so they were kept as their last values from Excel: {ex}")
    if diffs:
        notes.append(f"{len(diffs)} formula(s) calculate to a different number here than Excel's saved value, such as {', '.join(diffs[:4])}")
    formulas = sum(1 for t in spec_tabs for c in t["cells"].values() if "f" in c)
    report = {"tabs": len(spec_tabs), "cells": sum(len(t["cells"]) for t in spec_tabs), "formulas": formulas, "notes": notes}
    return spec, report


def _read_styles(data):
    """-> (list of xf dicts {fmt, b, i, color, bg, al}, whether theme colours were seen)"""
    if data is None:
        return [{}], False
    root = _parse(data, "styles.xml")
    theme = False
    custom = {int(n.get("numFmtId")): n.get("formatCode", "") for n in root.iter(_q("numFmt")) if (n.get("numFmtId") or "").isdigit()}
    fonts = []
    fe = root.find(_q("fonts"))
    for f in (list(fe) if fe is not None else []):
        b, i, u = f.find(_q("b")), f.find(_q("i")), f.find(_q("u"))
        col = f.find(_q("color"))
        color = None
        if col is not None:
            if col.get("rgb") and len(col.get("rgb")) == 8 and col.get("rgb").upper() not in ("FF000000",):
                color = "#" + col.get("rgb")[2:].upper()
            elif col.get("theme") is not None and col.get("theme") not in ("1",):
                theme = True
        fonts.append({"b": b is not None and b.get("val") not in ("0", "false"), "i": i is not None and i.get("val") not in ("0", "false"), "u": u is not None and u.get("val") not in ("none",), "color": color})
    fills = []
    fl = root.find(_q("fills"))
    for f in (list(fl) if fl is not None else []):
        pf = f.find(_q("patternFill"))
        bg = None
        if pf is not None and pf.get("patternType") == "solid":
            fg = pf.find(_q("fgColor"))
            if fg is not None and fg.get("rgb") and len(fg.get("rgb")) == 8:
                bg = "#" + fg.get("rgb")[2:].upper()
            elif fg is not None and (fg.get("theme") is not None or fg.get("indexed") is not None):
                theme = True
        fills.append(bg)
    bords = []
    be = root.find(_q("borders"))
    for bx in (list(be) if be is not None else []):
        sd = ""
        for tag, k in (("left", "l"), ("right", "r"), ("top", "t"), ("bottom", "b")):
            e = bx.find(_q(tag))
            if e is not None and e.get("style"):
                sd += k
        bords.append(sd)
    xfs = []
    cx = root.find(_q("cellXfs"))
    for x in (list(cx) if cx is not None else []):
        nid = int(x.get("numFmtId", "0") or 0)
        fmt = _clean_code(custom[nid]) if nid in custom else IMPORT_FMT.get(nid, "General")
        font = fonts[int(x.get("fontId", "0") or 0)] if int(x.get("fontId", "0") or 0) < len(fonts) else {}
        fid = int(x.get("fillId", "0") or 0)
        al = x.find(_q("alignment"))
        h = al.get("horizontal") if al is not None else None
        bid = int(x.get("borderId", "0") or 0)
        xfs.append({"fmt": fmt, "b": font.get("b"), "i": font.get("i"), "u": font.get("u"), "color": font.get("color"), "bg": fills[fid] if fid < len(fills) else None,
                    "al": h if h in ("left", "center", "right") else None,
                    "wrap": al is not None and al.get("wrapText") in ("1", "true"), "bd": bords[bid] if bid < len(bords) else ""})
    return xfs or [{}], theme


def _style_of(x):
    s = {}
    if x.get("b"):
        s["b"] = True
    if x.get("i"):
        s["i"] = True
    if x.get("color"):
        s["color"] = x["color"]
    if x.get("bg"):
        s["bg"] = x["bg"]
    if x.get("al"):
        s["al"] = x["al"]
    if x.get("u"):
        s["u"] = True
    if x.get("wrap"):
        s["wrap"] = True
    if x.get("bd"):
        s["bd"] = x["bd"]
    return s


def _read_sheet(root, tab, shared, xfs, date1904, stats, notes):
    for tag, label in (("conditionalFormatting", "conditional formatting"), ("dataValidations", "data validation"), ("hyperlinks", "hyperlinks"),
                       ("drawing", "drawings or charts")):
        if root.find(_q(tag)) is not None and not any(label in n for n in notes):
            notes.append(f"{label} was not imported")
    mc = root.find(_q("mergeCells"))
    if mc is not None:
        stats["merged"] += len(list(mc))
    pane = None
    sv = root.find(_q("sheetViews"))
    if sv is not None:
        for v in sv.iter(_q("pane")):
            pane = v
    if pane is not None and pane.get("state") in ("frozen", "frozenSplit"):
        tab["freeze"] = {"rows": min(20, int(float(pane.get("ySplit", "0") or 0))), "cols": min(10, int(float(pane.get("xSplit", "0") or 0)))}
    _read_filter(root.find(_q("autoFilter")), tab, notes)
    ce = root.find(_q("cols"))
    for col in (list(ce) if ce is not None else []):
        if col.get("customWidth") in ("1", "true") and col.get("width"):
            px = int(round(max(30, min(800, float(col.get("width")) * 7 + 5))))
            lo, hi = int(col.get("min", "1")), min(int(col.get("max", "1")), F.MAX_COLS)
            for c in range(lo, min(hi, lo + 60) + 1):
                if c <= F.MAX_COLS:
                    tab["cols"][F.col_letters(c)] = {"w": px}
    shared_f = {}
    sd = root.find(_q("sheetData"))
    row_no = 0
    for row in (list(sd) if sd is not None else []):
        row_no = int(row.get("r") or row_no + 1)
        col_no = 0
        for c in row:
            ref = c.get("r")
            p = F.parse_ref(ref) if ref else None
            col_no = p[1] if p else col_no + 1
            if not p:
                if ref and re.match(r"^[A-Z]{1,3}\d+$", ref):
                    stats["dropped_cells"] += 1
                continue
            cell = _read_cell(c, shared, xfs, date1904, p, shared_f)
            if cell:
                tab["cells"][ref] = cell


def _read_filter(el, tab, notes):
    """Keep the filter's range and which columns list values; which values that hides is known once every cell is in (see _settle_filters)."""
    if el is None or not el.get("ref"):
        return
    try:
        r1, c1, r2, c2 = S._box(el.get("ref"))
    except S.SheetError:
        return
    if r2 <= r1:
        return
    show = {}
    for fc in el.iter(_q("filterColumn")):
        fs = fc.find(_q("filters"))
        col = c1 + int(fc.get("colId", "0") or 0)
        if fs is None or len(fs.findall(_q("filter"))) != len(list(fs)) or col > c2:
            notes.append("a filter on dates, conditions or colours was not imported; every row is shown for it")
            continue
        show[F.col_letters(col)] = {x.get("val", "") for x in fs} | ({""} if fs.get("blank") in ("1", "true") else set())
    tab["filter"] = {"range": f"{F.ref_name(r1, c1)}:{F.ref_name(r2, c2)}", "hide": {}, "show": show}


def _settle_filters(spec):
    b = S.book(spec) if any(t.get("filter") for t in spec["tabs"]) else None
    for t in spec["tabs"]:
        f = t.get("filter")
        if not f:
            continue
        r1, _, r2, _ = S._box(f["range"])
        for col, vals in f.pop("show", {}).items():
            texts = {F.fmt_value(b.value(t["name"], f"{col}{r}"), (t["cells"].get(f"{col}{r}") or {}).get("fmt")) for r in range(r1 + 1, r2 + 1)}
            if texts - vals and texts & vals:   # a list that matches nothing here would hide everything, so it is left off
                f["hide"][col] = sorted(texts - vals)


def _read_cell(c, shared, xfs, date1904, p, shared_f):
    t = c.get("t", "n")
    v = c.find(_q("v"))
    vt = v.text if v is not None and v.text is not None else None
    st = int(c.get("s", "0") or 0)
    x = xfs[st] if st < len(xfs) else {}
    cell = {}
    value = None
    if t == "s" and vt is not None:
        i = int(vt)
        value = shared[i] if i < len(shared) else ""
    elif t == "inlineStr":
        is_ = c.find(_q("is"))
        value = _text_of(is_) if is_ is not None else ""
    elif t == "str":
        value = vt or ""
    elif t == "b":
        value = vt in ("1", "true")
    elif t == "e":
        value = vt or "#VALUE!"
    elif t == "d" and vt:
        try:
            value = (datetime.date.fromisoformat(vt[:10]) - F._BASE).days
        except ValueError:
            value = vt
    elif vt is not None and vt != "":
        try:
            n = float(vt)
            value = int(n) if n.is_integer() and abs(n) < 1e15 else n
        except ValueError:
            value = vt
    if date1904 and F.is_num(value) and x.get("fmt", "General") != "General" and re.search(r"[ymd]", x["fmt"]):
        value += 1462
    f = c.find(_q("f"))
    if f is not None:
        text = f.text
        if f.get("t") == "shared":
            si = f.get("si")
            if text:
                shared_f[si] = (text, p)
            elif si in shared_f:
                base, (r0, c0) = shared_f[si]
                text = _shift(base, p[0] - r0, p[1] - c0)
        if text and f.get("t") != "array":
            cell["f"] = re.sub(r"_xlfn\.|_xlws\.", "", text)
            if value is not None:
                cell["c"] = value
        elif value is not None:
            cell["v"] = value
    elif value is not None:
        if isinstance(value, str) and value in ERRORS and t == "e":
            cell["v"] = value  # an error literal: kept as text
        else:
            cell["v"] = value
    if x.get("fmt") and x["fmt"] != "General" and (cell or v is not None):
        cell["fmt"] = x["fmt"]
    s = _style_of(x)
    if s and (cell or any(s.get(k) for k in ("bg",))):
        cell["s"] = s
    return cell or None


# ====================================================================== CSV
def _guess(text):
    """A CSV field -> (value, format or None). Only unambiguous numbers, percents and ISO dates become numbers."""
    s = text.strip()
    if s == "":
        return None, None
    if re.match(r"^-?(0|[1-9]\d*)$", s) and len(s) < 16:
        return int(s), None
    if re.match(r"^-?(0|[1-9]\d*)\.\d+$", s) and len(s) < 17:
        return float(s), None
    if re.match(r"^-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$", s):
        v = float(s.replace(",", ""))
        return (int(v) if v.is_integer() else v), "#,##0" + (".00" if "." in s else "")
    if re.match(r"^-?\d+(\.\d+)?%$", s):
        v = float(s[:-1]) / 100
        return v, "0%" if "." not in s else "0.0%"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m:
        try:
            return (datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) - F._BASE).days, "yyyy-mm-dd"
        except ValueError:
            pass
    return text, None


def import_csv(path_or_text, title=None, header=True, tab="Sheet1"):
    """CSV (a file path, or the text itself when it contains a newline) -> (spec, report). A cell that starts with = stays text."""
    import os
    if "\n" not in path_or_text and os.path.isfile(path_or_text):
        if os.path.getsize(path_or_text) > MAX_FILE:
            raise XlsxError("that file is larger than 25 MB")
        raw = open(path_or_text, "rb").read()
        title = title or os.path.splitext(os.path.basename(path_or_text))[0].replace("_", " ").replace("-", " ").title()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
    else:
        text = path_or_text
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    spec = S.new_spec(title or "Imported data", tab)
    t = spec["tabs"][0]
    notes, formats = [], {}
    r = 0
    cut_rows = cut_cols = False
    try:
        for row in csv.reader(io.StringIO(text, newline=""), dialect):
            if not any(x.strip() for x in row):
                if r == 0:
                    continue
            r += 1
            if r > F.MAX_ROWS:
                cut_rows = True
                break
            if len(row) > F.MAX_COLS:
                cut_cols = True
            for j, x in enumerate(row[:F.MAX_COLS], start=1):
                v, fmt = (_guess(x) if not (header and r == 1) else ((x if x.strip() else None), None))
                if v is None:
                    continue
                cell = {"v": v}
                if fmt:
                    cell["fmt"] = fmt
                if header and r == 1:
                    cell["s"] = {"b": True}
                t["cells"][F.ref_name(r, j)] = cell
    except csv.Error as e:
        raise XlsxError(f"that CSV could not be read ({e})")
    if not t["cells"]:
        raise XlsxError("that CSV has no data")
    if header:
        t["freeze"] = {"rows": 1, "cols": 0}
    if cut_rows:
        notes.append(f"only the first {F.MAX_ROWS} rows were imported")
    if cut_cols:
        notes.append(f"only the first {F.MAX_COLS} columns were imported")
    rows, cols = S.used_range(t)
    for c in range(1, cols + 1):  # a width that suits the longest text in the first 200 rows
        longest = max((len(str(t["cells"].get(F.ref_name(rr, c), {}).get("v", ""))) for rr in range(1, min(rows, 200) + 1)), default=8)
        t["cols"][F.col_letters(c)] = {"w": int(max(70, min(360, longest * 8 + 24)))}
    S.recalc(spec)
    return spec, {"tabs": 1, "cells": len(t["cells"]), "formulas": 0, "notes": notes}
