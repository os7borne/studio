"""Blocks: the reusable pieces a slide is made of.

A slide using the `blocks` layout is just a list of block dicts, rendered top to bottom:

    {"layout": "blocks", "props": {"blocks": [{"type": "banner", ...}, {"type": "cards", ...}]}}

Each block is registered with @block(name, doc, props). `python3 -m studio blocks` lists them.
Containers (split, column) hold other blocks. Charts and diagrams are blocks too (see viz.py).
"""
from html import escape

from . import components as C

BLOCKS = {}


def block(name, doc="", props=None, group="content"):
    def deco(fn):
        BLOCKS[name] = {"fn": fn, "doc": doc, "props": props or {}, "group": group}
        return fn
    return deco


def render_blocks(items, ctx):
    out = []
    for b in items:
        t = b.get("type")
        if t not in BLOCKS:
            raise KeyError(f"unknown block type '{t}'. Available: {', '.join(sorted(BLOCKS))}")
        out.append(BLOCKS[t]["fn"](b, ctx))
    return "".join(out)


def _st(*parts):
    p = [x for x in parts if x]
    return f' style="{";".join(p)}"' if p else ""


# ------------------------------------------------------------------ text and callouts
@block("banner", doc="Plain callout line, no side rule, optionally with a round icon. variant: default | n (grey) | centered | center-text.",
       props={"html": "html", "icon": "icon name (optional)", "variant": "default|n|centered|center-text"})
def banner(b, ctx):
    v = b.get("variant", "default")
    if b.get("icon"):
        return f'<div class="banner" style="display:flex;align-items:center;gap:18px">{C.ic(b["icon"], 52, "#fff")}<span>{b["html"]}</span></div>'
    if v == "centered":
        return f'<div class="banner" style="text-align:center;border-left:none;padding-left:0">{b["html"]}</div>'
    if v == "center-text":
        return f'<div class="banner" style="text-align:center">{b["html"]}</div>'
    return f'<div class="banner{" n" if v == "n" else ""}">{b["html"]}</div>'


@block("note", doc="Small italic source or footnote line.", props={"html": "html", "align": "left|center"})
def note(b, ctx):
    return f'<div class="note"{_st("text-align:center" if b.get("align") == "center" else "")}>{b["html"]}</div>'


@block("lead", doc="A line of grey lead text.", props={"html": "html"})
def lead(b, ctx):
    return f'<div class="lead" style="color:var(--grey-text)">{b["html"]}</div>'


@block("bullets", doc="Plain bullet list.", props={"items": "[html]"})
def bullets(b, ctx):
    return C.li(b["items"])


@block("pills", doc="Row of coloured pills (kind: source, year, stage, value, off). Optional label above or inline, and a trailing note.",
       props={"items": "[{kind, text}]", "align": "left|center", "gap": "px", "label": "string", "label_layout": "above|inline", "after": "html"})
def pills(b, ctx):
    ps = "".join(f'<span class="pill p-{p["kind"]}">{p["text"]}</span>' for p in b["items"])
    gap = b.get("gap")
    if b.get("label") and b.get("label_layout") == "inline":
        after = f'<span class="note">{b["after"]}</span>' if b.get("after") else ""
        return f'<div style="display:flex;align-items:center;gap:16px"><div class="cap" style="width:150px">{b["label"]}</div>{ps}{after}</div>'
    row = f'<div class="pills"{_st("justify-content:center" if b.get("align") == "center" else "", f"gap:{gap}px" if gap else "")}>{ps}</div>'
    if b.get("label"):
        return f'<div><div class="cap" style="margin-bottom:12px">{b["label"]}</div>{row}</div>'
    return row


@block("image", doc="An asset image. With h: logo-style fixed height; otherwise fits the width (max_h px).",
       props={"src": "asset file name, with extension", "h": "px", "max_h": "px", "align": "center"})
def image(b, ctx):
    if b.get("h"):
        name = b["src"].rsplit(".", 1)[0]
        return f'<div style="text-align:center">{C.img(name, h=b["h"])}</div>'
    return (f'<div style="text-align:center"><img src="assets/{escape(str(b["src"]))}" alt="" style="max-width:100%;max-height:{b.get("max_h", 250)}px;'
            f'width:auto;height:auto;object-fit:contain"></div>')


# ------------------------------------------------------------------ cards
def _logo_img(l):
    return C.img(l["src"], h=l["h"], **({"w": l["w"]} if l.get("w") else {}))


@block("cards", doc="Grid (or flowing row) of cards. A card can hold a logo, icon, eyebrow, heading, sub, big number, stat, share bar, pills, logo row, tick or cross.",
       props={"cols": "2|3|4|5", "flow": "true for an even flex row with the gap in px: {gap}", "lift": "bool", "style": "extra css on the grid",
              "cards": "[{icon, size, bg, eyebrow, heading, heading_navy, sub, sub_tone, desc, big{text,size,color}, word, stat{n,l}, share{pct,label}, pills, logos, logo{src,h}, mark(x|check), note, dim, highlight, clip, gap}]"})
def cards(b, ctx):
    items = ""
    flow = b.get("flow")
    for c in b["cards"]:
        cls = "card" + (" clip" if c.get("clip") else "") + " pillar"
        style = _st("flex:1" if flow else "", f"gap:{c['gap']}px" if c.get("gap") else "", "opacity:.8" if c.get("dim") else "",
                    "background:var(--panel-strong);box-shadow:var(--shadow-card)" if c.get("highlight") else "")
        h = ""
        if c.get("logo"):
            h += _logo_img(c["logo"])
        if c.get("icon"):
            h += C.ic(c["icon"], c.get("size", 128), c.get("bg", "#DBE9F5"))
        if c.get("eyebrow"):
            h += f'<div class="cap" style="color:var(--blue);font-weight:700">{c["eyebrow"]}</div>'
        if c.get("heading"):
            h += f'<h3{" style=" + chr(34) + "color:var(--navy)" + chr(34) if c.get("heading_navy", True) else ""}>{c["heading"]}</h3>'
        if c.get("desc"):
            h += f'<div class="big" style="font-weight:400;font-size:20px;line-height:1.3;color:var(--navy)">{c["desc"]}</div>'
        if c.get("big"):
            bg = c["big"]
            h += f'<div class="big" style="font-size:{bg.get("size", 40)}px;color:{bg.get("color", "var(--navy)")}">{bg["text"]}</div>'
        if c.get("word"):
            h += f'<div class="word" style="font-size:40px">{c["word"]}</div>'
        if c.get("sub"):
            tone = ' style="color:var(--grey-text)"' if c.get("sub_tone", "grey") == "grey" else ""
            h += f'<div class="lead"{tone}>{c["sub"]}</div>'
        if c.get("stat"):
            h += f'<div class="stat" style="text-align:center"><div class="n">{c["stat"]["n"]}</div><div class="l">{c["stat"]["l"]}</div></div>'
        if c.get("share"):
            p = c["share"]["pct"]
            h += (f'<div style="height:26px;width:80%;border-radius:6px;overflow:hidden;display:flex"><div style="width:{p}%;background:var(--blue)"></div>'
                  f'<div style="width:{100 - p}%;background:var(--pill-source-bg)"></div></div><div class="lead"><b style="color:var(--blue)">{c["share"]["label"]}</b></div>')
        if c.get("pills"):
            h += "".join(f'<span class="pill p-{p["kind"]}">{p["text"]}</span>' for p in c["pills"])
        if "logos" in c:
            h += ('<div style="display:flex;gap:12px;align-items:center;min-height:46px">' + "".join(C.img(l["src"], h=l["h"]) for l in c["logos"]) + "</div>")
        if c.get("mark"):
            ok = c["mark"] == "check"
            h += f'<div style="font-size:56px;font-weight:700;line-height:1;color:{"#1B7F3B" if ok else "#990000"}">{"&#10003;" if ok else "&#10005;"}</div>'
        if c.get("note"):
            h += f'<div class="note">{c["note"]}</div>'
        items += f'<div class="{cls}"{style}>{h}</div>'
    if flow:
        return f'<div class="fw" style="flex:1;align-items:stretch;gap:{b["flow"]["gap"]}px">{items}</div>'
    n = b.get("cols", 3)
    cls = "cards" + (f" c{n}" if n in (2, 3) else "") + (" lift" if b.get("lift") else "")
    style = _st(f"grid-template-columns:repeat({n},1fr)" if n not in (2, 3) else "", b.get("style", ""))
    return f'<div class="{cls}"{style}>{items}</div>'


@block("profiles", doc="Comparison cards for named organisations: logo or monogram, name, tag, then labelled strength and gap lines.",
       props={"items": "[{logo | monogram, name, tag, rows:[{label, tone(good|bad), text}]}]"})
def profiles(b, ctx):
    out = '<div class="cards c3">'
    for it in b["items"]:
        mark = (C.logo(it["logo"], 56) if it.get("logo") else
                f'<div style="width:64px;height:64px;border-radius:12px;background:var(--navy);color:#fff;font-weight:700;font-size:20px;display:flex;align-items:center;justify-content:center;letter-spacing:-.5px">{it["monogram"]}</div>')
        out += (f'<div class="card" style="gap:22px;justify-content:center"><div style="display:flex;align-items:center;gap:14px;height:64px">{mark}'
                f'<div><div class="big" style="font-size:32px">{it["name"]}</div><div class="note" style="color:var(--grey-text)">{it["tag"]}</div></div></div>')
        for r in it["rows"]:
            col = "var(--blue)" if r["tone"] == "good" else "#990000"
            out += f'<div class="lead"><b style="color:{col}">{r["label"]}</b><br>{r["text"]}</div>'
        out += "</div>"
    return out + "</div>"


# ------------------------------------------------------------------ steps / timeline
@block("steps", doc="Chevron timeline: each step has a bar (tone default or lt) and a body. body: box-top | box-middle | box-list | plain | inline-icon.",
       props={"cols": "css grid columns", "extra": "extra css", "steps": "[{bar, tone, body, icon, icon_size, icon_bg, heading, text, bullets}]"})
def steps(b, ctx):
    out = f'<div class="tl" style="grid-template-columns:{b["cols"]}' + (";" + b["extra"] if b.get("extra") else "") + '">'
    for s in b["steps"]:
        ic = C.ic(s["icon"], s.get("icon_size", 139), s.get("icon_bg", "#DBE9F5")) if s.get("icon") else ""
        k = s.get("body", "plain")
        if k == "box-top":
            body = (f'<div class="bx" style="text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:flex-start">{ic}'
                    f'<h3 style="margin-top:14px;font-size:32px">{s["heading"]}</h3></div>')
        elif k == "box-middle":
            body = (f'<div class="bx" style="margin-right:20px;text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px">{ic}'
                    f'<div class="lead">{s["text"]}</div></div>')
        elif k == "box-upper":
            body = (f'<div class="bx" style="margin-right:20px;text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:flex-start;gap:16px;padding-top:28px">{ic}'
                    f'<div class="lead">{s["text"]}</div></div>')
        elif k == "box-list":
            body = f'<div class="bx" style="margin-right:20px;display:flex;flex-direction:column;gap:20px">{ic}{C.li(s["bullets"])}</div>'
        elif k == "inline-icon":
            body = f'<div style="padding:6px 18px 0 4px">{ic}<div class="lead" style="margin-top:10px">{s["text"]}</div></div>'
        else:
            body = f'<div class="lead" style="padding-right:20px;color:var(--grey-text)">{s["text"]}</div>'
        out += f'<div class="step"><div class="bar{" lt" if s.get("tone") == "lt" else ""}">{s["bar"]}</div>{body}</div>'
    return out + "</div>"


@block("step-list", doc="Vertical list of icon, eyebrow, heading and sub line.", props={"items": "[{icon, size, eyebrow, heading, sub}]"})
def step_list(b, ctx):
    out = '<div style="flex:1;display:flex;flex-direction:column;gap:30px">'
    for it in b["items"]:
        out += (f'<div style="display:flex;gap:22px;align-items:center">{C.ic(it["icon"], it.get("size", 110))}<div>'
                f'<div class="cap" style="color:var(--blue);font-weight:700">{it["eyebrow"]}</div>'
                f'<div style="font-size:32px;font-weight:700;color:var(--navy);line-height:1.1">{it["heading"]}</div>'
                f'<div class="lead" style="color:var(--grey-text);font-size:20px">{it["sub"]}</div></div></div>')
    return out + "</div>"


# ------------------------------------------------------------------ tables, panels, metrics
@block("versus-table", doc="Two-column comparison with a cross on the left column and a tick on the right.",
       props={"cols": "css grid columns", "headers": "[a, b, c]", "rows": "[{label, a, b}]"})
def versus_table(b, ctx):
    tpl = b["cols"]
    out = f'<div class="rc"><div class="hd" style="grid-template-columns:{tpl}">' + "".join(f"<div>{h}</div>" for h in b["headers"]) + "</div>"
    for r in b["rows"]:
        out += (f'<div class="row" style="grid-template-columns:{tpl};flex:1;max-height:none"><div class="l nm" style="color:var(--navy)">{r["label"]}</div>'
                f'<div class="l"><span style="color:#990000;font-weight:700">&#10005;</span> {r["a"]}</div>'
                f'<div class="l"><span style="color:var(--blue);font-weight:700">&#10003;</span> {r["b"]}</div></div>')
    return out + "</div>"


@block("table", doc="General table: header row, body rows, optional first-column labels, per-column alignment, one highlighted row or column, and a total row.",
       props={"columns": "[header text]", "rows": "[[cell html]]", "cols": "css grid columns, e.g. '2fr 1fr 1fr' (default: equal)", "align": "[left|center|right] per column (default: first left, rest center)",
              "label_col": "bool: first column bold (default true)", "highlight_row": "row index", "highlight_col": "column index", "total": "bool: last row is a total", "source": "optional source line"})
def table(b, ctx):
    cols = b["columns"]
    n = len(cols)
    tpl = b.get("cols") or f"repeat({n},1fr)"
    al = b.get("align") or (["left"] + ["center"] * (n - 1))
    hr, hc = b.get("highlight_row"), b.get("highlight_col")
    label = b.get("label_col", True)

    def cell(txt, j, extra=""):
        cls = ["c"] + (["lbl"] if (label and j == 0 and extra != "hd") else []) + (["hl"] if hc == j else [])
        justify = {'left': 'flex-start', 'right': 'flex-end'}.get(al[j], 'center')
        return f'<div class="{" ".join(cls)}" style="text-align:{al[j]};justify-content:{justify}">{txt}</div>'
    out = f'<div class="tbl"><div class="th" style="grid-template-columns:{tpl}">' + "".join(cell(c, j, "hd") for j, c in enumerate(cols)) + "</div>"
    last = len(b["rows"]) - 1
    for i, r in enumerate(b["rows"]):
        if len(r) != n:
            raise ValueError(f"table row {i} has {len(r)} cells, expected {n}")
        cls = "tr" + (" hl" if hr == i else "") + (" tot" if b.get("total") and i == last else "")
        out += f'<div class="{cls}" style="grid-template-columns:{tpl}">' + "".join(cell(c, j) for j, c in enumerate(r)) + "</div>"
    out += "</div>"
    if b.get("source"):
        out += f'<div class="note">{b["source"]}</div>'
    return out


@block("hbars", doc="Horizontal bars drawn to scale: widths follow `value`, the largest value gets max_w px.",
       props={"items": "[{label, value, text}]", "max_w": "px", "label_w": "px"})
def hbars(b, ctx):
    mx = max(i["value"] for i in b["items"])
    out = ""
    for i in b["items"]:
        w = round(b.get("max_w", 520) * i["value"] / mx)
        out += (f'<div style="display:flex;align-items:center;gap:18px"><div style="width:{b.get("label_w", 140)}px;font-size:20px;color:var(--grey-text);font-weight:700">{i["label"]}</div>'
                f'<div style="width:{w}px;height:54px;background:var(--blue);border-radius:6px;display:flex;align-items:center;padding-left:16px;color:#fff;font-weight:700;font-size:20px;white-space:nowrap">{i["text"]}</div></div>')
    return out


@block("key-stat", doc="Icon beside one large figure and a caption.", props={"icon": "icon", "value": "html", "caption": "html"})
def key_stat(b, ctx):
    return (f'<div class="oc-k">{C.ic(b["icon"], 56)}<div><div class="big" style="font-size:40px">{b["value"]}</div><div class="cap">{b["caption"]}</div></div></div>')


@block("panels", doc="Two side-by-side panels, each with a heading and inner blocks.",
       props={"left": "{heading, blocks}", "right": "{heading, blocks}"})
def panels(b, ctx):
    out = '<div class="oc">'
    for side in ("left", "right"):
        p = b[side]
        out += f'<div class="oc-p"><div class="oc-h">{p["heading"]}</div>{render_blocks(p["blocks"], ctx)}</div>'
    return out + "</div>"


@block("metric-columns", doc="Row of columns that each hold a caption, logo and figure rows, notes, an image or a stat strip.",
       props={"height": "px", "columns": "[{vdiv, pad, gap, center, items:[{cap}|{metric:{logo,text,center}}|{note,center}|{image:{src,h}}|{stats:[{n,l}],gap}|{line}]}]"})
def metric_columns(b, ctx):
    out = f'<div style="display:flex;gap:0;height:{b["height"]}px">'
    for col in b["columns"]:
        cls = ' class="vdiv"' if col.get("vdiv") else ""
        out += (f'<div{cls} style="{col["pad"]};flex:1;display:flex;flex-direction:column;gap:{col.get("gap", 14)}px'
                f'{";align-items:center" if col.get("center") else ""}">')
        for it in col["items"]:
            if "cap" in it:
                out += f'<div class="cap{" center" if it.get("center", True) and col.get("cap_center", True) else ""}">{it["cap"]}</div>'
            elif "metric" in it:
                m = it["metric"]
                lg = _logo_img(m["logo"])
                if m.get("logo_style"):
                    lg = lg.replace('style="', f'style="{m["logo_style"]}', 1)
                out += f'<div class="metric"{_st("justify-content:center" if m.get("center") else "")}>{lg}<span>{m["text"]}</span></div>'
            elif "note" in it:
                out += f'<div class="note" style="color:var(--grey-text){";text-align:center" if it.get("center") else ""}">{it["note"]}</div>'
            elif "image" in it:
                out += _logo_img(it["image"])
            elif "stats" in it:
                out += f'<div style="display:flex;gap:{it.get("gap", 60)}px;text-align:center">' + "".join(
                    f'<div class="stat"><div class="n" style="font-size:32px">{s["n"]}</div><div class="l" style="font-size:14px">{s["l"]}</div></div>' for s in it["stats"]) + "</div>"
            elif "line" in it:
                out += f'<div class="metric" style="font-size:20px;justify-content:center">{it["line"]}</div>'
        out += "</div>"
    return out + "</div>"


@block("press-tiles", doc="Row of screenshot tiles (articles, press).", props={"images": "[asset file name, with extension]"})
def press_tiles(b, ctx):
    out = f'<div style="display:grid;grid-template-columns:repeat({len(b["images"])},1fr);gap:20px;flex:1;min-height:0">'
    for n in b["images"]:
        out += (f'<div style="border-radius:8px;box-shadow:var(--shadow-card);overflow:hidden;height:100%"><img src="assets/{n}" '
                f'style="width:100%;height:100%;object-fit:contain;object-position:top center;background:#fff" alt=""></div>')
    return out + "</div>"


@block("stat-rail", doc="Vertical stack of big figures with labels.", props={"items": "[{n, l}]"})
def stat_rail(b, ctx):
    return ('<div class="rail" style="justify-content:center;gap:32px">' + "".join(
        f'<div class="stat"><div class="n">{s["n"]}</div><div class="l">{s["l"]}</div></div>' for s in b["items"]) + "</div>")


@block("icon-label", doc="Icon with a short label beneath; opacity dims it (for planned or optional roles).",
       props={"icon": "icon", "size": "px", "label": "string", "opacity": "0 to 1"})
def icon_label(b, ctx):
    return (f'<div style="text-align:center;opacity:{b.get("opacity", 1)}">{C.ic(b["icon"], b.get("size", 110))}'
            f'<div class="big" style="font-size:20px;margin-top:8px">{b["label"]}</div></div>')


# ------------------------------------------------------------------ containers
@block("split", doc="Side-by-side container. children are blocks, `divider`, or `column`.", props={"style": "extra css", "children": "[blocks]"}, group="container")
def split(b, ctx):
    return f'<div class="split"{_st(b.get("style", ""))}>{render_blocks(b["children"], ctx)}</div>'


@block("column", doc="Vertical container.", props={"style": "css", "children": "[blocks]"}, group="container")
def column(b, ctx):
    return f'<div{_st(b.get("style", ""))}>{render_blocks(b["children"], ctx)}</div>'


@block("divider", doc="Thin vertical rule inside a split.", props={}, group="container")
def divider(b, ctx):
    return '<div class="vdiv"></div>'


@block("html", doc="Escape hatch for one-off markup inside a block list.", props={"html": "html"}, group="container")
def html_block(b, ctx):
    return b["html"]
