from . import layout
from .. import components as C


def _logos(names, size):
    if len(names) == 1:
        return C.logo(names[0], size)
    return '<div style="display:flex;gap:6px">' + "".join(C.logo(n, size) for n in names) + "</div>"


def _item(it):
    if isinstance(it, str):
        return f"<li>{it}</li>"
    if "logos" in it:
        return f'<li class="lg">{_logos(it["logos"], it.get("size", 56))}<div>{it["text"]}</div></li>'
    strip = it["strip"]
    return (f'<li>{it["text"]}<div style="margin-top:8px"><img src="assets/{strip["src"]}.png" alt="" '
            f'style="height:{strip.get("h", 22)}px;width:auto"></div></li>')


def _bullets(items):
    return '<ul class="rf-ul">' + "".join(_item(i) for i in items) + "</ul>"


def _compare_bars(c):
    def bar(side):
        col = "var(--pill-source-bg)" if side.get("tone") == "muted" else "var(--blue)"
        return (f'<div class="rf-cb"><div class="v">{side["value"]}</div><div class="bar" style="height:{side["height"]}px;background:{col}"></div>'
                f'<div class="m">{side["label"]}</div></div>')
    st = f' style="{c["mult_style"]}"' if c.get("mult_style") else ""
    return f'<div class="rf-chart">{bar(c["from"])}<div class="rf-x"><div{st}>{c["mult"]}</div><div class="ar"></div></div>{bar(c["to"])}</div>'


def _block(b):
    t = b["type"]
    if t == "bullets":
        return _bullets(b["items"])
    if t == "caption":
        return f'<div class="cap center" style="margin-top:10px">{b["text"]}</div>'
    if t == "compare-bars":
        return _compare_bars(b)
    raise ValueError(f"unknown case-study block '{t}'")


def _node(n):
    mark = f'<div class="rk">{C.ic(n["icon"], n.get("size", 64))}</div>' if "icon" in n else C.logo(n["logo"], n.get("size", 64))
    return f'<div class="rf-n"><div class="per">{n["when"]}</div>{mark}<div class="nm">{n["name"]}</div></div>'


def _foot(f):
    w = f' style="width:{f["who_width"]}px"' if f.get("who_width") else ""
    who = f'<div class="who"{w}><b>{f["head"]}</b><i>{f["sub"]}</i></div>'
    k = f["kind"]
    if k == "quote":
        return f'<div class="rf-card">{who}<div class="q">{f["text"]}</div></div>'
    if k == "timeline":
        tl = '<div class="rf-tl">' + '<div class="rf-ar"></div>'.join(_node(n) for n in f["nodes"]) + "</div>"
        return f'<div class="rf-card" style="padding:22px 28px">{who}{tl}</div>'
    if k == "triggers":
        trig = "".join(f'<div><span class="nn">{i+1}</span>{t}</div>' for i, t in enumerate(f["items"]))
        return f'<div class="rf-card" style="padding:30px 28px">{who}<div class="rf-trig">{trig}</div></div>'
    raise ValueError(f"unknown case-study foot '{k}'")


@layout("case-study", doc="Investment case study: logo and decision button, stage and terms pills, three headed columns, a foot card, a source note. "
        "Font sizes are fixed (headings 20, bullets 18, numerals 40): never enlarge them.",
        props={"top": {"logo": "asset name or null", "logo_size": 56, "button": {"text": "string", "tone": "default|negative"},
                       "pills": "[{kind: stage|value, text}]"},
               "align": "top|centre",
               "columns": "[{heading, blocks: [bullets{items} | caption{text} | compare-bars{from,to,mult}]}]  (3 columns)",
               "foot": "{kind: quote|timeline|triggers, head, sub, text|nodes|items}",
               "note": "optional source line"})
def case_study(p, ctx):
    t = p["top"]
    left = (C.logo(t["logo"], t.get("logo_size", 56)) if t.get("logo") else "")
    btn = t["button"]
    style = ' style="background:var(--pill-stage-fg)"' if btn.get("tone") == "negative" else ""
    left += f'<span class="btn"{style}>{btn["text"]}</span>'
    pills = "".join(f'<span class="pill p-{x["kind"]}">{x["text"]}</span>' for x in t["pills"])
    body = f'<div class="rf-top">{left}<span class="sp"></span>{pills}</div>'
    body += '<div class="rf-cols"' + (' style="align-content:start"' if p.get("align") == "top" else "") + ">"
    for col in p["columns"]:
        body += f'<div><div class="rf-h">{col["heading"]}</div>' + "".join(_block(b) for b in col["blocks"]) + "</div>"
    body += "</div>" + _foot(p["foot"])
    if p.get("note"):
        body += f'<div class="note">{p["note"]}</div>'
    return {"body": body}
