"""Built-in sheet layouts for venture work: a shareholding pattern (cap table) with a new-round calculator, and an investment return projection.
Each is a function title -> spec with the structure and live formulas but empty inputs (inputs are shaded). `demo(title)` fills both with made-up numbers."""
from . import sheet as SH

HEAD = {"b": True, "bg": "#E3EEE9"}
INPUT = {"bg": "#FFF8E1"}
TOTAL = {"b": True, "bg": "#F5F7FA"}
NUM, PCT, MULT = "#,##0", "0.0%", '0.00"x"'


def _head(spec, tab, cells, right_from=2):
    SH.set_cells(spec, tab, {ref: {"v": v, "s": {**HEAD, **({"al": "right"} if i >= right_from else {})}} for i, (ref, v) in enumerate(cells)})


def _fmt(spec, tab, rng, fmt, style=None):
    SH.format_range(spec, tab, rng, fmt=fmt, style=style)


def _cap_table(spec, tab="Cap table"):
    n1, n2 = 2, 11  # ten holder rows
    _head(spec, tab, [("A1", "Shareholder"), ("B1", "Class"), ("C1", "Shares"), ("D1", "% basic"), ("E1", "Options / ESOP"), ("F1", "Fully diluted"), ("G1", "% fully diluted"), ("H1", "Invested"), ("I1", "Price / share")], right_from=2)
    SH.set_cells(spec, tab, {"B1": {"v": "Class", "s": HEAD}})
    cells = {}
    for r in range(n1, n2 + 1):
        cells[f"D{r}"] = f'=IF(C{r}=0,"",C{r}/$C$12)'
        cells[f"F{r}"] = f'=IF(C{r}+E{r}=0,"",C{r}+E{r})'
        cells[f"G{r}"] = f'=IF(F{r}="","",F{r}/$F$12)'
        cells[f"I{r}"] = f'=IF(OR(C{r}=0,H{r}=0),"",H{r}/C{r})'
    for col in "CEH":
        cells[f"{col}12"] = {"v": None, "f": f"SUM({col}2:{col}11)", "s": TOTAL}
    cells.update({"A12": {"v": "Total", "s": TOTAL}, "B12": {"v": "", "s": TOTAL}, "D12": {"f": "SUM(D2:D11)", "s": TOTAL}, "F12": {"f": "SUM(F2:F11)", "s": TOTAL},
                  "G12": {"f": "SUM(G2:G11)", "s": TOTAL}, "I12": {"f": 'IF(OR(C12=0,H12=0),"",H12/C12)', "s": TOTAL},
                  "A14": {"v": "Check", "s": {"i": True}}, "B14": {"f": 'IF(F12=0,"",IF(ROUND(G12,6)=1,"OK: holdings add up to 100%","Holdings do not add up to 100%"))', "s": {"i": True}}})
    SH.set_cells(spec, tab, cells)
    SH.set_cols(spec, tab, {"A": 220, "B": 110, "C": 110, "D": 80, "E": 120, "F": 120, "G": 120, "H": 120, "I": 110})
    SH.set_freeze(spec, tab, rows=1)
    _fmt(spec, tab, "C2:C12", NUM)
    _fmt(spec, tab, "E2:F12", NUM)
    _fmt(spec, tab, "H2:H12", NUM)
    _fmt(spec, tab, "I2:I12", "#,##0.00")
    _fmt(spec, tab, "D2:D12", PCT)
    _fmt(spec, tab, "G2:G12", PCT)
    _fmt(spec, tab, "A2:C11", None, INPUT)
    _fmt(spec, tab, "E2:E11", None, INPUT)
    _fmt(spec, tab, "H2:H11", None, INPUT)


def _new_round(spec, tab="New round"):
    SH.add_tab(spec, tab)
    _head(spec, tab, [("A1", "New round"), ("B1", "Value")])
    rows = [("A2", "Pre-money valuation", "B2", None), ("A3", "Investment in this round", "B3", None), ("A4", "Post-money valuation", "B4", "B2+B3"),
            ("A5", "Fully diluted shares before", "B5", "'Cap table'!F12"), ("A6", "Price per share", "B6", "IF(B5=0,0,B2/B5)"), ("A7", "New shares issued", "B7", "IF(B6=0,0,B3/B6)"),
            ("A8", "Fully diluted shares after", "B8", "B5+B7"), ("A9", "New investors own", "B9", "IF(B8=0,0,B7/B8)"), ("A10", "Existing holders own", "B10", "IF(B8=0,0,B5/B8)"),
            ("A11", "Our cheque in this round", "B11", None), ("A12", "Our ownership after the round", "B12", "IF(B4=0,0,B11/B4)")]
    cells = {}
    for a, label, b, f in rows:
        cells[a] = label
        if f:
            cells[b] = {"f": f}
    SH.set_cells(spec, tab, cells)
    SH.set_cols(spec, tab, {"A": 260, "B": 150})
    SH.set_freeze(spec, tab, rows=1)
    for r in ("B2:B4", "B5:B8", "B11"):
        _fmt(spec, tab, r, NUM)
    _fmt(spec, tab, "B6", "#,##0.00")
    _fmt(spec, tab, "B9:B10", PCT)
    _fmt(spec, tab, "B12", PCT)
    for r in ("B2:B3", "B11"):
        _fmt(spec, tab, r, None, INPUT)


def _returns(spec, tab="Returns", first=False):
    if not first:
        SH.add_tab(spec, tab)
    _head(spec, tab, [("A1", "Inputs"), ("B1", "Value")])
    SH.set_cells(spec, tab, {"A2": "Investment", "A3": "Ownership at entry", "A4": "Dilution per future round", "A5": "Future funding rounds before exit", "A6": "Holding period (years)"})
    _head(spec, tab, [("A9", "Scenarios"), ("B9", "Bear"), ("C9", "Base"), ("D9", "Bull")], right_from=1)
    cells = {"A10": "Exit valuation", "A11": "Probability", "A12": "Ownership at exit", "A13": "Proceeds", "A14": "MOIC (multiple of money)", "A15": "IRR",
             "A17": {"v": "Probability-weighted MOIC", "s": TOTAL}, "B17": {"f": "B11*B14+C11*C14+D11*D14", "s": TOTAL}, "A18": {"v": "Probability-weighted IRR", "s": TOTAL},
             "B18": {"f": "IFERROR(B17^(1/$B$6)-1,0)", "s": TOTAL},
             "A19": {"v": "Check", "s": {"i": True}}, "B19": {"f": 'IF(B11+C11+D11=0,"",IF(ROUND(B11+C11+D11,6)=1,"OK: probabilities add up to 100%","Probabilities do not add up to 100%"))', "s": {"i": True}}}
    for c in "BCD":
        cells[f"{c}12"] = {"f": "$B$3*(1-$B$4)^$B$5"}
        cells[f"{c}13"] = {"f": f"{c}10*{c}12"}
        cells[f"{c}14"] = {"f": f"IFERROR({c}13/$B$2,0)"}
        cells[f"{c}15"] = {"f": f"IFERROR({c}14^(1/$B$6)-1,0)"}
    SH.set_cells(spec, tab, cells)
    SH.set_cols(spec, tab, {"A": 280, "B": 140, "C": 140, "D": 140})
    SH.set_freeze(spec, tab, rows=1)
    _fmt(spec, tab, "B2", NUM)
    _fmt(spec, tab, "B3:B4", PCT)
    _fmt(spec, tab, "B5:B6", "0.0")
    _fmt(spec, tab, "B10:D10", NUM)
    _fmt(spec, tab, "B11:D12", PCT)
    _fmt(spec, tab, "B13:D13", NUM)
    _fmt(spec, tab, "B14:D14", MULT)
    _fmt(spec, tab, "B15:D15", PCT)
    _fmt(spec, tab, "B17", MULT)
    _fmt(spec, tab, "B18", PCT)
    _fmt(spec, tab, "B2:B6", None, INPUT)
    _fmt(spec, tab, "B10:D11", None, INPUT)

    s2 = "Sensitivity"
    SH.add_tab(spec, s2)
    _head(spec, s2, [("A1", "Exit valuation"), ("B1", "MOIC"), ("C1", "IRR, 3 yrs"), ("D1", "IRR, 5 yrs"), ("E1", "IRR, 7 yrs"), ("F1", "IRR, 10 yrs")])
    cells = {}
    for r in range(2, 9):
        cells[f"B{r}"] = f"=IFERROR(A{r}*Returns!$B$3*(1-Returns!$B$4)^Returns!$B$5/Returns!$B$2,0)"
        for col, yrs in zip("CDEF", (3, 5, 7, 10)):
            cells[f"{col}{r}"] = f"=IFERROR(B{r}^(1/{yrs})-1,0)"
    SH.set_cells(spec, s2, cells)
    SH.set_cols(spec, s2, {"A": 150, "B": 100, "C": 100, "D": 100, "E": 100, "F": 100})
    SH.set_freeze(spec, s2, rows=1)
    _fmt(spec, s2, "A2:A8", NUM, INPUT)
    _fmt(spec, s2, "B2:B8", MULT)
    _fmt(spec, s2, "C2:F8", PCT)


def cap_table(title):
    spec = SH.new_spec(title, "Cap table")
    _cap_table(spec)
    _new_round(spec)
    return spec


def returns(title):
    spec = SH.new_spec(title, "Returns")
    _returns(spec, first=True)
    return spec


# ---------------------------------------------------------------- a made-up example (a fictional company; every number is invented)
def demo(title="Acme Robotics: investment model (dummy data)"):
    spec = SH.new_spec(title, "Cap table")
    _cap_table(spec)
    _new_round(spec)
    _returns(spec)
    holders = [("Priya Nair (founder)", "Common", 3_000_000, 0, 0), ("Sam Okafor (founder)", "Common", 2_500_000, 0, 0), ("ESOP pool", "Options", 0, 900_000, 0),
               ("Angel syndicate", "Seed preferred", 600_000, 0, 600_000), ("Northwind Seed Fund", "Seed preferred", 1_000_000, 0, 1_500_000),
               ("Lakshmi Ventures", "Series A preferred", 1_700_000, 0, 6_800_000)]
    cells = {}
    for i, (name, cls, sh, opt, inv) in enumerate(holders):
        r = 2 + i
        cells[f"A{r}"], cells[f"B{r}"] = name, cls
        for col, v in (("C", sh), ("E", opt), ("H", inv)):
            if v:
                cells[f"{col}{r}"] = v
    SH.set_cells(spec, "Cap table", cells)
    SH.set_cells(spec, "New round", {"B2": 60_000_000, "B3": 15_000_000, "B11": 5_000_000})
    SH.set_cells(spec, "Returns", {"B2": "='New round'!B11", "B3": "='New round'!B12", "B4": 0.15, "B5": 2, "B6": 6,
                                  "B10": 150_000_000, "C10": 400_000_000, "D10": 900_000_000, "B11": 0.3, "C11": 0.5, "D11": 0.2})
    SH.set_cells(spec, "Sensitivity", {f"A{2 + i}": v for i, v in enumerate((50_000_000, 100_000_000, 200_000_000, 400_000_000, 600_000_000, 900_000_000, 1_200_000_000))})
    spec["meta"]["subtitle"] = "Fictional company and made-up numbers, to show what the templates do"
    return spec
