"""Sheets: a spreadsheet kept as sheet.json (the source of truth), with formulas, number formats and several tabs.

    sheets/<name>/sheet.json
      {"meta": {"title", "subtitle", "author", "date", "theme", "output": "sheet.html"},
       "tabs": [{"id": "t1", "name": "Budget", "cols": {"A": {"w": 220}}, "freeze": {"rows": 1, "cols": 0},
                 "filter": {"range": "A1:B9", "hide": {"A": ["Rent"]}},   (optional: rows showing these values are hidden from view)
                 "cells": {"A1": {"v": "Item", "s": {"b": true}},
                           "B2": {"f": "SUM(B3:B9)", "c": 120, "fmt": "#,##0"}}}]}

A cell has "v" (a number, text or true/false) or "f" (a formula without the "="), and "c", the last computed value of a formula,
kept so an exported .xlsx opens with the right numbers. Optional: "fmt" (a number format) and "s" (style: b, i, u, wrap, bd (sides: l r t b), al, bg, color).
Everything is recomputed whenever the sheet is saved, so "c" is never trusted on the way in.
"""
import html
import copy
import json
import os
import re
import threading

from . import formulas as F
from .security import keep_owner

MAX_TABS = 20
LOCK = threading.RLock()  # every read-modify-write of a sheet (agents, the browser) goes through this
STYLE_KEYS = ("b", "i", "u", "wrap", "bd", "al", "bg", "color")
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
    text = json.dumps(spec, indent=1, ensure_ascii=False)
    try:
        with open(p, encoding="utf-8") as f:
            if f.read() == text:
                return   # nothing changed: leave the file alone, so rebuilding a page never makes the sheet look edited
    except OSError:
        pass
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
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
        if k in ("b", "i", "u", "wrap"):
            if v:
                out[k] = True
        elif k == "bd":  # which sides carry a thin line: any of l r t b
            if v:
                if not isinstance(v, str) or not re.fullmatch(r"[lrtb]{1,4}", v):
                    raise SheetError("bd is the sides with a border, from l, r, t and b (for example \"lrtb\")")
                out[k] = "".join(c for c in "lrtb" if c in v)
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


def _axis_n(v, axis):
    """A row number or a column (letter or number) -> int."""
    if axis == "c" and isinstance(v, str) and v.strip().isalpha():
        return F.col_number(v.strip().upper())
    try:
        return int(v)
    except (TypeError, ValueError):
        raise SheetError("give a row number, or a column letter")


def shift_axis(spec, tab, axis, at, count):
    """Insert (count > 0) or delete (count < 0) rows ('r') or columns ('c') at `at` on a tab. Cells move, formulas everywhere follow them,
    references to deleted cells become #REF!, and column widths move with their columns."""
    ensure(spec)
    t = _tab(spec, tab)
    at = _axis_n(at, axis)
    limit = F.MAX_ROWS if axis == "r" else F.MAX_COLS
    if not 1 <= at <= limit:
        raise SheetError(f"{'row' if axis == 'r' else 'column'} {at} is outside the sheet")
    if count == 0 or abs(count) > 100:
        raise SheetError("insert or delete 1 to 100 at a time")
    if count > 0:
        top = max([(F.parse_ref(r) or (0, 0))[0 if axis == "r" else 1] for r in t["cells"]] or [0])
        if top + count > limit:
            raise SheetError(f"that would push cells past the end of the sheet ({limit} {'rows' if axis == 'r' else 'columns'})")
    moved = {}
    for ref, cell in t["cells"].items():
        r, c = F.parse_ref(ref)
        n = F.shift_point(r if axis == "r" else c, at, count)
        if n is None:
            continue
        moved[F.ref_name(n, c) if axis == "r" else F.ref_name(r, n)] = cell
    t["cells"] = moved
    _shift_filter(t, axis, at, count)
    if axis == "c":
        t["cols"] = {F.col_letters(F.shift_point(F.col_number(k), at, count)): v for k, v in t["cols"].items() if F.shift_point(F.col_number(k), at, count) is not None}
    for other in spec["tabs"]:
        for cell in other["cells"].values():
            if cell.get("f"):
                cell["f"] = F.shift_formula(cell["f"], other["name"], t["name"], axis, at, count)


def _box(rng):
    """'A1:C5' -> (r1, c1, r2, c2), in order."""
    a, _, z = str(rng).upper().replace("$", "").partition(":")
    p1, p2 = F.parse_ref(a), F.parse_ref(z or a)
    if not p1 or not p2:
        raise SheetError(f"'{rng}' is not a range such as A1:C5")
    return min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])


def sort_range(spec, tab, rng, by=None, desc=False, header=False):
    """Sort the rows of a range by one column (by: a column letter inside the range, default the first). Formulas are sorted by their result and
    keep pointing at their own row; a list with formulas that use its other rows (a running total) is refused."""
    ensure(spec)
    t = _tab(spec, tab)
    r1, c1, r2, c2 = _box(rng)
    if header:
        r1 += 1
    if r2 <= r1:
        raise SheetError("there is nothing to sort: select two or more rows")
    key = F.col_number(str(by).upper()) if by else c1
    if not c1 <= key <= c2:
        raise SheetError("sort by a column inside the selected range")
    b = book(spec)
    filled, blanks = [], []
    for r in range(r1, r2 + 1):
        v = b.value(t["name"], F.ref_name(r, key))
        if v is None or v == "" or isinstance(v, F.Err):
            blanks.append(r)
        else:
            filled.append(((0, v, "") if F.is_num(v) else (1, 0, str(v).lower()), r))
    filled.sort(key=lambda x: x[0], reverse=bool(desc))
    order = [r for _, r in filled] + blanks
    new = {}
    for to, r in enumerate(order, r1):
        for c in range(c1, c2 + 1):
            cell = t["cells"].get(F.ref_name(r, c))
            if cell and cell.get("f"):
                try:
                    cell = dict(cell, f=F.move_with_row(cell["f"], t["name"], r, to, (r1, c1, r2, c2)))
                except F.FormulaError as e:
                    raise SheetError(f"{F.ref_name(r, c)} cannot be sorted: {e}. Select only the rows of the list, without totals, or turn it into plain values")
            new[F.ref_name(to, c)] = cell
    for ref, cell in new.items():
        if cell:
            t["cells"][ref] = cell
        else:
            t["cells"].pop(ref, None)


# ------------------------------------------------------------------ filter: {"range": "A1:D20", "hide": {"B": ["Paid"]}}; the first row is the header
def set_filter(spec, tab, rng=None, hide=None):
    """Put a filter on a tab, or take it off (no range). hide lists, per column letter, the shown values whose rows are hidden ("" for blank cells).
    Rows are only hidden from view: formulas still count them, and nothing is deleted."""
    ensure(spec)
    t = _tab(spec, tab)
    if not rng:
        t.pop("filter", None)
        return
    r1, c1, r2, c2 = _box(rng)
    if r2 <= r1:
        raise SheetError("a filter needs a header row and at least one row under it")
    if hide is not None and not isinstance(hide, dict):
        raise SheetError("hide is an object of column letters to lists of values, for example {\"B\": [\"Paid\"]}")
    out = {}
    for col, vals in (hide or {}).items():
        k = str(col).upper()
        if not re.match(r"^[A-Z]{1,2}$", k) or not c1 <= F.col_number(k) <= c2:
            raise SheetError(f"'{col}' is not a column of the filter's range")
        if not isinstance(vals, list) or len(vals) > F.MAX_ROWS or not all(isinstance(v, (str, int, float)) for v in vals):
            raise SheetError("the values to hide are a list of texts, as the cells show them")
        if vals:
            out[k] = sorted({str(v) for v in vals})
    t["filter"] = {"range": f"{F.ref_name(r1, c1)}:{F.ref_name(r2, c2)}", "hide": out}


def hidden_rows(b, t):
    """The rows a tab's filter hides, as a set of row numbers."""
    f = t.get("filter")
    if not f or not f.get("hide"):
        return set()
    r1, _, r2, _ = _box(f["range"])
    out = set()
    for col, vals in f["hide"].items():
        vals = set(vals)
        for r in range(r1 + 1, r2 + 1):
            ref = f"{col}{r}"
            if F.fmt_value(b.value(t["name"], ref), (t["cells"].get(ref) or {}).get("fmt")) in vals:
                out.add(r)
    return out


def _shift_filter(t, axis, at, count):
    f = t.get("filter")
    if not f:
        return
    r1, c1, r2, c2 = _box(f["range"])
    if axis == "r" and F.shift_point(r1, at, count) is None:   # the header row was deleted
        t.pop("filter")
        return
    span = F._shift_span(*((r1, r2) if axis == "r" else (c1, c2)), at, count)
    if span is None or (axis == "r" and span[0] == span[1]):
        t.pop("filter")
        return
    if axis == "r":
        r1, r2 = span
    else:
        c1, c2 = span
        move = {k: F.shift_point(F.col_number(k), at, count) for k in f["hide"]}
        f["hide"] = {F.col_letters(n): f["hide"][k] for k, n in move.items() if n is not None}
    f["range"] = f"{F.ref_name(r1, c1)}:{F.ref_name(r2, c2)}"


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

from . import sheetlayouts as _L  # noqa: E402  (venture layouts; they use this module)
LAYOUTS["sheet-cap-table"] = _L.cap_table
LAYOUTS["sheet-returns"] = _L.returns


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
    if not os.path.exists(h) or os.path.getmtime(h) < os.path.getmtime(p) or any(os.path.getmtime(h) < os.path.getmtime(os.path.join(here, f)) for f in ("sheet.py", "engine/sheet.js", "engine/sheet.css", "engine/pill.js")):
        m0 = os.path.getmtime(p)
        build(folder)
        try:
            os.utime(p, (m0, m0))   # a rebuild to catch up with newer code is not an edit: keep the time the sheet was last changed
        except OSError:
            pass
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


# ------------------------------------------------------------------ the browser's view of a sheet
def cell_view(b, tab, ref, cell):
    """One cell as the page needs it: t shown text, v typed value (plain cells), f formula, m format, s style, n number, e error."""
    v = b.value(tab["name"], ref)
    out = {"t": F.fmt_value(v, cell.get("fmt"))}
    if "f" in cell:
        out["f"] = cell["f"]
    elif "v" in cell:
        out["v"] = cell["v"]
    if cell.get("fmt"):
        out["m"] = cell["fmt"]
    if cell.get("s"):
        out["s"] = cell["s"]
    if isinstance(v, F.Err):
        out["e"] = 1
    elif F.is_num(v):
        out["n"] = 1
        if "f" in cell:
            out["x"] = v   # the page adds up a selection from the real number, not from the rounded text it shows
    return out


def tab_meta(t):
    rows, cols = used_range(t)
    return {"id": t["id"], "name": t["name"], "cols": {k: v["w"] for k, v in t["cols"].items()}, "freeze": t["freeze"], "filter": t.get("filter"), "rows": rows, "ncols": cols}


def tab_view(b, t):
    m = tab_meta(t)
    m["cells"] = {ref: cell_view(b, t, ref, cell) for ref, cell in t["cells"].items()}
    return m


def view(spec):
    """Everything the page shows, with every formula calculated."""
    ensure(spec)
    b = book(spec)
    return {"title": spec["meta"].get("title", ""), "tabs": [tab_view(b, t) for t in spec["tabs"]], "fns": F.function_list()}


def _snapshot(spec):
    b = book(spec)
    return {t["name"]: {ref: cell_view(b, t, ref, cell) for ref, cell in t["cells"].items()} for t in spec["tabs"]}


def rename_tab(spec, name, new):
    """Rename a tab and rewrite every formula that refers to it."""
    ensure(spec)
    t = _tab(spec, name)
    if not NAME_OK.match(new or ""):
        raise SheetError("a tab name is 1 to 31 characters without [ ] : * ? / \\ or an apostrophe")
    if any(x is not t and x["name"].lower() == new.lower() for x in spec["tabs"]):
        raise SheetError(f"there is already a tab called '{new}'")
    old = t["name"]
    quoted = new if re.match(r"^[A-Za-z_][A-Za-z0-9_.]*$", new) else "'" + new + "'"

    def one(m):
        raw = m.group(1)
        nm = raw[1:-1].replace("''", "'") if raw.startswith("'") else raw
        return quoted + "!" if nm.lower() == old.lower() else m.group(0)
    for tab in spec["tabs"]:
        for cell in tab["cells"].values():
            if "f" in cell:
                parts = re.split(r'("(?:[^"]|"")*")', cell["f"])
                for i in range(0, len(parts), 2):
                    parts[i] = re.sub(r"(?<![A-Za-z0-9_.'])('(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)!", one, parts[i])
                cell["f"] = "".join(parts)
    t["name"] = new


MAX_OPS = 50


def apply_ops(folder, ops):
    """The browser's edits: a list of {op, ...}. Returns what changed so the page can update without reloading.
      cells {tab, cells}   format {tab, range, fmt, style, clear_style}   cols {tab, widths}   freeze {tab, rows, cols}
      add_tab {name, after}   remove_tab {name}   rename_tab {name, to}
      insert_rows / delete_rows / insert_cols / delete_cols {tab, at, count}   (formulas follow; deleted cells become #REF!)
      sort {tab, range, by, desc, header}   filter {tab, range, hide}   (no range takes it off)   set_tabs {tabs}   (Undo: put every tab back)
    Nothing is saved unless every op is valid."""
    if not isinstance(ops, list) or not ops:
        raise SheetError("ops is a list of operations")
    if len(ops) > MAX_OPS:
        raise SheetError(f"at most {MAX_OPS} operations at a time")
    with LOCK:
        spec = load(folder)
        before = _snapshot(spec)
        full = False
        prev = None
        touched = {}
        for o in ops:
            if not isinstance(o, dict):
                raise SheetError("each operation is an object")
            kind = o.get("op")
            if kind == "cells":
                n = o.get("cells")
                if isinstance(n, dict) and len(n) > 5000:
                    raise SheetError("at most 5000 cells at a time")
                set_cells(spec, o.get("tab"), n)
                touched.setdefault(_tab(spec, o["tab"])["name"], set()).update(str(k).upper().replace("$", "") for k in n)
            elif kind == "format":
                format_range(spec, o.get("tab"), o.get("range"), o.get("fmt"), o.get("style"), bool(o.get("clear_style")))
                a, _, z = str(o["range"]).upper().replace("$", "").partition(":")
                p1, p2 = F.parse_ref(a), F.parse_ref(z or a)
                tn = _tab(spec, o["tab"])["name"]
                for r in range(min(p1[0], p2[0]), max(p1[0], p2[0]) + 1):
                    for c in range(min(p1[1], p2[1]), max(p1[1], p2[1]) + 1):
                        touched.setdefault(tn, set()).add(F.ref_name(r, c))
            elif kind == "cols":
                set_cols(spec, o.get("tab"), o.get("widths"))
            elif kind == "freeze":
                set_freeze(spec, o.get("tab"), o.get("rows", 0), o.get("cols", 0))
            elif kind == "filter":
                set_filter(spec, o.get("tab"), o.get("range"), o.get("hide"))
            elif kind in ("insert_rows", "delete_rows", "insert_cols", "delete_cols"):
                if prev is None:
                    prev = {"tabs": copy.deepcopy(spec["tabs"])}
                n = int(o.get("count", 1))
                shift_axis(spec, o.get("tab"), "r" if kind.endswith("rows") else "c", o.get("at"), n if kind.startswith("insert") else -n)
                full = True
            elif kind == "sort":
                if prev is None:
                    prev = {"tabs": copy.deepcopy(spec["tabs"])}
                sort_range(spec, o.get("tab"), o.get("range"), o.get("by"), bool(o.get("desc")), bool(o.get("header")))
                full = True
            elif kind == "set_tabs":  # put every tab back as it was (the editor's Undo for rows, columns and sorting)
                tabs = o.get("tabs")
                if not isinstance(tabs, list) or not tabs:
                    raise SheetError("tabs must be a non-empty list")
                spec["tabs"] = copy.deepcopy(tabs)
                ensure(spec)
                full = True
            elif kind == "add_tab":
                add_tab(spec, o.get("name"), o.get("after"))
            elif kind == "remove_tab":
                remove_tab(spec, o.get("name"))
                full = True
            elif kind == "rename_tab":
                rename_tab(spec, o.get("name"), o.get("to"))
                full = True
            else:
                raise SheetError(f"unknown operation '{kind}'")
        commit(folder, spec)
        out = {"tabs": [tab_meta(t) for t in spec["tabs"]]}
        if full:
            out["views"] = view(spec)["tabs"]
            if prev is not None:
                out["prev"] = prev
            return out
        after = _snapshot(spec)
        changes = {}
        for tn, cells in after.items():
            old = before.get(tn)
            if old is None:
                changes[tn] = cells  # a new tab
                continue
            ch = {}
            for ref, cv in cells.items():
                if old.get(ref) != cv:
                    ch[ref] = cv
            for ref in old:
                if ref not in cells:
                    ch[ref] = None
            if ch:
                changes[tn] = ch
        out["changes"] = changes
        return out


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
    """The sheet page: a grid that can be viewed, and edited by people with the editor role. Data is embedded so it opens instantly."""
    here = os.path.dirname(os.path.abspath(__file__))
    rd = lambda f: open(os.path.join(here, "engine", f), encoding="utf-8").read()
    css = rd("style.css").replace("/*{{THEME_ROOT}}*/", "") + rd("sheet.css")
    js = rd("pill.js") + rd("sheet.js")
    data = json.dumps(view(spec), ensure_ascii=False).replace("</", "<\\/")
    title = html.escape(str(spec["meta"].get("title", "Sheet")), quote=True)
    icon = ""
    try:
        import base64
        icon = '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,' + base64.b64encode(open(os.path.join(here, "engine", "logo.svg"), "rb").read()).decode() + '">'
    except OSError:
        pass
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'{icon}<title>{title}</title><style>{css}</style></head><body class="sheetpage mode-present">'
            '<div class="shhd"><h1></h1><span class="st"></span></div>'
            '<div class="fbar"><input id="nb" readonly><i>fx</i><input id="fx" autocomplete="off" spellcheck="false"></div>'
            '<div id="gr" tabindex="0"><div id="gw"></div><input id="ed" autocomplete="off" spellcheck="false"></div>'
            '<div class="tabs"></div><div id="stats" aria-live="polite"></div><div id="toast"></div>'
            f'<script>const SHEETDATA={data};{js}</script></body></html>')
