"""Shared building blocks used by layouts. Pure functions that return HTML strings.

Nothing here knows about a particular deck or brand: colours come from CSS variables
defined by the theme, icons from icons.json, images from the deck's assets folder.
"""
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = json.load(open(os.path.join(_HERE, "icons.json")))
ICON_COLOUR = "#073763"  # set from the theme by build.configure()


def configure(theme):
    global ICON_COLOUR
    ICON_COLOUR = theme.get("icon_navy", ICON_COLOUR)


def icon_names():
    return sorted(ICONS)


def ic(name, size=64, bg="#DBE9F5"):
    """Round icon badge. Sizes 70 to 100 are enlarged (house rule carried over from the original deck)."""
    if 70 <= size <= 100:
        size = int(size * 1.45)
    inner = ICONS[name].replace("NAVY", ICON_COLOUR)
    return (f'<div class="ic" style="width:{size}px;height:{size}px;background:{bg}">'
            f'<svg viewBox="0 0 48 48" width="{size*0.58:.0f}" height="{size*0.58:.0f}" fill="{ICON_COLOUR}">{inner}</svg></div>')


def logo(name, h=44):
    return f'<img class="logo" src="assets/{name}.png" style="height:{h}px;width:{h}px;border-radius:{h//5}px" alt="">'


def img(name, h=None, w=None, cls="logo", style=""):
    st = (f"height:{h}px;" if h else "") + (f"width:{w}px;" if w else "") + style
    return f'<img class="{cls}" src="assets/{name}.png" style="{st}" alt="">'


def li(items):
    return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"


def mark(t):
    return f'<div class="tilemark">{t}</div>'


def tile(icon, head, sub="", size=128, cls="", style=""):
    s = f'<div class="card pillar {cls}" style="{style}">{ic(icon, size)}<h3 style="color:var(--navy)">{head}</h3>'
    if sub:
        s += f'<div class="lead" style="color:var(--grey-text);font-size:20px">{sub}</div>'
    return s + "</div>"


def rowcard(cols, headers, rows, groups=None, aligns=None):
    tpl = f"grid-template-columns:{cols}"
    out = f'<div class="rc"><div class="hd" style="{tpl}">' + "".join(f"<div>{h}</div>" for h in headers) + "</div>"
    for r in rows:
        cells = ""
        for k, c in enumerate(r):
            cls = "l" if aligns and aligns[k] == "l" else ""
            cells += f'<div class="{cls}">{c}</div>'
        out += f'<div class="row" style="{tpl}">{cells}</div>'
    return out + "</div>"


def dtable(headers, rows, first_bold=True, left=()):
    t = '<table class="dt"><tr>' + "".join(f"<th>{h}</th>" for h in headers) + "</tr>"
    for r in rows:
        t += "<tr>"
        for k, c in enumerate(r):
            cls = ("h " if (k == 0 and first_bold) else "") + ("l" if k in left else "")
            t += f'<td class="{cls.strip()}">{c}</td>'
        t += "</tr>"
    return t + "</table>"


def numbered_dot(n, size=48):
    """Navy numbered circle used by contents, closing ask and similar lists."""
    return (f'<div style="flex:none;width:{size}px;height:{size}px;border-radius:50%;background:var(--navy);color:#fff;'
            f'font-family:var(--font-display);font-size:20px;display:flex;align-items:center;justify-content:center">{n}</div>')
