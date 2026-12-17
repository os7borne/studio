from . import layout
from .. import components as C


@layout("raw", doc="Escape hatch: the slide body is given as HTML. Use for one-off slides not yet turned into a layout.",
        props={"html": "string, the slide body; {{page:slide-id}} is replaced by that slide's page number"})
def raw(p, ctx):
    return {"body": p["html"]}


@layout("cover", kind="cover", doc="Title slide with background image, title, subtitle and a link to the contents.",
        props={"title": "html", "subtitle": "html", "link_text": "string", "link_to": "slide id",
               "background": {"color": "#hex", "image": "asset name without .png/.jpg, include extension"}})
def cover(p, ctx):
    bg = p["background"]
    return (f'<section class="slide cover" data-sid="cover" style="background:{bg["color"]}{(" url(assets/" + bg["image"] + ") center/cover") if bg.get("image") else ""}">\n'
            f'<div style="position:absolute;left:104px;top:105px;width:640px;font-family:var(--font-display);font-size:56px;line-height:1.12;color:#fff">{p["title"]}</div>\n'
            f'<div style="position:absolute;left:104px;top:335px;font-size:24px;font-style:italic;line-height:1.5;color:#fff">{p["subtitle"]}</div>\n'
            f'<a data-go="{ctx.page(p["link_to"])}" style="position:absolute;left:104px;top:425px;font-size:20px;color:#fff;border-bottom:1.5px solid #fff;padding-bottom:3px;cursor:pointer">{p["link_text"]}</a>\n'
            f'</section>')


@layout("summary", doc="Executive summary: one banner, one row per section with its page range, link to the annexure index. Page numbers are computed.",
        props={"banner": "html", "rows": "[{icon, section (section tag), text}]", "annex": "slide id of the annexure"})
def summary(p, ctx):
    body = f'<div class="banner" style="font-size:20px;padding:18px 24px;color:var(--ink)">{p["banner"]}</div>'
    body += '<div class="rc" style="gap:12px">'
    for r in p["rows"]:
        a, b = ctx.section_pages(r["section"])
        body += (f'<div class="row" data-go="{a}" style="grid-template-columns:90px 330px 1fr 150px;flex:1;max-height:none"><div>{C.ic(r["icon"],60,"#fff")}</div>'
                 f'<div class="l nm" style="color:var(--navy);letter-spacing:.4px">{r["section"]}</div><div class="l" style="font-size:20px">{r["text"]}</div>'
                 f'<div style="font-size:20px;color:#5a6676;white-space:nowrap">Pages {a}&ndash;{b}&nbsp;&nbsp;<span style="color:var(--blue);font-size:20px">&rarr;</span></div></div>')
    body += "</div>"
    body += (f'<div data-go="{ctx.page(p["annex"])}" style="align-self:flex-end;font-size:20px;color:var(--blue);border-bottom:1.5px solid var(--blue);'
             f'padding-bottom:2px;cursor:pointer;margin-top:2px">Full slide-by-slide index (Annexure) &rarr;</div>')
    return {"body": body}


@layout("section-index", doc="Slide-by-slide index grouped by section. Built entirely from the deck's sections and slide labels.",
        props={})
def section_index(p, ctx):
    body = '<div class="cards" style="grid-template-columns:repeat(5,1fr);gap:16px">'
    for n, sec in enumerate(ctx.sections, 1):
        a, b = ctx.section_pages(sec["tag"])
        body += (f'<div class="card" style="padding:18px 18px;gap:6px"><div style="display:flex;gap:10px;align-items:center;cursor:pointer;min-height:72px" data-go="{a}">'
                 f'<div style="flex:none;width:44px;height:44px;border-radius:50%;background:var(--navy);color:#fff;font-family:var(--font-display);font-size:20px;display:flex;align-items:center;justify-content:center">{n}</div>'
                 f'<h3 style="line-height:1.1;font-size:18px">{sec["name"]}</h3></div><div style="margin-top:8px">')
        for s in ctx.section_slides(sec["tag"]):
            body += f'<a class="lnk" data-go="{ctx.page(s["id"])}"><b>{ctx.page(s["id"])}</b>{s["label"]}</a>'
        body += "</div></div>"
    return {"body": body + "</div>"}


@layout("closing-ask", doc="Closing slide on a photo background: a card listing the asks as numbered rows.",
        props={"heading": "string", "asks": "[string]"})
def closing_ask(p, ctx):
    b = ('<div style="margin-top:auto;align-self:flex-start;width:620px;background:rgba(255,255,255,.93);border-radius:12px;padding:26px 30px;display:flex;flex-direction:column;gap:18px;box-shadow:var(--shadow-card)">'
         f'<div class="cap" style="color:var(--blue);font-weight:700">{p["heading"]}</div>')
    for k, t in enumerate(p["asks"], 1):
        b += f'<div style="display:flex;align-items:center;gap:18px">{C.numbered_dot(k)}<div style="font-size:20px;font-weight:700;color:var(--navy)">{t}</div></div>'
    return {"body": b + "</div>", "cls": "photo"}


@layout("blocks", doc="General slide: a vertical stack of blocks (banner, cards, steps, pills, tables, charts, diagrams...). Run `python3 -m studio blocks` for the list.",
        props={"blocks": "[block, ...]"})
def blocks_layout(p, ctx):
    from ..blocks import render_blocks
    return {"body": render_blocks(p["blocks"], ctx)}
