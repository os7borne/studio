"""Sheets: a spreadsheet kept as sheet.json (the source of truth), with formulas, number formats and several tabs.

    sheets/<name>/sheet.json
      {"meta": {"title", "subtitle", "author", "date", "theme", "output": "sheet.html"},
       "tabs": [{"id": "t1", "name": "Budget", "cols": {"A": {"w": 220}}, "freeze": {"rows": 1, "cols": 0},
                 "cells": {"A1": {"v": "Item", "s": {"b": true}},
                           "B2": {"f": "SUM(B3:B9)", "c": 120, "fmt": "#,##0"}}}]}

A cell has "v" (a number, text or true/false) or "f" (a formula without the "="), and "c", the last computed value of a formula,
kept so an exported .xlsx opens with the right numbers. Optional: "fmt" (a number format) and "s" (style: b, i, al, bg, color).
Everything is recomputed whenever the sheet is saved, so "c" is never trusted on the way in.
"""
import html
import json
import os
import re
import threading

from . import formulas as F
from .security import keep_owner

MAX_TABS = 20
LOCK = threading.RLock()  # every read-modify-write of a sheet (agents, the browser) goes through this
STYLE_KEYS = ("b", "i", "al", "bg", "color")
ALIGN = ("left", "center", "right")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
NAME_OK = re.compile(r"^[^\[\]:*?/\\']{1,31}$")  # Excel's rules for a tab name, minus the apostrophe


class SheetError(ValueError):
    pass


def is_sheet(folder):
    return os.path.isfile(os.path.join(folder, "sheet.json"))


# ------------------------------------------------------------------ the spec
def new_spec(title="Untitled sheet", tab="Sheet1", theme="default"):
    return {"meta": {"title": title, "subtitle": "", "author": "", "date": "", "theme": theme, "output": "sheet.html"},
            "tabs": [{"id": "t1", "name": tab, "cols": {}, "freeze": {"rows": 0, "cols": 0}, "cells": {}}]}


def load(folder):
    with open(os.path.join(folder, "sheet.json"), encoding="utf-8") as f:
        spec = json.load(f)
    ensure(spec)
    return spec


def save(folder, spec):
    ensure(spec)
    recalc(spec)
    p = os.path.join(folder, "sheet.json")
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)
    keep_owner(p)


def ensure(spec):
    """Fill in what is missing so every other function can rely on the shape."""
    spec.setdefault("meta", {}).setdefault("title", "Untitled sheet")
    spec["meta"].setdefault("output", "sheet.html")
    tabs = spec.setdefault("tabs", [])
    if not tabs:
        tabs.append({"name": "Sheet1"})
    used = set()
    for i, t in enumerate(tabs):
        t.setdefault("name", f"Sheet{i + 1}")
        t.setdefault("cols", {})
        t.setdefault("freeze", {"rows": 0, "cols": 0})
        t.setdefault("cells", {})
        if not t.get("id") or t["id"] in used:
            n = 1
            while f"t{n}" in used:
                n += 1
            t["id"] = f"t{n}"
        used.add(t["id"])
    return spec


def _tab(spec, name):
    for t in spec["tabs"]:
        if t["name"].lower() == str(name).lower() or t["id"] == name:
            return t
    raise SheetError(f"no tab named '{name}'. Tabs: {', '.join(t['name'] for t in spec['tabs'])}")


# ------------------------------------------------------------------ editing
def _clean_style(s):
    if not isinstance(s, dict):
        raise SheetError("a cell's style is an object such as {\"b\": true, \"bg\": \"#FFF2CC\"}")
    out = {}
    for k, v in s.items():
        if k not in STYLE_KEYS:
            raise SheetError(f"unknown style '{k}'. Styles: {', '.join(STYLE_KEYS)}")
        if k in ("b", "i"):
            if v:
                out[k] = True
        elif k == "al":
            if v not in ALIGN:
                raise SheetError("al is left, center or right")
            out[k] = v
        elif v:
            if not isinstance(v, str) or not HEX.match(v):
                raise SheetError(f"{k} is a colour like #FFF2CC")
            out[k] = v
    return out


def _cell_from(value, old=None):
    """What a caller gives for one cell -> the stored cell, or None to clear it.
    "=A1+1" is a formula; other text, numbers and true/false are values; None or "" clears; an object sets v/f/fmt/s together."""
    cell = dict(old or {})
    cell.pop("c", None)
    if isinstance(value, dict):
        for k in value:
            if k not in ("v", "f", "fmt", "s"):
                raise SheetError(f"unknown cell key '{k}' (use v, f, fmt, s)")
        if "f" in value and value["f"] not in (None, ""):
            cell.pop("v", None)
            f = str(value["f"])
            cell["f"] = f[1:] if f.startswith("=") else f
        elif "v" in value:
            cell.pop("f", None)
            v = value["v"]
            if v in (None, ""):
                cell.pop("v", None)
            elif isinstance(v, (int, float, bool, str)):
                cell["v"] = v
            else:
                raise SheetError("a cell value is a number, text or true/false")
        if "fmt" in value:
            if value["fmt"]:
                cell["fmt"] = str(value["fmt"])[:60]
            else:
                cell.pop("fmt", None)
        if "s" in value:
            st = _clean_style(value["s"] or {})
            if st:
                cell["s"] = st
            else:
                cell.pop("s", None)
    elif value is None or value == "":
        cell.pop("v", None)
        cell.pop("f", None)
    elif isinstance(value, str) and value.startswith("=") and len(value) > 1:
        cell.pop("v", None)
        cell["f"] = value[1:]
    elif isinstance(value, (int, float, bool, str)):
        cell.pop("f", None)
        cell["v"] = value
    else:
        raise SheetError("a cell value is a number, text or true/false")
    if "f" in cell:
        try:
            F.parse(cell["f"])
        except F.FormulaError as e:
            raise SheetError(f"formula '={cell['f']}': {e}")
    return cell if cell else None


def set_cells(spec, tab, cells):
    """cells: {"B3": 120, "B4": "=B3*2", "A1": {"v": "Total", "s": {"b": true}}}. Returns how many cells changed."""
    ensure(spec)
    t = _tab(spec, tab)
    if not isinstance(cells, dict) or not cells:
        raise SheetError("cells is an object of cell references to values, for example {\"A1\": \"Item\", \"B1\": 10}")
    n = 0
    for ref, value in cells.items():
        key = str(ref).upper().replace("$", "")
        if not F.parse_ref(key):
            raise SheetError(f"'{ref}' is not a cell. Cells run from A1 to {F.ref_name(F.MAX_ROWS, F.MAX_COLS)}")
        new = _cell_from(value, t["cells"].get(key))
        if new is None:
            if t["cells"].pop(key, None) is not None:
                n += 1
        else:
            t["cells"][key] = new
            n += 1
    return n


def set_range(spec, tab, start, rows):
    """Write a block of values from a start cell: rows is a list of lists. Handy for pasting a table."""
    p = F.parse_ref(str(start).upper())
    if not p:
        raise SheetError(f"'{start}' is not a cell")
    if not isinstance(rows, list) or not all(isinstance(r, list) for r in rows):
        raise SheetError("rows is a list of lists, one list per row")
    cells = {}
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            r, c = p[0] + i, p[1] + j
            if r > F.MAX_ROWS or c > F.MAX_COLS:
                raise SheetError(f"that block runs past {F.ref_name(F.MAX_ROWS, F.MAX_COLS)}")
            cells[F.ref_name(r, c)] = v
    return set_cells(spec, tab, cells) if cells else 0


def set_cols(spec, tab, widths):
    """widths: {"A": 220, "B": 90} in pixels."""
    t = _tab(spec, tab)
    for k, w in (widths or {}).items():
        col = str(k).upper()
        if not re.match(r"^[A-Z]{1,2}$", col) or not 1 <= F.col_number(col) <= F.MAX_COLS:
            raise SheetError(f"'{k}' is not a column")
        if not isinstance(w, (int, float)) or not 30 <= w <= 800:
            raise SheetError("a column width is 30 to 800 pixels")
        t["cols"][col] = {"w": int(w)}


def set_freeze(spec, tab, rows=0, cols=0):
    t = _tab(spec, tab)
    if not (isinstance(rows, int) and isinstance(cols, int) and 0 <= rows <= 20 and 0 <= cols <= 10):
        raise SheetError("freeze rows 0 to 20 and columns 0 to 10")
    t["freeze"] = {"rows": rows, "cols": cols}


def add_tab(spec, name, after=None):
    ensure(spec)
    if len(spec["tabs"]) >= MAX_TABS:
        raise SheetError(f"a sheet can have {MAX_TABS} tabs")
    if not NAME_OK.match(name or ""):
        raise SheetError("a tab name is 1 to 31 characters without [ ] : * ? / \\ or an apostrophe")
    if any(t["name"].lower() == name.lower() for t in spec["tabs"]):
        raise SheetError(f"there is already a tab called '{name}'")
    n = 1
    ids = {t["id"] for t in spec["tabs"]}
    while f"t{n}" in ids:
        n += 1
    tab = {"id": f"t{n}", "name": name, "cols": {}, "freeze": {"rows": 0, "cols": 0}, "cells": {}}
    pos = len(spec["tabs"])
    if after:
        pos = spec["tabs"].index(_tab(spec, after)) + 1
    spec["tabs"].insert(pos, tab)
    return tab


def remove_tab(spec, name):
    ensure(spec)
    t = _tab(spec, name)
    if len(spec["tabs"]) == 1:
        raise SheetError("a sheet needs at least one tab")
    spec["tabs"].remove(t)


# ------------------------------------------------------------------ recalculation
def book(spec):
    return F.Book(spec["tabs"])


def recalc(spec):
    """Compute every formula and store the result as "c". Returns the Book, with all values cached."""
    ensure(spec)
    b = book(spec)
    for t in spec["tabs"]:
        for ref, cell in t["cells"].items():
            if "f" in cell:
                v = b.value(t["name"], ref)
                if isinstance(v, F.Err):
                    cell["c"] = v.code
                else:
                    cell["c"] = v
            else:
                cell.pop("c", None)
    return b


def computed(spec, tab, ref):
    """The value of one cell after calculation."""
    b = book(spec)
    return b.value(_tab(spec, tab)["name"], ref.upper())


def read_range(spec, tab, rng):
    """Rows of the cells in a range such as 'A1:C5', as {"ref", "value" (computed), "text" (as shown), "f" (formula if any)}."""
    ensure(spec)
    t = _tab(spec, tab)
    a, _, z = str(rng).upper().partition(":")
    p1, p2 = F.parse_ref(a), F.parse_ref(z or a)
    if not p1 or not p2:
        raise SheetError(f"'{rng}' is not a range such as A1:C5")
    (r1, c1), (r2, c2) = (min(p1[0], p2[0]), min(p1[1], p2[1])), (max(p1[0], p2[0]), max(p1[1], p2[1]))
    if (r2 - r1 + 1) * (c2 - c1 + 1) > 2000:
        raise SheetError("read at most 2000 cells at a time")
    b = book(spec)
    rows = []
    for r in range(r1, r2 + 1):
        row = []
        for c in range(c1, c2 + 1):
            ref = F.ref_name(r, c)
            cell = t["cells"].get(ref) or {}
            v = b.value(t["name"], ref)
            item = {"ref": ref, "value": v.code if isinstance(v, F.Err) else v, "text": F.fmt_value(v, cell.get("fmt"))}
            if "f" in cell:
                item["f"] = "=" + cell["f"]
            row.append(item)
        rows.append(row)
    return rows


def used_range(tab):
    rs = [F.parse_ref(k) for k in tab["cells"]]
    rs = [p for p in rs if p]
    if not rs:
        return (0, 0)
    return (max(p[0] for p in rs), max(p[1] for p in rs))


# ------------------------------------------------------------------ checks and a summary
def check_spec(spec):
    """Problems in a sheet: {"errors": [...], "warnings": [...]} each {"where", "text"}."""
    ensure(spec)
    errors, warnings = [], []
    names = [t["name"].lower() for t in spec["tabs"]]
    if len(names) != len(set(names)):
        errors.append({"where": "tabs", "text": "two tabs have the same name"})
    b = book(spec)
    for t in spec["tabs"]:
        if not t["cells"]:
            warnings.append({"where": t["name"], "text": "this tab is empty"})
        for ref, cell in sorted(t["cells"].items(), key=lambda kv: (F.parse_ref(kv[0]) or (0, 0))):
            where = f"{t['name']}!{ref}"
            if not F.parse_ref(ref):
                errors.append({"where": where, "text": f"'{ref}' is not a valid cell reference"})
                continue
            if "f" in cell:
                try:
                    node = F.parse(cell["f"])
                except F.FormulaError as e:
                    errors.append({"where": where, "text": f"formula '={cell['f']}': {e}"})
                    continue
                for fn in sorted(F.unknown_functions(node)):
                    errors.append({"where": where, "text": f"unknown function {fn}"})
                v = b.value(t["name"], ref)
                if isinstance(v, F.Err) and not F.unknown_functions(node):
                    errors.append({"where": where, "text": f"'={cell['f']}' gives {v.code}"})
            elif isinstance(cell.get("v"), str) and re.match(r"^\s*[-+]?\d[\d,]*\.?\d*\s*%?$", cell["v"]):
                warnings.append({"where": where, "text": f"'{cell['v']}' is stored as text, so formulas will not add it up"})
    return {"errors": errors, "warnings": warnings}


def describe_spec(spec):
    ensure(spec)
    b = recalc(spec)
    tabs, formulas, values, errs = [], 0, 0, 0
    for t in spec["tabs"]:
        f = sum(1 for c in t["cells"].values() if "f" in c)
        formulas += f
        values += len(t["cells"]) - f
        errs += sum(1 for c in t["cells"].values() if isinstance(c.get("c"), str) and c["c"].startswith("#"))
        rows, cols = used_range(t)
        tabs.append({"name": t["name"], "rows": rows, "cols": cols, "cells": len(t["cells"]), "formulas": f})
    return {"title": spec["meta"].get("title"), "tabs": tabs, "cells": formulas + values, "formulas": formulas, "errors": errs}


# ------------------------------------------------------------------ files: scaffold, build, check, describe
def scaffold(name, title, items_root, layout="sheet-blank", theme="default"):
    folder = os.path.join(items_root, name)
    if os.path.exists(folder):
        raise FileExistsError(f"{name} already exists; pick another name")
    if layout not in LAYOUTS:
        raise SheetError(f"unknown sheet layout '{layout}'. Available: {', '.join(LAYOUTS)}")
    title = title or name.replace("-", " ").replace("_", " ").title()
    spec = LAYOUTS[layout](title)
    spec["meta"]["theme"] = theme
    os.makedirs(os.path.join(folder, "assets"))
    try:
        save(folder, spec)
        with open(os.path.join(folder, "comments.json"), "w") as f:
            f.write("[]")
        build(folder)
    except Exception:
        import shutil
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def create_from_spec(name, spec, items_root):
    """A new sheet folder from a ready spec (an import). Never overwrites."""
    folder = os.path.join(items_root, name)
    if os.path.exists(folder):
        raise FileExistsError(f"{name} already exists; pick another name")
    os.makedirs(os.path.join(folder, "assets"))
    try:
        save(folder, spec)
        with open(os.path.join(folder, "comments.json"), "w") as f:
            f.write("[]")
        build(folder)
    except Exception:
        import shutil
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def _blank(title):
    s = new_spec(title)
    set_cells(s, "Sheet1", {"A1": {"v": "Item", "s": {"b": True}}, "B1": {"v": "Amount", "s": {"b": True, "al": "right"}}})
    set_freeze(s, "Sheet1", rows=1)
    set_cols(s, "Sheet1", {"A": 240, "B": 120})
    return s


LAYOUTS = {"sheet-blank": _blank}


def format_range(spec, tab, rng, fmt=None, style=None, clear_style=False):
    """Apply a number format and/or style to every cell in a range (including empty ones), keeping their values."""
    ensure(spec)
    t = _tab(spec, tab)
    a, _, z = str(rng).upper().replace("$", "").partition(":")
    p1, p2 = F.parse_ref(a), F.parse_ref(z or a)
    if not p1 or not p2:
        raise SheetError(f"'{rng}' is not a range such as A1:C5")
    (r1, c1), (r2, c2) = (min(p1[0], p2[0]), min(p1[1], p2[1])), (max(p1[0], p2[0]), max(p1[1], p2[1]))
    if (r2 - r1 + 1) * (c2 - c1 + 1) > 5000:
        raise SheetError("format at most 5000 cells at a time")
    if fmt is None and style is None and not clear_style:
        raise SheetError("give a format (fmt) and/or a style")
    st = _clean_style(style) if style else None
    n = 0
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            ref = F.ref_name(r, c)
            cell = dict(t["cells"].get(ref) or {})
            if fmt is not None:
                if fmt:
                    cell["fmt"] = str(fmt)[:60]
                else:
                    cell.pop("fmt", None)
            if clear_style:
                cell.pop("s", None)
            if st:
                cell["s"] = {**cell.get("s", {}), **st}
            if cell:
                t["cells"][ref] = cell
                n += 1
            else:
                t["cells"].pop(ref, None)
    return n


def describe(folder):
    """What the library shows for a sheet. Rebuilds the page when it is out of date."""
    spec = load(folder)
    out = spec["meta"].get("output", "sheet.html")
    p, h = os.path.join(folder, "sheet.json"), os.path.join(folder, out)
    here = os.path.dirname(__file__)
    if not os.path.exists(h) or os.path.getmtime(h) < os.path.getmtime(p) or os.path.getmtime(h) < os.path.getmtime(os.path.join(here, "sheet.py")):
        build(folder)
        spec = load(folder)
    d = describe_spec(spec)
    chk = check_spec(spec)
    try:
        comments = json.load(open(os.path.join(folder, "comments.json"), encoding="utf-8"))
    except (OSError, ValueError):
        comments = []
    try:
        sources = json.load(open(os.path.join(folder, "sources.json"), encoding="utf-8"))
    except (OSError, ValueError):
        sources = None
    search = []
    b = book(spec)
    for i, t in enumerate(spec["tabs"], start=1):
        words = []
        for ref, cell in t["cells"].items():
            v = b.value(t["name"], ref)
            if isinstance(v, str) and not v.startswith("#"):
                words.append(v)
        search.append({"anchor": i, "label": t["name"], "text": " ".join(words)[:20000]})
    tabs = d["tabs"]
    return {"title": d["title"] or os.path.basename(folder),
            "summary": f"{len(tabs)} tab{'s' if len(tabs) != 1 else ''}, {d['cells']} cells" + (f", {d['formulas']} formulas" if d["formulas"] else ""),
            "search": search, "color": "#2E6B5A", "open": out, "thumb": None, "sources": sources, "modified": os.path.getmtime(p),
            "grid": _preview(spec),
            "stats": {"tabs": len(tabs), "cells": d["cells"], "formulas": d["formulas"], "open_comments": sum(1 for c in comments if c.get("status") != "done"),
                      "errors": len(chk["errors"]), "warnings": len(chk["warnings"])}}


def _preview(spec):
    """A small block of the first tab's top-left cells (as shown) for the library thumbnail: up to 7 rows x 5 columns."""
    t = spec["tabs"][0]
    b = book(spec)
    rows = []
    for r in range(1, 8):
        row = []
        for c in range(1, 6):
            ref = F.ref_name(r, c)
            cell = t["cells"].get(ref) or {}
            v = b.value(t["name"], ref)
            row.append({"t": F.fmt_value(v, cell.get("fmt"))[:14], "b": bool(cell.get("s", {}).get("b")), "n": F.is_num(v)})
        rows.append(row)
    return rows


def describe_summary(folder):
    spec = load(folder)
    d = describe_spec(spec)
    d["output"] = spec["meta"].get("output", "sheet.html")
    return d


def check(folder):
    return check_spec(load(folder))


def build(folder):
    """Recalculate, save, and write the read-only page (sheet.html). Returns (cells, output path)."""
    with LOCK:
        return commit(folder, load(folder))


def edit(folder, fn):
    """Change a sheet safely: load it, let fn(spec) change it, save, recalculate and rebuild the page. Returns fn's result."""
    with LOCK:
        spec = load(folder)
        result = fn(spec)
        commit(folder, spec)
        return result


def commit(folder, spec):
    """Save a spec, recalculate and write the page."""
    save(folder, spec)  # recalculates and stores "c"
    out = os.path.join(folder, spec["meta"].get("output", "sheet.html"))
    with open(out, "w", encoding="utf-8") as f:
        f.write(render_html(spec))
    keep_owner(out)
    return sum(len(t["cells"]) for t in spec["tabs"]), out


def render_html(spec):
    """A simple, correct read view. The interactive grid comes later; this keeps every sheet viewable."""
    b = recalc(spec)
    q = html.escape
    parts = []
    for t in spec["tabs"]:
        rows, cols = used_range(t)
        rows, cols = max(rows, 1), max(cols, 1)
        head = "<tr><th></th>" + "".join(f"<th>{F.col_letters(c)}</th>" for c in range(1, cols + 1)) + "</tr>"
        body = []
        for r in range(1, rows + 1):
            tds = [f"<th>{r}</th>"]
            for c in range(1, cols + 1):
                cell = t["cells"].get(F.ref_name(r, c)) or {}
                v = b.value(t["name"], F.ref_name(r, c))
                st = cell.get("s", {})
                css = []
                if st.get("b"):
                    css.append("font-weight:700")
                if st.get("i"):
                    css.append("font-style:italic")
                if st.get("bg"):
                    css.append("background:" + st["bg"])
                if st.get("color"):
                    css.append("color:" + st["color"])
                al = st.get("al") or ("right" if F.is_num(v) else "left")
                css.append("text-align:" + al)
                tds.append(f'<td style="{";".join(css)}">{q(F.fmt_value(v, cell.get("fmt")))}</td>')
            body.append("<tr>" + "".join(tds) + "</tr>")
        parts.append(f'<section><h2>{q(t["name"])}</h2><div class="g"><table>{head}{"".join(body)}</table></div></section>')
    title = q(spec["meta"].get("title", "Sheet"))
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>' + title + '</title><style>'
            'body{font:14px/1.4 system-ui,sans-serif;margin:24px;color:#0F2038}h1{font-size:22px}h2{font-size:16px;margin:24px 0 8px}'
            '.g{overflow:auto}table{border-collapse:collapse}td,th{border:1px solid #DCE2EA;padding:4px 10px;white-space:nowrap}'
            'th{background:#F5F7FA;color:#5B6B80;font-weight:600;font-size:12px}</style></head><body><h1>' + title + '</h1>' + "".join(parts) + '</body></html>')
