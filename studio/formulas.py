"""A small, safe spreadsheet formula engine (no eval, standard library only).

    book = Book(tabs)            tabs: [{"name": "Sheet1", "cells": {"A1": {"v": 3}, "B1": {"f": "A1*2"}}}, ...]
    book.value("Sheet1", "B1")   -> 6

Values are int/float, str, bool, None (empty) or Err ("#DIV/0!" ...). A formula is stored without the leading "=".
Supports + - * / ^ & % comparisons, A1 / $A$1 / Tab!A1 / 'My Tab'!A1:B3 references, and the functions in FUNCS.
Circular references give #CIRC!. Nothing here can run code, read files or reach the network.
"""
import datetime
import math
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN, ROUND_UP

MAX_ROWS = 5000
MAX_COLS = 52  # A..AZ
MAX_DEPTH = 400
_BASE = datetime.date(1899, 12, 30)


class Err:
    __slots__ = ("code",)

    def __init__(self, code):
        self.code = code

    def __repr__(self):
        return self.code

    def __eq__(self, o):
        return isinstance(o, Err) and o.code == self.code

    def __hash__(self):
        return hash(self.code)


DIV0, REF, NAME, VALUE, NA, NUM, CIRC = (Err(c) for c in ("#DIV/0!", "#REF!", "#NAME?", "#VALUE!", "#N/A", "#NUM!", "#CIRC!"))


class _E(Exception):
    def __init__(self, err):
        self.err = err


# ------------------------------------------------------------------ references
def col_letters(n):
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def col_number(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


_REF1 = re.compile(r"^\$?([A-Za-z]{1,3})\$?(\d{1,5})$")


def parse_ref(ref):
    """'B3' -> (3, 2) as (row, col), or None when it is not a valid cell in range."""
    m = _REF1.match(ref or "")
    if not m:
        return None
    r, c = int(m.group(2)), col_number(m.group(1))
    return (r, c) if 1 <= r <= MAX_ROWS and 1 <= c <= MAX_COLS else None


def ref_name(r, c):
    return f"{col_letters(c)}{r}"


# ------------------------------------------------------------------ tokenizer
_TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<str>"(?:[^"]|"")*")
  | (?P<ref>(?:(?:'(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)!)?\$?[A-Za-z]{1,3}\$?\d+(?::\$?[A-Za-z]{1,3}\$?\d+)?(?![A-Za-z0-9_(]))
  | (?P<id>[A-Za-z_][A-Za-z0-9_.]*)
  | (?P<op><>|<=|>=|[-+*/^&=<>%(),])
""", re.X)


class FormulaError(Exception):
    pass


def tokenize(text):
    out, i = [], 0
    while i < len(text):
        m = _TOKEN.match(text, i)
        if not m:
            raise FormulaError(f"unexpected '{text[i]}'")
        i = m.end()
        k = m.lastgroup
        if k == "ws":
            continue
        out.append((k, m.group(k)))
    return out


# ------------------------------------------------------------------ moving references when rows or columns are inserted or deleted
_REFPART = re.compile(r"^(?:(?P<tab>'(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)!)?(?P<c1>\$?[A-Za-z]{1,3})(?P<r1>\$?\d+)(?::(?P<c2>\$?[A-Za-z]{1,3})(?P<r2>\$?\d+))?$")


def shift_point(n, at, delta):
    """Where row (or column) number n goes when rows are inserted at `at` (delta > 0) or -delta rows starting at `at` are deleted. None = it was deleted."""
    if delta > 0:
        return n + delta if n >= at else n
    d = -delta
    if n >= at + d:
        return n + delta
    return None if n >= at else n


def _shift_span(lo, hi, at, delta):
    """A range's two ends along the shifted axis -> (lo, hi) or None when the whole range was deleted."""
    if delta > 0:
        return (lo + delta if lo >= at else lo), (hi + delta if hi >= at else hi)
    d = -delta
    nlo = lo if lo < at else (at if lo < at + d else lo - d)
    nhi = hi if hi < at else (at - 1 if hi < at + d else hi - d)
    return None if nlo > nhi else (nlo, nhi)


def shift_formula(formula, here_tab, target_tab, axis, at, delta):
    """Rewrite the references in a formula (stored without '=') after rows ('r') or columns ('c') were inserted (delta > 0) or deleted (delta < 0)
    on target_tab. References to deleted cells become #REF!. Strings and everything else are left exactly as they were."""
    out, i = [], 0
    while i < len(formula):
        m = _TOKEN.match(formula, i)
        if not m:
            out.append(formula[i:])
            break
        tok, k = m.group(0), m.lastgroup
        i = m.end()
        if k != "ref":
            out.append(tok)
            continue
        p = _REFPART.match(tok)
        if not p:
            out.append(tok)
            continue
        tab = p.group("tab")
        name = (tab[1:-1].replace("''", "'") if tab and tab.startswith("'") else tab) or here_tab
        if str(name).lower() != str(target_tab).lower():
            out.append(tok)
            continue
        c1, r1, c2, r2 = p.group("c1"), p.group("r1"), p.group("c2"), p.group("r2")

        def parts(c, r):
            return (c.lstrip("$"), c.startswith("$"), int(r.lstrip("$")), r.startswith("$"))
        a = parts(c1, r1)
        b = parts(c2, r2) if c2 else a
        pa, pb = (a[2], b[2]) if axis == "r" else (col_number(a[0]), col_number(b[0]))
        lo, hi = min(pa, pb), max(pa, pb)
        span = _shift_span(lo, hi, at, delta)
        if span is None or (not c2 and shift_point(pa, at, delta) is None):
            out.append("#REF!")
            continue
        if not c2:
            span = (shift_point(pa, at, delta),) * 2
        na = span[0] if pa <= pb else span[1]
        nb = span[1] if pa <= pb else span[0]

        def build(src, n):
            col, cabs, row, rabs = src
            if axis == "r":
                row = n
            else:
                col = col_letters(n)
            return f"{'$' if cabs else ''}{col}{'$' if rabs else ''}{row}"
        text = build(a, na) + ((":" + build(b, nb)) if c2 else "")
        out.append((tab + "!" if tab else "") + text)
    return "".join(out)


def move_with_row(formula, here_tab, row, new_row, box):
    """Rewrite a formula whose row is being sorted from `row` to `new_row`. box is (r1, c1, r2, c2), the cells that move.
    References to its own row follow it; references to cells that stay put, and ranges over every sorted row, are left alone.
    Anything else (a running total, a part of the list) has no right answer after a sort, so it raises FormulaError."""
    r1, c1, r2, c2 = box
    out, i = [], 0
    while i < len(formula):
        m = _TOKEN.match(formula, i)
        if not m:
            out.append(formula[i:])
            break
        tok, i = m.group(0), m.end()
        p = _REFPART.match(tok) if m.lastgroup == "ref" else None
        tab = p.group("tab") if p else None
        name = (tab[1:-1].replace("''", "'") if tab and tab.startswith("'") else tab) or here_tab
        if not p or str(name).lower() != str(here_tab).lower():
            out.append(tok)
            continue
        rows = [int(x.lstrip("$")) for x in (p.group("r1"), p.group("r2")) if x]
        cols = [col_number(x.lstrip("$")) for x in (p.group("c1"), p.group("c2")) if x]
        lo, hi, left, right = min(rows), max(rows), min(cols), max(cols)
        if hi < r1 or lo > r2 or right < c1 or left > c2 or (lo <= r1 and hi >= r2):
            out.append(tok)
        elif lo == hi == row and left >= c1 and right <= c2:
            at = tok.rindex("!") + 1 if tab else 0
            out.append(tok[:at] + re.sub(r"(?<=[A-Za-z$])\d+(?=:|$)", str(new_row), tok[at:]))
        else:
            raise FormulaError(f"'={formula}' uses other cells of the list")
    return "".join(out)


# ------------------------------------------------------------------ parser (precedence: compare < & < + - < * / < ^ < unary < %)
class _Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def eat(self, val=None):
        tok = self.peek()
        if tok[0] is None or (val is not None and tok[1] != val):
            raise FormulaError(f"expected '{val}'" if val else "formula ends too soon")
        self.i += 1
        return tok

    def parse(self):
        n = self.compare()
        if self.i != len(self.t):
            raise FormulaError(f"unexpected '{self.t[self.i][1]}'")
        return n

    def compare(self):
        n = self.concat()
        while self.peek()[1] in ("=", "<>", "<", ">", "<=", ">=") and self.peek()[0] == "op":
            op = self.eat()[1]
            n = ("bin", op, n, self.concat())
        return n

    def concat(self):
        n = self.add()
        while self.peek() == ("op", "&"):
            self.eat()
            n = ("bin", "&", n, self.add())
        return n

    def add(self):
        n = self.mul()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.eat()[1]
            n = ("bin", op, n, self.mul())
        return n

    def mul(self):
        n = self.power()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/"):
            op = self.eat()[1]
            n = ("bin", op, n, self.power())
        return n

    def power(self):
        n = self.unary()
        while self.peek() == ("op", "^"):
            self.eat()
            n = ("bin", "^", n, self.unary())
        return n

    def unary(self):
        if self.peek()[0] == "op" and self.peek()[1] in ("-", "+"):
            op = self.eat()[1]
            x = self.unary()
            return ("neg", x) if op == "-" else x
        return self.percent()

    def percent(self):
        n = self.primary()
        while self.peek() == ("op", "%"):
            self.eat()
            n = ("pct", n)
        return n

    def primary(self):
        k, v = self.peek()
        if k == "num":
            self.eat()
            return ("num", float(v) if any(c in v for c in ".eE") else int(v))
        if k == "str":
            self.eat()
            return ("str", v[1:-1].replace('""', '"'))
        if k == "ref":
            self.eat()
            return _ref_node(v)
        if k == "id":
            self.eat()
            if self.peek() == ("op", "("):
                self.eat()
                args = []
                if self.peek() != ("op", ")"):
                    while True:
                        args.append(self.compare())
                        if self.peek() == ("op", ","):
                            self.eat()
                            continue
                        break
                self.eat(")")
                return ("call", v.upper(), args)
            if v.upper() in ("TRUE", "FALSE"):
                return ("bool", v.upper() == "TRUE")
            raise FormulaError(f"unknown name '{v}'")
        if (k, v) == ("op", "("):
            self.eat()
            n = self.compare()
            self.eat(")")
            return n
        raise FormulaError("formula ends too soon" if k is None else f"unexpected '{v}'")


def _ref_node(text):
    tab = None
    if "!" in text:
        tab, text = text.rsplit("!", 1)
        tab = tab[1:-1].replace("''", "'") if tab.startswith("'") else tab
    a, _, b = text.partition(":")
    p1 = parse_ref(a)
    p2 = parse_ref(b) if b else p1
    if not p1 or not p2:
        return ("err", REF)
    (r1, c1), (r2, c2) = p1, p2
    return ("ref", tab, min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2), bool(b))


def parse(formula):
    f = formula[1:] if formula.startswith("=") else formula
    return _Parser(tokenize(f)).parse()


def unknown_functions(node, found=None):
    """Names of functions in a parsed formula that the engine does not have."""
    found = set() if found is None else found
    if node[0] == "call":
        if node[1] not in FUNCS and node[1] not in LAZY:
            found.add(node[1])
        for a in node[2]:
            unknown_functions(a, found)
    elif node[0] in ("bin",):
        unknown_functions(node[2], found)
        unknown_functions(node[3], found)
    elif node[0] in ("neg", "pct"):
        unknown_functions(node[1], found)
    return found


# ------------------------------------------------------------------ values and coercion
def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def to_num(v):
    if isinstance(v, Err):
        raise _E(v)
    if v is None:
        return 0
    if isinstance(v, bool):
        return 1 if v else 0
    if is_num(v):
        return v
    s = str(v).strip()
    try:
        return float(s) if re.match(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$", s) else (float(s[:-1]) / 100 if re.match(r"^[-+]?\d+\.?\d*%$", s) else _bad())
    except ValueError:
        raise _E(VALUE)


def _bad():
    raise _E(VALUE)


def to_str(v):
    if isinstance(v, Err):
        raise _E(v)
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if is_num(v):
        return fmt_general(v)
    return str(v)


def to_bool(v):
    if isinstance(v, Err):
        raise _E(v)
    if v is None:
        return False
    if isinstance(v, bool):
        return v
    if is_num(v):
        return v != 0
    s = str(v).strip().upper()
    if s in ("TRUE", "FALSE"):
        return s == "TRUE"
    raise _E(VALUE)


def norm(v):
    """Make a number tidy: 3.0 -> 3, and guard against nan/inf."""
    if isinstance(v, int) and not isinstance(v, bool) and abs(v) > 10 ** 15:
        try:
            v = float(v)
        except OverflowError:
            return NUM
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return NUM
        if v.is_integer() and abs(v) < 1e15:
            return int(v)
        return float("%.15g" % v)
    return v


def fmt_general(v):
    if isinstance(v, int):
        return str(v)
    s = "%.10g" % v
    return s


# ------------------------------------------------------------------ ranges
class Rng:
    def __init__(self, book, tab, r1, c1, r2, c2):
        self.book, self.tab, self.r1, self.c1, self.r2, self.c2 = book, tab, r1, c1, r2, c2

    @property
    def nrows(self):
        return self.r2 - self.r1 + 1

    @property
    def ncols(self):
        return self.c2 - self.c1 + 1

    def at(self, i, j):  # 0-based inside the range
        return self.book.get(self.tab, self.r1 + i, self.c1 + j)

    def values(self):
        # only the cells that exist, row-major, so a whole-column range stays cheap
        for r in range(self.r1, self.r2 + 1):
            for c in range(self.c1, self.c2 + 1):
                yield self.book.get(self.tab, r, c)

    def column(self, j):
        return [self.at(i, j) for i in range(self.nrows)]


def _flat(args):
    for a in args:
        if isinstance(a, Rng):
            for v in a.values():
                yield v, True
        else:
            yield a, False


def _numbers(args):
    out = []
    for v, rng in _flat(args):
        if isinstance(v, Err):
            raise _E(v)
        if rng:
            if is_num(v):
                out.append(v)
        elif v is not None:
            out.append(to_num(v))
    return out


def _scalar(v):
    if isinstance(v, Rng):
        if v.nrows == 1 and v.ncols == 1:
            return v.at(0, 0)
        raise _E(VALUE)
    return v


# ------------------------------------------------------------------ number formats
def fmt_value(v, fmt="General"):
    """The text a cell shows for a value and a number format."""
    if v is None:
        return ""
    if isinstance(v, Err):
        return v.code
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if not is_num(v):
        return str(v)
    f = (fmt or "General").strip()
    if f.lower() == "general":
        return fmt_general(v)
    f = re.sub(r"\[(?:black|blue|cyan|green|magenta|red|white|yellow|color ?\d+)\]", "", f, flags=re.I)
    if ";" in f:   # positive;negative;zero, as in #,##0;(#,##0)
        parts = f.split(";")
        if v < 0 and parts[1].strip():
            v, f = -v, parts[1]
        else:
            f = parts[2] if v == 0 and len(parts) > 2 and parts[2].strip() else parts[0]
        f = re.sub(r"_.|\*.", "", f).strip()
        if f and not re.search(r"[#0ymd]", re.sub(r'"[^"]*"', "", f), re.I):
            return f.replace('"', "").replace("\\", "")   # a section that is only text, such as "-"
    low = re.sub(r'"[^"]*"', "", f).lower()
    if re.search(r"y|d|(?<![0#])m", low) and not re.search(r"[#0]", low):
        try:
            d = _BASE + datetime.timedelta(days=int(v))
        except (OverflowError, ValueError):
            return "#NUM!"
        out = re.sub(r"yyyy", "%Y", low)
        out = re.sub(r"yy", "%y", out)
        out = re.sub(r"mmmm", "%B", out)
        out = re.sub(r"mmm", "%b", out)
        out = re.sub(r"mm", "%m", out)
        out = re.sub(r"dddd", "%A", out)
        out = re.sub(r"dd", "%d", out)
        out = re.sub(r"(?<!%)\bd\b", str(d.day), out)
        out = re.sub(r"(?<!%)\bm\b", str(d.month), out)
        return d.strftime(out)
    m = re.match(r'^(.*?)([#0,]*[#0][#0,]*)(\.0+|\.#+)?(%?)(.*)$', f)
    if not m or not m.group(2):
        return fmt_general(v)
    pre, body, dec, pct, post = m.groups()
    pre, post = pre.replace('"', "").replace("\\", ""), post.replace('"', "").replace("\\", "")
    places = len(dec) - 1 if dec else 0
    x = v * 100 if pct else v
    q = Decimal(repr(abs(x))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    s = f"{q:,.{places}f}" if "," in body else f"{q:.{places}f}"
    if dec and dec.startswith(".#"):
        s = s.rstrip("0").rstrip(".")
    neg = "-" if x < 0 and q != 0 else ""
    return f"{neg}{pre}{s}{pct}{post}"


# ------------------------------------------------------------------ the book
class Book:
    def __init__(self, tabs, today=None):
        self.tabs = {}
        for t in tabs:
            self.tabs[t["name"].lower()] = t
        self.names = [t["name"] for t in tabs]
        self.cache, self.stack, self.parsed = {}, set(), {}
        self.today = today or datetime.date.today()

    def tab(self, name, here):
        if name is None:
            return here
        k = name.lower()
        return k if k in self.tabs else None

    def cell(self, tabl, r, c):
        return self.tabs[tabl].get("cells", {}).get(ref_name(r, c))

    def get(self, tabl, r, c):
        if not (1 <= r <= MAX_ROWS and 1 <= c <= MAX_COLS):
            return REF
        key = (tabl, r, c)
        if key in self.cache:
            return self.cache[key]
        cell = self.cell(tabl, r, c)
        if not cell:
            return None
        if "f" not in cell:
            return cell.get("v")
        if key in self.stack:
            return CIRC
        if len(self.stack) > MAX_DEPTH:
            return REF
        self.stack.add(key)
        try:
            val = self.run(cell["f"], tabl)
        finally:
            self.stack.discard(key)
        self.cache[key] = val
        return val

    def run(self, formula, tabl):
        try:
            node = self.parsed.get(formula)
            if node is None:
                node = self.parsed[formula] = parse(formula)
            v = self.ev(node, tabl)
            if isinstance(v, Rng):
                v = _scalar(v)
            return norm(v)
        except FormulaError:
            return NAME
        except _E as e:
            return e.err
        except RecursionError:
            return REF

    def value(self, tab, ref):
        p = parse_ref(ref)
        k = tab.lower()
        if not p or k not in self.tabs:
            return REF
        return self.get(k, p[0], p[1])

    # ---- evaluation
    def ev(self, n, here):
        k = n[0]
        if k in ("num", "str", "bool"):
            return n[1]
        if k == "err":
            raise _E(n[1])
        if k == "ref":
            _, tab, r1, c1, r2, c2, is_range = n
            t = self.tab(tab, here)
            if t is None:
                raise _E(REF)
            if not is_range:
                return self.get(t, r1, c1)
            return Rng(self, t, r1, c1, r2, c2)
        if k == "neg":
            return -to_num(_scalar(self.ev(n[1], here)))
        if k == "pct":
            return to_num(_scalar(self.ev(n[1], here))) / 100
        if k == "bin":
            return self.binop(n[1], _scalar(self.ev(n[2], here)), _scalar(self.ev(n[3], here)))
        if k == "call":
            name, args = n[1], n[2]
            if name in LAZY:
                return LAZY[name](self, here, args)
            fn = FUNCS.get(name)
            if not fn:
                raise _E(NAME)
            vals = []
            for a in args:
                try:
                    vals.append(self.ev(a, here))
                except _E as e:
                    if name not in KEEP_ERRORS:
                        raise
                    vals.append(e.err)
            if name not in KEEP_ERRORS:
                for v in vals:
                    if isinstance(v, Err):
                        raise _E(v)
            return fn(self, *vals)
        raise FormulaError("bad formula")

    def binop(self, op, a, b):
        if isinstance(a, Err):
            raise _E(a)
        if isinstance(b, Err):
            raise _E(b)
        if op == "&":
            return to_str(a) + to_str(b)
        if op in ("=", "<>", "<", ">", "<=", ">="):
            return _compare(op, a, b)
        x, y = to_num(a), to_num(b)
        try:
            if op == "+":
                return x + y
            if op == "-":
                return x - y
            if op == "*":
                return x * y
            if op == "/":
                if y == 0:
                    raise _E(DIV0)
                return x / y
            if op == "^":
                if x == 0 and y < 0:
                    raise _E(DIV0)
                r = float(x) ** float(y)
                if isinstance(r, complex):
                    raise _E(NUM)
                return r
        except OverflowError:
            raise _E(NUM)
        raise _E(VALUE)


def _rank(v):
    return 1 if is_num(v) else 2 if isinstance(v, str) else 3


def _cmp_key(a, b):
    if a is None:
        a = "" if isinstance(b, str) else False if isinstance(b, bool) else 0
    if b is None:
        b = "" if isinstance(a, str) else False if isinstance(a, bool) else 0
    ra, rb = _rank(a), _rank(b)
    if ra != rb:
        return (ra > rb) - (ra < rb)
    if ra == 2:
        a, b = a.lower(), b.lower()
    return (a > b) - (a < b)


def _compare(op, a, b):
    c = _cmp_key(a, b)
    return {"=": c == 0, "<>": c != 0, "<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0}[op]


# ------------------------------------------------------------------ lazy functions (only evaluate the branch used)
def _if(book, here, args):
    if not 2 <= len(args) <= 3:
        raise _E(VALUE)
    c = to_bool(_scalar(book.ev(args[0], here)))
    if c:
        return book.ev(args[1], here)
    return book.ev(args[2], here) if len(args) == 3 else False


def _iferror(book, here, args):
    if len(args) != 2:
        raise _E(VALUE)
    try:
        v = _scalar(book.ev(args[0], here))
        if not isinstance(v, Err):
            return v
    except _E:
        pass
    return book.ev(args[1], here)


def _ifna(book, here, args):
    if len(args) != 2:
        raise _E(VALUE)
    try:
        v = _scalar(book.ev(args[0], here))
        if v != NA:
            return v
    except _E as e:
        if e.err != NA:
            raise
    return book.ev(args[1], here)


LAZY = {"IF": _if, "IFERROR": _iferror, "IFNA": _ifna}
KEEP_ERRORS = {"ISERROR", "ISNUMBER", "ISTEXT", "ISBLANK", "COUNTA", "COUNT", "ISNA"}


# ------------------------------------------------------------------ functions
def _sum(b, *a):
    return sum(_numbers(a))


def _avg(b, *a):
    n = _numbers(a)
    if not n:
        raise _E(DIV0)
    return sum(n) / len(n)


def _min(b, *a):
    n = _numbers(a)
    return min(n) if n else 0


def _max(b, *a):
    n = _numbers(a)
    return max(n) if n else 0


def _count(b, *a):
    n = 0
    for v, rng in _flat(a):
        if is_num(v):
            n += 1
        elif not rng and v is not None and not isinstance(v, Err):
            try:
                to_num(v)
                n += 1
            except _E:
                pass
    return n


def _counta(b, *a):
    return sum(1 for v, _ in _flat(a) if v is not None)


def _product(b, *a):
    n = _numbers(a)
    p = 1
    for x in n:
        p *= x
    return p if n else 0


def _round_with(mode):
    def f(b, x, d=0):
        x, d = to_num(_scalar(x)), int(to_num(_scalar(d)))
        q = Decimal(repr(abs(x))).quantize(Decimal(1).scaleb(-d), rounding=mode)
        return float(q) * (-1 if x < 0 else 1)
    return f


def _abs(b, x):
    return abs(to_num(_scalar(x)))


def _int(b, x):
    return math.floor(to_num(_scalar(x)))


def _mod(b, x, y):
    x, y = to_num(_scalar(x)), to_num(_scalar(y))
    if y == 0:
        raise _E(DIV0)
    return x - y * math.floor(x / y)


def _sqrt(b, x):
    x = to_num(_scalar(x))
    if x < 0:
        raise _E(NUM)
    return math.sqrt(x)


def _power(b, x, y):
    return b.binop("^", _scalar(x), _scalar(y))


def _and(b, *a):
    vals = [to_bool(v) for v, rng in _flat(a) if not (rng and (v is None or isinstance(v, str)))]
    if not vals:
        raise _E(VALUE)
    return all(vals)


def _or(b, *a):
    vals = [to_bool(v) for v, rng in _flat(a) if not (rng and (v is None or isinstance(v, str)))]
    if not vals:
        raise _E(VALUE)
    return any(vals)


def _not(b, x):
    return not to_bool(_scalar(x))


def _crit(c):
    """A SUMIF/COUNTIF criterion -> a function(value) -> bool."""
    if isinstance(c, str):
        m = re.match(r"^(<=|>=|<>|=|<|>)(.*)$", c)
        op, rest = (m.group(1), m.group(2)) if m else ("=", c)
    else:
        op, rest = "=", c
    try:
        target = to_num(rest) if isinstance(rest, str) and rest.strip() != "" else rest
    except _E:
        target = rest
    if isinstance(target, str):
        if op in ("=", "<>") and ("*" in target or "?" in target):
            rx = re.compile("^" + re.escape(target).replace(r"\*", ".*").replace(r"\?", ".") + "$", re.I)
            return (lambda v: isinstance(v, str) and bool(rx.match(v))) if op == "=" else (lambda v: not (isinstance(v, str) and bool(rx.match(v))))
        if target == "" and op == "=":
            return lambda v: v is None or v == ""

    def test(v):
        if isinstance(v, Err):
            return False
        if v is None:
            return op == "<>" and target not in ("", None)
        if _rank(v) != _rank(target):
            return op == "<>"
        return _compare(op, v, target)
    return test


def _sumif(b, rng, crit, srng=None):
    if not isinstance(rng, Rng):
        raise _E(VALUE)
    srng = srng if isinstance(srng, Rng) else rng
    t = _crit(_scalar(crit))
    total = 0
    for i in range(rng.nrows):
        for j in range(rng.ncols):
            if t(rng.at(i, j)):
                v = srng.at(i, j) if i < srng.nrows and j < srng.ncols else None
                if is_num(v):
                    total += v
    return total


def _countif(b, rng, crit):
    if not isinstance(rng, Rng):
        raise _E(VALUE)
    t = _crit(_scalar(crit))
    return sum(1 for v in rng.values() if t(v))


def _averageif(b, rng, crit, srng=None):
    if not isinstance(rng, Rng):
        raise _E(VALUE)
    srng = srng if isinstance(srng, Rng) else rng
    t = _crit(_scalar(crit))
    xs = [srng.at(i, j) for i in range(rng.nrows) for j in range(rng.ncols) if t(rng.at(i, j)) and i < srng.nrows and j < srng.ncols]
    xs = [x for x in xs if is_num(x)]
    if not xs:
        raise _E(DIV0)
    return sum(xs) / len(xs)


def _vlookup(b, key, rng, col, approx=True):
    key = _scalar(key)
    if not isinstance(rng, Rng):
        raise _E(VALUE)
    col = int(to_num(_scalar(col)))
    if col < 1:
        raise _E(VALUE)
    if col > rng.ncols:
        raise _E(REF)
    approx = to_bool(_scalar(approx))
    hit = None
    for i in range(rng.nrows):
        v = rng.at(i, 0)
        if isinstance(v, Err):
            continue
        if approx:
            if v is not None and _rank(v) == _rank(key) and _cmp_key(v, key) <= 0:
                hit = i
            elif v is not None and _rank(v) == _rank(key):
                break
        elif v is not None and _rank(v) == _rank(key) and _cmp_key(v, key) == 0:
            hit = i
            break
    if hit is None:
        raise _E(NA)
    r = rng.at(hit, col - 1)
    return 0 if r is None else r


def _index(b, rng, r=0, c=0):
    if not isinstance(rng, Rng):
        raise _E(VALUE)
    r, c = int(to_num(_scalar(r))), int(to_num(_scalar(c)))
    if rng.nrows == 1 and c == 0 and r > 0:  # INDEX(row, n)
        r, c = 1, r
    if c == 0 and rng.ncols == 1:
        c = 1
    if r < 1 or c < 1 or r > rng.nrows or c > rng.ncols:
        raise _E(REF)
    v = rng.at(r - 1, c - 1)
    return 0 if v is None else v


def _match(b, key, rng, mtype=1):
    key = _scalar(key)
    if not isinstance(rng, Rng):
        raise _E(VALUE)
    vals = [v for row in range(rng.nrows) for v in [rng.at(row, 0)]] if rng.ncols == 1 else [rng.at(0, j) for j in range(rng.ncols)]
    mt = to_num(_scalar(mtype))
    if mt == 0:
        t = _crit(key) if isinstance(key, str) and ("*" in key or "?" in key) else (lambda v: v is not None and _rank(v) == _rank(key) and _cmp_key(v, key) == 0)
        for i, v in enumerate(vals):
            if t(v):
                return i + 1
        raise _E(NA)
    best = None
    for i, v in enumerate(vals):
        if v is None or isinstance(v, Err) or _rank(v) != _rank(key):
            continue
        c = _cmp_key(v, key)
        if mt > 0 and c <= 0:
            best = i + 1
        elif mt < 0 and c >= 0:
            best = i + 1
    if best is None:
        raise _E(NA)
    return best


def _concat(b, *a):
    out = []
    for v, _ in _flat(a):
        out.append(to_str(v))
    return "".join(out)


def _left(b, s, n=1):
    n = int(to_num(_scalar(n)))
    if n < 0:
        raise _E(VALUE)
    return to_str(_scalar(s))[:n]


def _right(b, s, n=1):
    n = int(to_num(_scalar(n)))
    if n < 0:
        raise _E(VALUE)
    return to_str(_scalar(s))[-n:] if n else ""


def _mid(b, s, start, n):
    start, n = int(to_num(_scalar(start))), int(to_num(_scalar(n)))
    if start < 1 or n < 0:
        raise _E(VALUE)
    return to_str(_scalar(s))[start - 1:start - 1 + n]


def _len(b, s):
    return len(to_str(_scalar(s)))


def _upper(b, s):
    return to_str(_scalar(s)).upper()


def _lower(b, s):
    return to_str(_scalar(s)).lower()


def _trim(b, s):
    return re.sub(r" +", " ", to_str(_scalar(s)).strip())


def _text(b, v, f):
    v = _scalar(v)
    return fmt_value(to_num(v) if not isinstance(v, str) else v, to_str(_scalar(f)))


def _value(b, s):
    return to_num(_scalar(s))


def _isblank(b, x):
    return _scalar(x) is None


def _isnumber(b, x):
    return is_num(_scalar(x))


def _istext(b, x):
    return isinstance(_scalar(x), str)


def _iserror(b, x):
    return isinstance(_scalar(x), Err)


def _isna(b, x):
    return _scalar(x) == NA


def _today(b):
    return (b.today - _BASE).days


def _date(b, y, m, d):
    y, m, d = int(to_num(_scalar(y))), int(to_num(_scalar(m))), int(to_num(_scalar(d)))
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    try:
        return (datetime.date(y, m, 1) + datetime.timedelta(days=d - 1) - _BASE).days
    except (ValueError, OverflowError):
        raise _E(NUM)


def _part(attr):
    def f(b, x):
        n = to_num(_scalar(x))
        try:
            return getattr(_BASE + datetime.timedelta(days=int(n)), attr)
        except (OverflowError, ValueError):
            raise _E(NUM)
    return f


FUNCS = {
    "SUM": _sum, "AVERAGE": _avg, "MIN": _min, "MAX": _max, "COUNT": _count, "COUNTA": _counta, "PRODUCT": _product,
    "ROUND": _round_with(ROUND_HALF_UP), "ROUNDUP": _round_with(ROUND_UP), "ROUNDDOWN": _round_with(ROUND_DOWN),
    "ABS": _abs, "INT": _int, "MOD": _mod, "SQRT": _sqrt, "POWER": _power,
    "AND": _and, "OR": _or, "NOT": _not,
    "SUMIF": _sumif, "COUNTIF": _countif, "AVERAGEIF": _averageif,
    "VLOOKUP": _vlookup, "INDEX": _index, "MATCH": _match,
    "CONCAT": _concat, "CONCATENATE": _concat, "LEFT": _left, "RIGHT": _right, "MID": _mid, "LEN": _len,
    "UPPER": _upper, "LOWER": _lower, "TRIM": _trim, "TEXT": _text, "VALUE": _value,
    "ISBLANK": _isblank, "ISNUMBER": _isnumber, "ISTEXT": _istext, "ISERROR": _iserror, "ISNA": _isna,
    "TODAY": _today, "DATE": _date, "YEAR": _part("year"), "MONTH": _part("month"), "DAY": _part("day"),
}

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))


# name -> (arguments, what it does): shown by the editor's formula autocomplete
HINTS = {
    "SUM": ("number1, [number2, ...]", "Adds numbers and ranges"), "AVERAGE": ("number1, [number2, ...]", "Mean of the numbers"),
    "MIN": ("number1, [number2, ...]", "Smallest number"), "MAX": ("number1, [number2, ...]", "Largest number"),
    "COUNT": ("value1, [value2, ...]", "How many cells hold numbers"), "COUNTA": ("value1, [value2, ...]", "How many cells are not empty"),
    "PRODUCT": ("number1, [number2, ...]", "Multiplies numbers"), "IF": ("test, if_true, [if_false]", "One result if the test is true, another if not"),
    "IFERROR": ("value, if_error", "A fallback when the value is an error"), "IFNA": ("value, if_na", "A fallback when the value is #N/A"),
    "AND": ("test1, [test2, ...]", "True when every test is true"), "OR": ("test1, [test2, ...]", "True when any test is true"), "NOT": ("test", "Flips true and false"),
    "ROUND": ("number, digits", "Rounds to a number of decimals"), "ROUNDUP": ("number, digits", "Rounds away from zero"), "ROUNDDOWN": ("number, digits", "Rounds towards zero"),
    "ABS": ("number", "Removes the sign"), "INT": ("number", "Rounds down to a whole number"), "MOD": ("number, divisor", "The remainder after dividing"),
    "SQRT": ("number", "Square root"), "POWER": ("number, power", "Raises to a power (same as ^)"),
    "SUMIF": ("range, criteria, [sum_range]", "Adds the cells that meet a condition"), "COUNTIF": ("range, criteria", "Counts the cells that meet a condition"),
    "AVERAGEIF": ("range, criteria, [average_range]", "Mean of the cells that meet a condition"),
    "VLOOKUP": ("key, range, column, [approximate]", "Finds a key in the first column and returns another column"),
    "INDEX": ("range, row, [column]", "The cell at a row and column of a range"), "MATCH": ("key, range, [type]", "The position of a key in a range"),
    "CONCAT": ("text1, [text2, ...]", "Joins text"), "CONCATENATE": ("text1, [text2, ...]", "Joins text"),
    "LEFT": ("text, [count]", "The first characters"), "RIGHT": ("text, [count]", "The last characters"), "MID": ("text, start, count", "Characters from the middle"),
    "LEN": ("text", "How many characters"), "UPPER": ("text", "UPPER CASE"), "LOWER": ("text", "lower case"), "TRIM": ("text", "Removes extra spaces"),
    "TEXT": ("value, format", "A value as text in a number format"), "VALUE": ("text", "Text to a number"),
    "ISBLANK": ("value", "True for an empty cell"), "ISNUMBER": ("value", "True for a number"), "ISTEXT": ("value", "True for text"),
    "ISERROR": ("value", "True for any error"), "ISNA": ("value", "True for #N/A"),
    "TODAY": ("", "Today's date"), "DATE": ("year, month, day", "Builds a date"), "YEAR": ("date", "The year of a date"), "MONTH": ("date", "The month of a date"), "DAY": ("date", "The day of a date"),
}


def function_list():
    """Every function the engine has, with its arguments and a one-line description, sorted by name."""
    return [[n, HINTS.get(n, ("", ""))[0], HINTS.get(n, ("", ""))[1]] for n in sorted(set(FUNCS) | set(LAZY))]
