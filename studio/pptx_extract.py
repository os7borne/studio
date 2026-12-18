"""The script that runs inside the browser page for the PowerPoint export: it measures one slide and returns a flat, ordered list of
things to draw (shapes, text boxes, tables, charts, pictures) in slide pixels (1440 x 810). Kept apart from pptx_export.py so each is readable.

It reads what the browser actually laid out (rectangles, computed fonts, colours, borders, radii, shadows), so the PowerPoint slide has the
same geometry as the page. Anything it cannot express natively is returned as a picture request that the exporter fills in.
"""

EXTRACT = r"""
(() => {
const slide = document.querySelector('.slide.on');
if (!slide) return null;
const S = slide.getBoundingClientRect();
const cv = document.createElement('canvas').getContext('2d');
const out = [];
let nid = window.__pxn || 0, titled = false;
const stats = {pics: 0, svgs: 0, tables: 0, shapes: 0, texts: 0, shadows: 0, bgimg: 0, rotated: 0};

function color(c) {
  if (!c || c === 'transparent') return null;
  cv.fillStyle = '#000'; cv.fillStyle = c;
  const v = cv.fillStyle;
  if (v[0] === '#') return {c: v.slice(1).toUpperCase(), a: 1};
  const m = v.match(/rgba\(([^)]+)\)/); if (!m) return null;
  const p = m[1].split(',').map(parseFloat); if (p[3] === 0) return null;
  const h = n => ('0' + Math.round(n).toString(16)).slice(-2);
  return {c: (h(p[0]) + h(p[1]) + h(p[2])).toUpperCase(), a: p[3]};
}
const px = v => parseFloat(v) || 0;
const R = r => ({x: +(r.left - S.left).toFixed(2), y: +(r.top - S.top).toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2)});
const SKIP = el => el.matches('.nav,.back,.pbar,.pmenu,.edtb,.cpin,.ctp,.slp,#toast,script,style,noscript,[data-pxskip]');
const MEDIA = new Set(['img', 'svg', 'canvas', 'video']);

function splitTop(s) {
  const parts = []; let d = 0, cur = '';
  for (const ch of s) {
    if (ch === '(') d++;
    if (ch === ')') d--;
    if (ch === ',' && d === 0) { parts.push(cur.trim()); cur = ''; } else cur += ch;
  }
  if (cur.trim()) parts.push(cur.trim());
  return parts;
}
function parseGrad(bi) {
  const m = bi.match(/^linear-gradient\((.*)\)$/s); if (!m) return null;
  const parts = splitTop(m[1]); let ang = 180, i = 0;
  if (/^-?[\d.]+deg$/.test(parts[0])) { ang = parseFloat(parts[0]); i = 1; }
  else if (/^to /.test(parts[0])) {
    const t = parts[0].slice(3).trim();
    ang = ({'top': 0, 'right': 90, 'bottom': 180, 'left': 270, 'top right': 45, 'right top': 45, 'bottom right': 135, 'right bottom': 135,
            'bottom left': 225, 'left bottom': 225, 'top left': 315, 'left top': 315})[t];
    if (ang === undefined) return null; i = 1;
  }
  const stops = [];
  for (const p of parts.slice(i)) {
    const mm = p.match(/^(.*?)(?:\s+(-?[\d.]+)%)?$/); const c = color(mm[1].trim()); if (!c) return null;
    stops.push({c: c.c, a: c.a, p: mm[2] === undefined ? null : parseFloat(mm[2])});
  }
  if (stops.length < 2) return null;
  stops.forEach((s, k) => { if (s.p === null) s.p = Math.round(100 * k / (stops.length - 1)); });
  return {ang, stops};
}
function parseShadow(v) {
  if (!v || v === 'none') return null;
  const first = splitTop(v)[0]; if (/inset/.test(first)) return null;
  const col = first.match(/(rgba?\([^)]*\)|#[0-9a-f]{3,8})/i); const c = col ? color(col[1]) : null; if (!c) return null;
  const nums = first.replace(col[1], '').trim().split(/\s+/).map(parseFloat).filter(n => !isNaN(n));
  if (nums.length < 2) return null;
  return {c: c.c, a: c.a, x: nums[0], y: nums[1], b: nums[2] || 0};
}
function radiusPx(cs, r) {
  return ['borderTopLeftRadius', 'borderTopRightRadius', 'borderBottomRightRadius', 'borderBottomLeftRadius'].map(k => {
    const v = cs[k].split(' ')[0]; return v.endsWith('%') ? parseFloat(v) / 100 * Math.min(r.width, r.height) : px(v);
  });
}
function isRotated(cs) {
  if (cs.transform === 'none') return false;
  const m = cs.transform.match(/matrix\(([^)]+)\)/); if (!m) return true;
  const p = m[1].split(',').map(parseFloat); return Math.abs(p[1]) > 0.001 || Math.abs(p[2]) > 0.001;
}

function pic(el, r, o) {
  const id = ++nid; el.setAttribute('data-pxid', id);
  const it = Object.assign({k: 'pic', id}, R(r), {svg: el.tagName.toLowerCase() === 'svg'}, o || {});
  it.alt = el.getAttribute('aria-label') || el.getAttribute('alt') || '';
  out.push(it); stats.pics++; if (it.svg) stats.svgs++;
}

function paintBox(el, cs, r) {
  const bg = color(cs.backgroundColor), bi = cs.backgroundImage;
  let grad = null, own = false;
  if (bi && bi !== 'none') {
    grad = parseGrad(bi);
    const bs = cs.backgroundSize.trim();
    if (!grad || !(bs === 'auto' || bs === 'auto auto' || bs === '100% 100%' || bs === 'cover' && false)) { grad = null; own = true; }   // a sized or repeated background is drawn as a picture
  }
  const sides = ['Top', 'Right', 'Bottom', 'Left'].map(sd => {
    const w = px(cs['border' + sd + 'Width']), st = cs['border' + sd + 'Style'], c = color(cs['border' + sd + 'Color']);
    return (w > 0 && st !== 'none' && st !== 'hidden' && c) ? {w, c: c.c, a: c.a, st} : null;
  });
  const sh = parseShadow(cs.boxShadow);
  if (!bg && !grad && !own && !sides.some(Boolean) && !sh) return;
  if (r.width < 1 || r.height < 1) return;
  const rad = radiusPx(cs, r), mx = Math.max.apply(null, rad), mn = Math.min(r.width, r.height);
  let geom = 'rect', adj = 0;
  if (mx > 0.5) {
    if (mx >= mn / 2 - 0.5 && Math.abs(r.width - r.height) < 2) geom = 'ellipse';
    else { geom = 'roundRect'; adj = Math.min(0.5, mx / mn); }
  }
  const uniform = sides.every(Boolean) && sides.every(s => s.w === sides[0].w && s.c === sides[0].c && s.st === sides[0].st);
  if (own) { stats.bgimg++; pic(el, r, {self: true}); }
  const it = Object.assign({k: 'shape', geom, adj}, R(r));
  if (!own) it.fill = grad ? {grad} : (bg ? {c: bg.c, a: bg.a} : null);
  if (uniform) it.line = {w: sides[0].w, c: sides[0].c, a: sides[0].a, dash: sides[0].st === 'dashed' ? 'dash' : sides[0].st === 'dotted' ? 'sysDot' : null};
  if (sh) { it.shadow = sh; stats.shadows++; }
  if (!own && (it.fill || it.line || it.shadow)) { out.push(it); stats.shapes++; }
  if (!uniform) {
    const b = R(r);
    const edge = (s, x, y, w, h) => { if (s) { out.push({k: 'shape', geom: 'rect', adj: 0, x, y, w, h, fill: {c: s.c, a: s.a}}); stats.shapes++; } };
    edge(sides[0], b.x, b.y, b.w, sides[0] && sides[0].w);
    edge(sides[2], b.x, b.y + b.h - (sides[2] ? sides[2].w : 0), b.w, sides[2] && sides[2].w);
    edge(sides[3], b.x, b.y, sides[3] && sides[3].w, b.h);
    edge(sides[1], b.x + b.w - (sides[1] ? sides[1].w : 0), b.y, sides[1] && sides[1].w, b.h);
  }
}

function fam(pcs) { return (pcs.fontFamily.split(',')[0] || '').trim().replace(/^["']|["']$/g, ''); }
function runOf(t, pcs, pn) {
  const c = color(pcs.color) || {c: '000000', a: 1};
  const deco = pcs.textDecorationLine || '';
  const a = pn.closest && pn.closest('a[href]');
  const va = pcs.verticalAlign;
  return {t, f: fam(pcs), s: +px(pcs.fontSize).toFixed(2), b: (parseInt(pcs.fontWeight) || 400) >= 600, i: pcs.fontStyle === 'italic',
          u: deco.indexOf('underline') >= 0, st: deco.indexOf('line-through') >= 0, c: c.c, ca: c.a,
          ls: pcs.letterSpacing === 'normal' ? 0 : px(pcs.letterSpacing),
          href: a && /^(https?:|mailto:)/.test(a.getAttribute('href') || '') ? a.getAttribute('href') : null,
          sup: va === 'super' || pn.tagName === 'SUP', sub: va === 'sub' || pn.tagName === 'SUB'};
}
function xform(t, tt) {
  if (tt === 'uppercase') return t.toUpperCase();
  if (tt === 'lowercase') return t.toLowerCase();
  if (tt === 'capitalize') return t.replace(/\b(\p{L})/gu, m => m.toUpperCase());
  return t;
}
function runsOf(nodes, outR) {
  for (const n of nodes) {
    if (n.nodeType === 3) {
      const pcs = getComputedStyle(n.parentNode); let t = n.nodeValue;
      if (!pcs.whiteSpace.startsWith('pre')) t = t.replace(/[ \t\r\n\f]+/g, ' ');
      t = xform(t, pcs.textTransform); if (!t) continue;
      outR.push(runOf(t, pcs, n.parentNode));
    } else if (n.nodeType === 1) {
      if (n.tagName === 'BR') outR.push({br: 1});
      else if (getComputedStyle(n).display !== 'none') runsOf(n.childNodes, outR);
    }
  }
}
function tidy(runs) {
  const rs = runs.filter(x => x.br || x.t !== '');
  while (rs.length && !rs[0].br && /^\s*$/.test(rs[0].t)) rs.shift();
  while (rs.length && !rs[rs.length - 1].br && /^\s*$/.test(rs[rs.length - 1].t)) rs.pop();
  if (rs.length && !rs[0].br) rs[0].t = rs[0].t.replace(/^\s+/, '');
  if (rs.length && !rs[rs.length - 1].br) rs[rs.length - 1].t = rs[rs.length - 1].t.replace(/\s+$/, '');
  for (let k = 1; k < rs.length; k++) if (!rs[k].br && !rs[k - 1].br && /\s$/.test(rs[k - 1].t)) rs[k].t = rs[k].t.replace(/^\s+/, '');
  return rs.filter(x => x.br || x.t !== '');
}
function lineInfo(rects) {
  const rs = rects.filter(q => q.width > 0.2 && q.height > 0.2).sort((a, b) => a.top - b.top || a.left - b.left);
  const lines = [];
  for (const q of rs) {
    const L = lines[lines.length - 1];
    if (!L || q.top > L.bottom - 0.5 * q.height) lines.push({top: q.top, bottom: q.bottom, left: q.left, right: q.right});
    else { L.bottom = Math.max(L.bottom, q.bottom); L.left = Math.min(L.left, q.left); L.right = Math.max(L.right, q.right); }
  }
  return lines;
}
function alignOf(cs) {
  const a = cs.textAlign; return (a === 'center') ? 'ctr' : (a === 'right' || a === 'end') ? 'r' : (a === 'justify' ? 'just' : 'l');
}
function lineHeightPx(cs) { const l = cs.lineHeight; return l === 'normal' ? px(cs.fontSize) * 1.2 : px(l); }

function textGroup(el, cs, nodes, whole) {
  const runs = []; runsOf(nodes, runs);
  const rs = tidy(runs); if (!rs.length || !rs.some(x => !x.br)) return;
  const rg = document.createRange(); rg.setStartBefore(nodes[0]); rg.setEndAfter(nodes[nodes.length - 1]);
  const lines = lineInfo([...rg.getClientRects()]); if (!lines.length) return;
  const top = lines[0].top, bottom = lines[lines.length - 1].bottom;
  const ul = Math.min.apply(null, lines.map(l => l.left)), ur = Math.max.apply(null, lines.map(l => l.right));
  let x = ul, w = ur - ul;
  const er = el.getBoundingClientRect();
  if (whole && !/flex|grid/.test(cs.display)) {
    const pl = px(cs.paddingLeft) + px(cs.borderLeftWidth), pr = px(cs.paddingRight) + px(cs.borderRightWidth);
    x = er.left + pl; w = er.width - pl - pr;
  }
  const it = {k: 'text', x: +(x - S.left).toFixed(2), y: +(top - S.top).toFixed(2), w: +w.toFixed(2), h: +(bottom - top).toFixed(2),
              lines: lines.length, algn: alignOf(cs), lh: +lineHeightPx(cs).toFixed(2), runs: rs, title: false};
  const first = lines[0].left - ul;     // a wrapped line that starts left of the first: a hanging first line
  if (lines.length > 1 && first > 3 && it.algn === 'l') it.ind = +first.toFixed(2);
  if (!titled && el.classList.contains('title')) { it.title = true; titled = true; }
  out.push(it); stats.texts++;
}

function pseudo(el, cs, r, which) {
  const pc = getComputedStyle(el, which), ct = pc.content;
  if (!ct || ct === 'none' || ct === 'normal' || pc.display === 'none') return;
  const txt = ct.replace(/^["']|["']$/g, '').replace(/\\([0-9a-f]{1,6})\s?/gi, (m, h) => String.fromCodePoint(parseInt(h, 16)));
  if (txt.trim() && pc.position === 'absolute') {
    const c = color(pc.color) || {c: '000000', a: 1};
    const fs = px(pc.fontSize), lh = pc.lineHeight === 'normal' ? fs * 1.2 : px(pc.lineHeight);
    const left = pc.left === 'auto' ? 0 : px(pc.left), top = pc.top === 'auto' ? 0 : px(pc.top);
    out.push({k: 'text', x: +(r.left - S.left + left + px(cs.borderLeftWidth)).toFixed(2), y: +(r.top - S.top + top + px(cs.borderTopWidth)).toFixed(2),
              w: +(fs * 1.4 * txt.length).toFixed(2), h: +lh.toFixed(2), lines: 1, algn: 'l', lh: +lh.toFixed(2), title: false,
              runs: [{t: txt, f: fam(pc), s: +fs.toFixed(2), b: (parseInt(pc.fontWeight) || 400) >= 600, i: false,
                      u: false, st: false, c: c.c, ca: c.a, ls: 0, href: null, sup: false, sub: false}]});
    stats.texts++;
  } else if (!txt.trim() && pc.position === 'absolute' && px(pc.width) === 0 && px(pc.borderLeftWidth) > 0 && pc.borderLeftStyle === 'solid') {
    const col = color(pc.borderLeftColor); if (!col) return;
    const w = px(pc.borderLeftWidth), h = px(pc.borderTopWidth) + px(pc.borderBottomWidth);
    const right = pc.right === 'auto' ? 0 : px(pc.right), top = pc.top === 'auto' ? 0 : px(pc.top);
    out.push({k: 'shape', geom: 'triangle', rot: 90, adj: 0, x: +(r.right - S.left - right - w - (h - w) / 2).toFixed(2), y: +(r.top - S.top + top + (h - w) / 2).toFixed(2), w: h, h: w,
              fill: {c: col.c, a: col.a}});
    stats.shapes++;
  }
}

function buildTable(el, r, rows, cellsOf) {
  if (!rows.length) return false;
  if (rows.some(tr => cellsOf(tr).some(c => (c.rowSpan || 1) > 1 || c.querySelector('svg,img,.viz,canvas')))) return false;
  const edges = new Set();
  rows.forEach(tr => cellsOf(tr).forEach(c => { const q = c.getBoundingClientRect(); edges.add(+q.left.toFixed(1)); edges.add(+q.right.toFixed(1)); }));
  const xs = [...edges].sort((a, b) => a - b).filter((v, k, a) => k === 0 || v - a[k - 1] > 0.6);
  const cols = []; for (let k = 1; k < xs.length; k++) cols.push(+(xs[k] - xs[k - 1]).toFixed(2));
  const colAt = v => { let best = 0, d = 1e9; xs.forEach((e, k) => { if (Math.abs(e - v) < d) { d = Math.abs(e - v); best = k; } }); return best; };
  const trs = rows.map((tr, ri) => {
    const tq = tr.getBoundingClientRect(), rcs = getComputedStyle(tr);
    const nxt = ri < rows.length - 1 ? rows[ri + 1].getBoundingClientRect().top : tq.bottom;
    const rowB = sd => { const w = px(rcs['border' + sd + 'Width']), col = color(rcs['border' + sd + 'Color']); return (w > 0 && rcs['border' + sd + 'Style'] !== 'none' && col) ? {w, c: col.c, a: col.a} : null; };
    return {h: +Math.max(tq.height, nxt - tq.top).toFixed(2), cells: cellsOf(tr).map(c => {
      const q = c.getBoundingClientRect(), cs = getComputedStyle(c), c0 = colAt(q.left), c1 = colAt(q.right);
      const runs = []; runsOf(c.childNodes, runs);
      const bd = (sd, rowFallback) => { const w = px(cs['border' + sd + 'Width']), col = color(cs['border' + sd + 'Color']); return (w > 0 && cs['border' + sd + 'Style'] !== 'none' && col) ? {w, c: col.c, a: col.a} : (rowFallback || null); };
      const flex = /flex/.test(cs.display);
      const jc = cs.justifyContent, ai = cs.alignItems;
      const algn = flex ? ((jc === 'flex-end' || jc === 'end' || jc === 'right') ? 'r' : jc === 'center' ? 'ctr' : alignOf(cs) === 'ctr' ? 'ctr' : alignOf(cs)) : alignOf(cs);
      const va = flex ? (ai === 'center' ? 'ctr' : (ai === 'flex-end' || ai === 'end') ? 'b' : 't') : (cs.verticalAlign === 'middle' ? 'ctr' : cs.verticalAlign === 'bottom' ? 'b' : 't');
      return {c0, span: Math.max(1, c1 - c0), runs: tidy(runs), fill: color(cs.backgroundColor) || color(rcs.backgroundColor), algn, lh: +lineHeightPx(cs).toFixed(2), va,
              pad: [px(cs.paddingTop), px(cs.paddingRight), px(cs.paddingBottom), px(cs.paddingLeft)], b: [bd('Top', rowB('Top')), bd('Right'), bd('Bottom', rowB('Bottom')), bd('Left')]};
    })};
  });
  const fr = R(r); const th = trs.reduce((a, t) => a + t.h, 0); fr.h = +th.toFixed(2);
  out.push(Object.assign({k: 'table', cols, rows: trs}, fr)); stats.tables++;
  return true;
}
function table(el, r) { return buildTable(el, r, [...el.rows], tr => [...tr.cells]); }
function gridTable(el, r) {
  const rows = [...el.children];
  if (rows.length < 2 || !rows.every(x => (x.classList.contains('tr') || x.classList.contains('th')) && x.children.length && [...x.children].every(c => c.classList.contains('c')))) return false;
  return buildTable(el, r, rows, tr => [...tr.children]);
}

function walk(el) {
  if (SKIP(el)) return;
  const cs = getComputedStyle(el);
  if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < 0.02) return;
  const tag = el.tagName.toLowerCase(), r = el.getBoundingClientRect();
  const isSlide = el === slide;
  if (!isSlide && r.width > 0 && (r.right < S.left - 2 || r.left > S.right + 2 || r.bottom < S.top - 2 || r.top > S.bottom + 2)) return;
  if (tag === 'svg' || tag === 'canvas') { if (r.width >= 1 && r.height >= 1) pic(el, r); return; }
  if (tag === 'img') {
    const src = el.currentSrc || el.src || '';
    if (r.width >= 1 && r.height >= 1) pic(el, r, {raw: /^data:image\/(png|jpeg);/.test(src) && ['fill', 'none'].includes(cs.objectFit) ? src : null, nw: el.naturalWidth, nh: el.naturalHeight});
    return;
  }
  if (el.classList.contains('viz')) {
    const id = ++nid; el.setAttribute('data-pxid', id);
    let spec = null; try { spec = JSON.parse(el.dataset.spec); } catch (e) {}
    out.push(Object.assign({k: 'viz', id, spec, alt: (spec && spec.alt) || ''}, R(r))); return;
  }
  if (!isSlide && isRotated(cs)) { stats.rotated++; pic(el, r, {all: true}); return; }
  if (tag === 'table' && table(el, r)) return;
  if (!isSlide) paintBox(el, cs, r);
  if (!isSlide && gridTable(el, r)) return;
  pseudo(el, cs, r, '::before');
  const isText = n => {
    if (n.nodeType === 3) return true;
    if (n.nodeType !== 1) return false;
    const c = getComputedStyle(n), t = n.tagName.toLowerCase();
    return t === 'br' || (c.display === 'inline' && !MEDIA.has(t) && !n.querySelector('svg,img,.viz,canvas') &&
      Math.max(px(c.marginLeft), px(c.marginRight), px(c.paddingLeft), px(c.paddingRight)) < 3);
  };
  const kids = [...el.childNodes].filter(n => n.nodeType === 3 || (n.nodeType === 1 && getComputedStyle(n).display !== 'none' && !SKIP(n)));
  const whole = kids.every(isText);
  let group = [];
  const flush = () => { if (group.length) { textGroup(el, cs, group, whole); group = []; } };
  for (const n of kids) {
    if (n.nodeType === 3) { if (n.nodeValue.trim() || group.length) group.push(n); }
    else if (isText(n)) group.push(n);
    else { flush(); walk(n); }
  }
  flush();
  pseudo(el, cs, r, '::after');
}

const scs = getComputedStyle(slide);
const sbg = color(scs.backgroundColor), sgrad = scs.backgroundImage !== 'none' ? parseGrad(scs.backgroundImage) : null;
const head = {bg: sbg ? sbg.c : null, bgGrad: sgrad, bgImage: scs.backgroundImage !== 'none' && !sgrad, title: (slide.querySelector('.title') || {}).innerText || ''};
if (head.bgImage) pic(slide, slide.getBoundingClientRect(), {self: true, bg: true});
walk(slide);
window.__pxn = nid;
return {head, items: out, stats, w: S.width, h: S.height};
})()
"""

# one element as a picture: hide everything else, then clip to its rectangle
CAPTURE_PREP = r"""
((id, mode) => {
  let st = document.getElementById('pxcap');
  if (!st) { st = document.createElement('style'); st.id = 'pxcap';
    st.textContent = 'html[data-pxc],html[data-pxc] body{background:none!important}html[data-pxc] *{visibility:hidden!important}' +
      'html[data-pxc] [data-pxon],html[data-pxc] [data-pxon] *{visibility:visible!important}' +
      'html[data-pxc] [data-pxself]{visibility:visible!important}html[data-pxc] [data-pxself] *{visibility:hidden!important}';
    document.head.appendChild(st); }
  document.querySelectorAll('[data-pxon],[data-pxself]').forEach(e => { e.removeAttribute('data-pxon'); e.removeAttribute('data-pxself'); });
  if (mode === 'off') { document.documentElement.removeAttribute('data-pxc'); return 1; }
  const el = document.querySelector('[data-pxid="' + id + '"]'); if (!el) return null;
  el.setAttribute(mode === 'self' ? 'data-pxself' : 'data-pxon', '1');
  document.documentElement.setAttribute('data-pxc', '1');
  const r = el.getBoundingClientRect();
  return [r.left + scrollX, r.top + scrollY, r.width, r.height];
})
"""

# a standalone copy of an svg with the page's styles written onto it, so PowerPoint can draw it without the page's CSS
SVG_STANDALONE = r"""
((id) => {
  const el = document.querySelector('[data-pxid="' + id + '"]'); if (!el) return null;
  const svg = el.tagName.toLowerCase() === 'svg' ? el : el.querySelector('svg'); if (!svg) return null;
  const q = svg.getBoundingClientRect();
  const clone = svg.cloneNode(true);
  const A = [svg, ...svg.querySelectorAll('*')], B = [clone, ...clone.querySelectorAll('*')];
  const paint = ['fill', 'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray', 'opacity', 'fill-opacity', 'stroke-opacity'];
  const font = ['font-family', 'font-size', 'font-weight', 'font-style', 'text-anchor', 'letter-spacing', 'dominant-baseline'];
  const drop = [];
  for (let k = 0; k < A.length; k++) {
    const t = A[k].tagName.toLowerCase();
    if (t === 'style' || t === 'script' || t === 'foreignobject') { drop.push(B[k]); continue; }
    const cs = getComputedStyle(A[k]);
    const set = (p, skipDefault) => { const v = cs.getPropertyValue(p); if (v && !(skipDefault && v === skipDefault)) B[k].setAttribute(p, v); };
    if (t !== 'defs' && t !== 'lineargradient' && t !== 'stop') {
      paint.forEach(p => set(p, /opacity$/.test(p) ? '1' : null));
      if (t === 'text' || t === 'tspan') font.forEach(p => set(p, p === 'letter-spacing' ? 'normal' : null));
    }
    B[k].removeAttribute('class'); B[k].removeAttribute('style');
    [...B[k].attributes].forEach(a => { if (/^data-/.test(a.name) || /^on/i.test(a.name)) B[k].removeAttribute(a.name); });
  }
  drop.forEach(n => n.remove());
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  clone.setAttribute('width', q.width.toFixed(2)); clone.setAttribute('height', q.height.toFixed(2));
  if (!clone.getAttribute('viewBox')) clone.setAttribute('viewBox', '0 0 ' + q.width.toFixed(2) + ' ' + q.height.toFixed(2));
  return new XMLSerializer().serializeToString(clone);
})
"""
