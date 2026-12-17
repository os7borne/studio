"""Chart and diagram blocks. Python only validates and packages the data; the browser draws it (engine/viz.js),
so the same renderer serves the slide, the PDF export and the in-browser data editor.

    {"type": "chart", "chart": "bar", "categories": [...], "series": [{"name": "...", "values": [...]}], "source": "..."}
    {"type": "diagram", "diagram": "process", "steps": [{"label": "..."}]}

Data can be inline, or "data": "file:sales.csv" (first column = categories / labels, other columns = series).
"""
import csv
import html
import json
import os

from .blocks import block

CHARTS = {
    "bar": {"w": 640, "h": 340, "doc": "Vertical bars. mode: group|stack. highlight: [category index]. callout: {from,to,text} draws an arrow with a multiple.",
            "needs": ["categories", "series"]},
    "column": {"alias": "bar"},
    "hbar": {"alias": "bar", "extra": {"orientation": "h"}},
    "line": {"w": 640, "h": 340, "doc": "One or more lines over categories.", "needs": ["categories", "series"]},
    "area": {"w": 640, "h": 340, "doc": "Lines with a filled area.", "needs": ["categories", "series"]},
    "pie": {"w": 640, "h": 340, "doc": "Shares of a whole.", "needs": ["slices"]},
    "donut": {"w": 640, "h": 340, "doc": "Pie with a hole; `center` text (use | for a line break).", "needs": ["slices"]},
    "waterfall": {"w": 640, "h": 340, "doc": "Bridge from a start to an end: steps with value, total:true for subtotals.", "needs": ["steps"]},
    "funnel": {"w": 560, "h": 340, "doc": "Stages narrowing, with the share of the previous stage.", "needs": ["stages"]},
    "scatter": {"w": 640, "h": 360, "doc": "Two-variable points; series[].points[{x,y,label}]; x_label, y_label.", "needs": ["series"]},
}
DIAGRAMS = {
    "process": {"w": 900, "h": 150, "doc": "Chevron steps left to right: steps[{label, sub}]; highlight: [index].", "needs": ["steps"]},
    "timeline": {"w": 900, "h": 260, "doc": "Milestones on a line: events[{when, label, detail}].", "needs": ["events"]},
    "cycle": {"w": 470, "h": 470, "doc": "Flywheel or loop: nodes[{label}], numbered by default, center text, labels:true to name nodes on the ring.", "needs": ["nodes"]},
    "tree": {"w": 900, "h": 300, "doc": "Org chart, decision tree or ownership structure: root{label, children[]}.", "needs": ["root"]},
    "matrix2x2": {"w": 560, "h": 420, "doc": "Two-axis grid: x_axis/y_axis{label,low,high}, quadrants[4], items[{label,x,y (0-1),accent}].", "needs": ["items"]},
    "venn": {"w": 560, "h": 380, "doc": "Two or three overlapping sets: sets[{label,detail}], overlap text.", "needs": ["sets"]},
    "hub": {"w": 640, "h": 380, "doc": "Hub and spoke: hub text (| for a line break), spokes[{label}].", "needs": ["spokes"]},
    "nested": {"w": 760, "h": 400, "doc": "Nested circles sized by value (market sizing): levels[{label,value,detail}], largest first; equal:true for even rings.", "needs": ["levels"]},
    "matrix": {"w": 900, "h": 340, "doc": "Comparison grid: columns[], rows[{label, cells[yes|no|partial|text]}].", "needs": ["columns", "rows"]},
}


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def _from_csv(kind, spec, deck_dir):
    head, rows = _read_csv(os.path.join(deck_dir, spec.pop("data")[5:]))
    num = lambda v: float(v.replace(",", "")) if v.strip() else 0
    if kind in ("pie", "donut"):
        spec["slices"] = [{"label": r[0], "value": num(r[1])} for r in rows]
    elif kind == "funnel":
        spec["stages"] = [{"label": r[0], "value": num(r[1])} for r in rows]
    elif kind == "waterfall":
        spec["steps"] = [{"label": r[0], "value": num(r[1]), "total": len(r) > 2 and r[2].strip() in ("1", "true", "yes")} for r in rows]
    elif kind == "scatter":
        spec["series"] = [{"name": head[2], "points": [{"label": r[0], "x": num(r[1]), "y": num(r[2])} for r in rows]}]
    else:
        spec["categories"] = [r[0] for r in rows]
        spec["series"] = [{"name": n, "values": [num(r[k + 1]) for r in rows]} for k, n in enumerate(head[1:])]


def _package(kind, table, b, ctx, is_chart):
    meta = table[kind]
    if "alias" in meta:
        extra = dict(meta.get("extra", {}))
        kind, meta = meta["alias"], table[meta["alias"]]
    else:
        extra = {}
    spec = {k: v for k, v in b.items() if k not in ("type", "chart", "diagram", "width", "height", "source", "style")}
    spec.update(extra)
    spec["kind"] = kind if kind != "column" else "bar"
    if str(spec.get("data", "")).startswith("file:"):
        _from_csv(spec["kind"], spec, ctx.deck_dir)
    for need in meta["needs"]:
        if need not in spec:
            raise ValueError(f"{'chart' if is_chart else 'diagram'} '{kind}' needs '{need}'")
    if spec["kind"] in ("bar", "line", "area"):
        n = len(spec["categories"])
        for s in spec["series"]:
            if len(s["values"]) != n:
                raise ValueError(f"series '{s.get('name')}' has {len(s['values'])} values for {n} categories")
    w, h = b.get("width", meta["w"]), b.get("height", meta["h"])
    attr = html.escape(json.dumps(spec, ensure_ascii=False, separators=(",", ":")), quote=True)
    out = f'<div class="viz" data-spec="{attr}" data-w="{w}" data-h="{h}" style="width:{w}px;height:{h}px;flex:none{";" + b["style"] if b.get("style") else ""}"></div>'
    if b.get("source"):
        out = f'<div style="flex:none">{out}<div class="note" style="margin-top:6px;font-size:14px">{b["source"]}</div></div>'
    elif is_chart:
        ctx.warn(f"chart '{kind}' on slide '{ctx.current}' has no source line")
    return out


@block("chart", doc="A data chart drawn in the browser, editable through its data table. " + "  |  ".join(f"{k}: {v['doc']}" for k, v in CHARTS.items() if "doc" in v),
       props={"chart": "|".join(CHARTS), "categories": "[...]", "series": "[{name, values}]", "slices|steps|stages": "see chart kinds", "data": "file:name.csv (optional)",
              "unit": "prefix / suffix / decimals", "width": "px", "height": "px", "source": "required source line"}, group="chart")
def chart(b, ctx):
    return _package(b["chart"], CHARTS, b, ctx, True)


@block("diagram", doc="A diagram drawn in the browser. " + "  |  ".join(f"{k}: {v['doc']}" for k, v in DIAGRAMS.items()),
       props={"diagram": "|".join(DIAGRAMS), "width": "px", "height": "px", "source": "optional source line"}, group="diagram")
def diagram(b, ctx):
    return _package(b["diagram"], DIAGRAMS, b, ctx, False)
