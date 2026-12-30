/* The studio's bottom pill bar, shared by every kind of document (decks, docs, and whatever comes next).
   One place defines the icons, the back link and the button markup, so every document type looks and behaves the same.
   Styling is the .edtb rules in style.css.

   StudioPill.build(el, {back: true, items: [...]})
     items: 'sep'                         a divider
            '<span id="x"></span>'        any raw HTML (a status line, a counter)
            {id, label, icon, title, hidden}   a button; icon is a key of StudioPill.ICONS
            null / false                  skipped, so an item can be conditional
   StudioPill.setLabel(button, 'Done')    change a button's text without losing its icon or badge
*/
window.StudioPill=(function(){
 const I=d=>'<svg viewBox="0 0 24 24"><path d="'+d+'"/></svg>';
 const ICONS={
  back:I('M15 5l-7 7 7 7'),
  ed:I('M4 20h4L19 9l-4-4L4 16z'),
  cm:I('M4 5h16v11H9l-5 4z'),
  pl:I('M7 5l12 7-12 7z'),
  sv:I('M5 4h12l2 2v14H5zM8 4v5h7V4M8 20v-6h8v6'),
  rs:I('M4 9h10a5 5 0 010 10H8M4 9l4-4M4 9l4 4'),
  sl:I('M4 6h16M4 12h16M4 18h10'),
  ct:I('M4 5.5A1.5 1.5 0 015.5 4H11v16H5.5A1.5 1.5 0 014 18.5zM20 5.5A1.5 1.5 0 0018.5 4H13v16h5.5a1.5 1.5 0 001.5-1.5z'),
  pr:I('M7 9V4h10v5M7 17H5v-7h14v7h-2M7 14h10v6H7z'),
  ad:I('M12 5v14M5 12h14'),
  pv:I('M15 5l-7 7 7 7'),
  nx:I('M9 5l7 7-7 7'),
  fs:I('M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5'),
  x:I('M6 6l12 12M18 6L6 18'),
  ck:I('M5 12l5 5 9-10'),
  ey:I('M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z'),
  up:I('M6 15l6-6 6 6'),
  dl:I('M12 4v11M7 11l5 5 5-5M5 20h14'),
  ex:I('M12 15V4M7 9l5-5 5 5M5 15v5h14v-5')
 };
 const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 function item(x){
  if(!x)return '';
  if(x==='sep')return '<i class="sep"></i>';
  if(typeof x==='string')return x;
  return '<button id="'+esc(x.id)+'"'+(x.hidden?' style="display:none"':'')+(x.title?' title="'+esc(x.title)+'"':'')+'>'+(x.icon?ICONS[x.icon]:'')+esc(x.label||'')+'</button>';
 }
 function build(el,o){
  el.classList.add('edtb');
  el.innerHTML=(o.back?'<a class="bk" href="/" title="Back to the studio library">'+ICONS.back+'Studio</a><i class="sep"></i>':'')+o.items.map(item).join('');
  return el;
 }
 /* The view bar every document opens with (the "present" bar): Studio, previous, 01, a track, 12, next, a menu, full screen.
    o: {back, menuLabel, extras: [{p, icon, title}]}  extras are buttons specific to a kind of document (for a doc, Print). */
 function buildPresent(el,o){
  const b=(p,t,ic,c)=>'<button class="nv'+(c?' '+c:'')+'" data-p="'+p+'" title="'+esc(t)+'" aria-label="'+esc(t)+'">'+ICONS[ic]+'</button>';
  el.innerHTML=(o.back?'<a class="bk" href="/" title="Back to the studio library">'+ICONS.back+'Studio</a><i class="sep"></i>':'')
   +b('prev','Previous','pv')+'<span class="cur"></span><div class="trk" data-p="seek"><b></b></div><span class="tot"></span>'+b('next','Next','nx')
   +'<i class="sp"></i><button class="tx" data-p="sec">'+esc(o.menuLabel||'Sections')+ICONS.up+'</button>'+b('fs','Full screen (F)','fs')
   +(o.extras||[]).map(x=>b(x.p,x.title,x.icon,x.cls)).join('');
  return el;
 }
 function setLabel(btn,t){const n=Array.from(btn.childNodes).find(n=>n.nodeType===3&&n.nodeValue.trim());if(n)n.nodeValue=t;}
 /* The Export menu every kind of document shares. items: [{label, hint, href | fn}] or 'sep'.
    A href is downloaded; a fn is called (for Print or Save as PDF). Click the button again, press Esc or click elsewhere to close. */
 let xm=null,xa=null;
 function closeExport(){if(xm){xm.remove();xm=null;xa=null;}}
 function exportMenu(anchor,items){
  if(xm&&xa===anchor){closeExport();return;}
  closeExport();
  const m=document.createElement('div');m.className='xmenu';
  m.innerHTML=items.map((x,k)=>x==='sep'?'<hr>':'<a data-k="'+k+'"><b>'+esc(x.label)+'</b>'+(x.hint?'<span>'+esc(x.hint)+'</span>':'')+'</a>').join('');
  document.body.appendChild(m);
  const r=anchor.getBoundingClientRect(),w=m.offsetWidth;
  m.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left+r.width/2-w/2))+'px';m.style.bottom=(innerHeight-r.top+12)+'px';
  m.addEventListener('click',e=>{e.stopPropagation();const a=e.target.closest('[data-k]'),x=a&&items[+a.dataset.k];if(!x)return;closeExport();
   if(x.fn)x.fn();else if(x.href){const l=document.createElement('a');l.href=x.href;l.download='';document.body.appendChild(l);l.click();l.remove();}});
  xm=m;xa=anchor;
  setTimeout(()=>{document.addEventListener('click',function h(e){if(!xm||xm.contains(e.target)||anchor.contains(e.target)){if(xm)return;}closeExport();document.removeEventListener('click',h,true);},true);},0);
 }
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeExport();});
 /* Phones: a portrait phone (under 700px wide) or a phone held sideways get a one-row bar (CSS), a list sheet opened from the counter,
    a comment button, and comments as a bottom sheet. Editing stays on larger screens. A deck wires its own copy; docs and sheets call phone.init.
    o: {pb, title: 'Contents'|'Tabs', rows: () => [{g: 'group label'} | {n, t, k, cur}], pick: k => void, toggle: () => void, hint: 'text'} */
 const PHQ=window.matchMedia('(max-width:700px),(max-height:500px) and (pointer:coarse)');
 const phone={is:()=>PHQ.matches,
  init(o){
   document.body.classList.add('phui');
   const x=document.createElement('div'),s=document.createElement('div'),hint=document.createElement('div');
   x.className='pmsx';s.className='pms';s.setAttribute('role','dialog');s.setAttribute('aria-label',o.title);hint.className='pchint';hint.textContent=o.hint||'Tap to leave a comment';
   document.body.appendChild(x);document.body.appendChild(s);document.body.appendChild(hint);
   const close=()=>{s.style.display=x.style.display='none';};
   const open=()=>{let h='<div class="pmh"><b>'+esc(o.title)+'</b><button data-a="x" aria-label="Close the list">'+ICONS.x+'</button></div><div class="pml">';
    o.rows().forEach(r=>{h+=r.g?'<div class="pmg">'+esc(r.g)+'</div>':'<button class="pmr'+(r.cur?' cur':'')+'" data-k="'+esc(r.k)+'"><span class="pmn">'+esc(r.n==null?'':r.n)+'</span><span class="pmt">'+esc(r.t)+'</span>'+(r.cur?'<span class="pmk">'+ICONS.ck+'</span>':'')+'</button>';});
    s.innerHTML=h+'</div>';s.style.display=x.style.display='block';const c=s.querySelector('.cur');if(c)c.scrollIntoView({block:'center'});};
   s.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('button');if(!b)return;if(b.dataset.a==='x'){close();return;}if(b.dataset.k!=null){close();o.pick(b.dataset.k);}});
   x.addEventListener('click',e=>{e.stopPropagation();close();});
   o.pb.addEventListener('click',e=>{if(!PHQ.matches)return;
    if(e.target.closest('.cur,.tot')){e.stopPropagation();open();return;}
    if(e.target.closest('[data-p="cmt"]')){e.stopPropagation();o.toggle();}},true);
   if(window.visualViewport)visualViewport.addEventListener('resize',()=>{document.documentElement.style.setProperty('--kb',Math.max(0,innerHeight-visualViewport.height-visualViewport.offsetTop)+'px');});
   return {open:open,close:close,
    commenting(v){const b=o.pb.querySelector('[data-p="cmt"]');if(!b)return;b.classList.toggle('on',v);const g=b.querySelector('.badge');if(g)g.style.display=v?'none':'';},
    badge(n){const b=o.pb.querySelector('[data-p="cmt"]');if(!b)return;const g=b.querySelector('.badge');if(g)g.remove();if(n)b.insertAdjacentHTML('beforeend','<span class="badge"'+(document.body.classList.contains('commenting')?' style="display:none"':'')+'>'+n+'</span>');b.title='Comments, '+n+' open';}};
  },
  /* the comment popup as a bottom sheet: kinds of change become chips, and the thing being commented on scrolls clear of the sheet */
  cmpop(pop,sel,anchor){if(!PHQ.matches)return;const ch=document.createElement('div');ch.className='chips';
   ch.innerHTML=Array.from(sel.options).map(o=>'<button type="button"'+(o.selected?' class="on"':'')+'>'+esc(o.text)+'</button>').join('');
   ch.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;e.stopPropagation();sel.value=b.textContent;ch.querySelectorAll('button').forEach(z=>z.classList.toggle('on',z===b));});
   sel.after(ch);document.body.classList.add('cmsheet');
   setTimeout(()=>{if(!anchor||!anchor.getBoundingClientRect||!pop.isConnected)return;const r=anchor.getBoundingClientRect();if(r.bottom>innerHeight-pop.offsetHeight-12||r.top<60)anchor.scrollIntoView({block:'start'});},40);}
 };
 /* A colour palette popover: a titled panel with a "none" choice, a grid of swatches, recent colours and a hex box.
    o: {title, value, clearLabel, onPick(hex), onClear()} */
 const hsl=(h,s,l)=>{s/=100;l/=100;const a=s*Math.min(l,1-l),f=n=>{const k=(n+h/30)%12;return Math.round(255*(l-a*Math.max(-1,Math.min(k-3,9-k,1)))).toString(16).padStart(2,'0');};return('#'+f(0)+f(8)+f(4)).toUpperCase();};
 const PAL=[['#FFFFFF','#F1F5F9','#E2E8F0','#CBD5E1','#94A3B8','#64748B','#475569','#334155','#1E293B','#000000']].concat([[90,88],[85,76],[78,58],[74,44],[70,30]].map(sl=>[0,24,45,95,150,182,208,228,268,322].map(h=>hsl(h,sl[0],sl[1]))));
 let palEl=null,palOff=null;
 function closePalette(){if(palEl){palEl.remove();palEl=null;}if(palOff){document.removeEventListener('mousedown',palOff,true);document.removeEventListener('keydown',palOff,true);palOff=null;}}
 const recents=()=>{try{return JSON.parse(localStorage.getItem('studio_recent_colours')||'[]').filter(x=>/^#[0-9A-F]{6}$/.test(x)).slice(0,8);}catch(e){return[];}};
 const remember=v=>{try{localStorage.setItem('studio_recent_colours',JSON.stringify([v].concat(recents().filter(x=>x!==v)).slice(0,8)));}catch(e){}};
 function palette(anchor,o){
  closePalette();const cur=String(o.value||'').toUpperCase(),sw=v=>'<button type="button" class="cps'+(v===cur?' on':'')+'" data-c="'+v+'" style="background:'+v+'" title="'+v+'" aria-label="'+v+'"></button>',rec=recents();
  const p=document.createElement('div');p.className='clrpop';p.setAttribute('role','dialog');p.setAttribute('aria-label',o.title);
  p.innerHTML='<div class="cph">'+esc(o.title)+'</div><button type="button" class="cpn" data-a="n"><span class="cpx"></span>'+esc(o.clearLabel||'None')+'</button>'
   +'<div class="cpg">'+PAL.map(r=>r.map(sw).join('')).join('')+'</div>'
   +(rec.length?'<div class="cpl">Recent</div><div class="cpr">'+rec.map(sw).join('')+'</div>':'')
   +'<div class="cpl">Custom</div><div class="cphx"><i class="cpv" style="background:'+(/^#[0-9A-F]{6}$/.test(cur)?cur:'#FFFFFF')+'"></i><input type="text" maxlength="7" spellcheck="false" placeholder="#RRGGBB" value="'+(/^#[0-9A-F]{6}$/.test(cur)?cur:'')+'" aria-label="Hex colour"><button type="button" data-a="h">Apply</button></div>';
  document.body.appendChild(p);palEl=p;
  const r=anchor.getBoundingClientRect(),w=p.offsetWidth,h=p.offsetHeight;
  p.style.left=Math.max(8,Math.min(r.left,innerWidth-w-8))+'px';p.style.top=(r.bottom+8+h>innerHeight?Math.max(8,r.top-h-8):r.bottom+8)+'px';
  const pick=v=>{v=v.toUpperCase();remember(v);closePalette();o.onPick(v);},hx=p.querySelector('input');
  p.addEventListener('mousedown',e=>{if(e.target!==hx)e.preventDefault();});
  hx.addEventListener('input',()=>{const m=/^#?([0-9a-f]{6})$/i.exec(hx.value.trim());if(m)p.querySelector('.cpv').style.background='#'+m[1];});
  hx.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();p.querySelector('[data-a="h"]').click();}});
  p.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.c){pick(b.dataset.c);}else if(b.dataset.a==='n'){closePalette();o.onClear();}
   else if(b.dataset.a==='h'){const m=/^#?([0-9a-f]{6})$/i.exec(hx.value.trim());if(m)pick('#'+m[1]);else{hx.style.borderColor='#C0392B';hx.focus();}}});
  palOff=e=>{if(e.type==='keydown'){if(e.key==='Escape'){e.stopPropagation();closePalette();}return;}if(!p.contains(e.target)&&!anchor.contains(e.target))closePalette();};
  document.addEventListener('mousedown',palOff,true);document.addEventListener('keydown',palOff,true);
 }
 /* ---- the top tool bar: a light bar inside the edit frame, shared by every kind of document.
    StudioPill.toolbar({items: [...], onTool: (id, button) => ...}) builds #tbar and appends it to <body>.
      items: 'sep'                                a divider
             '<select id="x">...</select>'        any raw HTML (an app's own controls keep their own handlers)
             {id, tip, html, cls}                 a tool button; tip is its name, shown on hover
             {id, tip, label, menu: true}         a button with a drop-down arrow and a changing label
             {id, tip, options:[[value,label],...]}  a drop-down list; onTool(id, select, value) when it changes
             {id, tip, color:'#FFF2CC', glyph:'fill'|'text'}  a colour button with a swatch under its icon; open StudioPill.palette from onTool
             {id:'ask', tip, ask:true}            the Ask agent button: always in view at the right end; the app opens its comment box on what is selected
             any item may carry more:true to live in the More panel; when the window is narrow, the last tools move there by themselves
             any item may carry dom:'elementId' to give its element a page id (for an app's older handlers)
             {hint: 'text'}                       a quiet note at the right, shown while the bar is idle
    The returned element has: state(id, {on, dis, label, value (drop-down), color (swatch)}), idle(bool), enable(bool) (shows the bar in edit mode).
    StudioPill.toolbar.menu(anchor, [{k, label, cur}], onPick)   a small menu under a button; click the button again to close it
    StudioPill.toolbar.link(anchor, {href, removable, onApply(url or ''), onCancel, onError(msg)})   the link box; refuses unsafe addresses
    StudioPill.toolbar.pickImage({url, onDone(file name), onError(msg)})   choose a picture and upload it; uploadImage(file, o) does the same for one already in hand
    StudioPill.toolbar.close()  closes any menu or link box */
 const tbSvg=(d,w)=>'<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="'+(w||2)+'" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+d+'</svg>';
 const tbIcons={
  more:tbSvg('<circle cx="5" cy="12" r="1.3" fill="currentColor"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><circle cx="19" cy="12" r="1.3" fill="currentColor"/>'),
  paint:tbSvg('<path d="M5 4h13v5H5zM18 6.5h2.5V12H12v3"/><path d="M10.5 15h3v6h-3z"/>'),
  filter:tbSvg('<path d="M4 5h16l-6.2 7.4V19l-3.6-2v-4.6z"/>'),
  textbox:tbSvg('<path d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4"/><path d="M8.5 9V8h7v1M12 8v8M10.5 16h3"/>'),
  image:tbSvg('<rect x="3" y="4.5" width="18" height="15" rx="2.2"/><circle cx="8.5" cy="10" r="1.6"/><path d="m4 18 5.5-5 3.5 3 3-2.6 4.5 4"/>'),
  ask:tbSvg('<path d="M4 5h16v11H10l-5 4v-4H4z"/><path d="M12 7.6l.9 2 2 .9-2 .9-.9 2-.9-2-2-.9 2-.9z" fill="currentColor" stroke="none"/>'),
  chev:'<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
  bold:'<span class="g b">B</span>',italic:'<span class="g i">I</span>',underline:'<span class="g u">U</span>',
  link:tbSvg('<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1"/>'),
  ul:tbSvg('<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1" fill="currentColor"/><circle cx="4.5" cy="12" r="1" fill="currentColor"/><circle cx="4.5" cy="18" r="1" fill="currentColor"/>'),
  ol:tbSvg('<path d="M10 6h10M10 12h10M10 18h10"/><path d="M4 5l1.5-1v4M3.6 14.5c.4-.9 2.3-.9 2.3.4 0 .9-1.2 1.2-2.3 2.6H6M3.6 18.2h2.1l-1 1.1c.8-.1 1.4.3 1.4 1s-.7 1.1-1.5 1.1c-.5 0-.9-.1-1.2-.4"/>',1.6),
  clear:tbSvg('<path d="M5 5h14M12 5v6"/><path d="m4 20 8-8M12 20l8-8"/>'),
  wrap:tbSvg('<path d="M3 6h18M3 12h13a3 3 0 0 1 0 6h-4"/><path d="m14 15-2 3 2 3"/><path d="M3 18h5"/>'),
  undo:tbSvg('<path d="M4 9h10a5 5 0 010 10H8M4 9l4-4M4 9l4 4"/>'),
  strike:tbSvg('<path d="M4 12h16"/><path d="M16.5 7.2C16 5.6 14.3 4.6 12 4.6c-2.5 0-4.3 1.2-4.3 3.1 0 1.2.7 2 2.2 2.6"/><path d="M8 16.4c.4 1.7 2.2 2.9 4.4 2.9 2.7 0 4.4-1.3 4.4-3.2 0-.9-.4-1.6-1.2-2.1"/>'),
  sup:'<span class="g sp">x<sup>2</sup></span>',sub:'<span class="g sp">x<sub>2</sub></span>',
  hilite:tbSvg('<path d="m9 11-6 6v3h9l3-3"/><path d="m22 12-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4"/>'),
  indent:tbSvg('<path d="M3 5h18M11 10h10M11 14h10M3 19h18"/><path d="m3 9 3 3-3 3"/>'),
  outdent:tbSvg('<path d="M3 5h18M11 10h10M11 14h10M3 19h18"/><path d="m6 9-3 3 3 3"/>'),
  fill:tbSvg('<path d="m19 11-8-8-8.6 8.6a2 2 0 0 0 0 2.8l5.2 5.2c.8.8 2 .8 2.8 0L19 11Z"/><path d="m5 2 5 5"/><path d="M2 13h15"/><path d="M22 20a2 2 0 1 1-4 0c0-1.6 1.7-2.4 2-4 .3 1.6 2 2.4 2 4Z"/>'),
  redo:tbSvg('<path d="M20 9H10a5 5 0 000 10h6M20 9l-4-4M20 9l-4 4"/>')
 };
 let tbPop=null,tbPopKind='';
 function tbClose(){if(tbPop){tbPop.remove();tbPop=null;tbPopKind='';}}
 function tbPlace(p,x){const r=x.getBoundingClientRect();p.style.left=Math.max(8,Math.min(innerWidth-p.offsetWidth-8,r.left))+'px';p.style.top=(r.bottom+8)+'px';}
 document.addEventListener('mousedown',e=>{if(tbPop&&!e.target.closest('.tbpop,#tbar'))tbClose();if(!e.target.closest('#tbar .mpan,#tbar .mbtn,.tbpop,.clrpop'))tbMore(false);});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')tbMore(false);});
 function tbMore(v){const p=document.querySelector('#tbar .mpan');if(!p)return;p.classList.toggle('open',v);const b=document.querySelector('#tbar .mbtn');b.classList.toggle('on',v);b.setAttribute('aria-expanded',v?'true':'false');
  if(v){const t=b.parentNode.getBoundingClientRect(),r=b.getBoundingClientRect();p.style.left=Math.max(4,Math.min(r.left-t.left,t.width-p.offsetWidth-8))+'px';}}
 function toolbar(o){
  const tb=document.createElement('div');tb.id='tbar';
  const mark=(x,h)=>x&&x.more?h.replace(/^<(\w+)/,'<$1 data-more="1"'):h;
  tb.innerHTML=o.items.map(x=>mark(x,(()=>{
   if(!x)return '';if(x==='sep')return '<i></i>';if(typeof x==='string')return x;
   if(x.hint)return '<span class="hint">'+esc(x.hint)+'</span>';
   const a=' data-t="'+esc(x.id)+'"'+(x.tip?' data-tip="'+esc(x.tip)+'" aria-label="'+esc(x.tip)+'"':'');
   const d=x.dom?' id="'+esc(x.dom)+'"':'';
   if(x.ask)return '<button type="button" class="ask"'+d+a+'>'+tbIcons.ask+'<span>Ask agent</span></button>';
   if(x.options)return '<select'+d+' data-t="'+esc(x.id)+'"'+(x.tip?' title="'+esc(x.tip)+'" aria-label="'+esc(x.tip)+'"':'')+'>'+x.options.map(v=>'<option value="'+esc(v[0])+'">'+esc(v[1])+'</option>').join('')+'</select>';
   if(x.color!==undefined)return '<button type="button" class="clr"'+d+a+'>'+(x.glyph==='text'?'<b class="ta">A</b>':x.glyph==='hl'?tbIcons.hilite:tbIcons.fill)+'<i class="cb" style="background:'+esc(x.color)+'"></i></button>';
   if(x.menu)return '<button type="button" class="sel"'+d+a+'><span class="tl">'+esc(x.label||'')+'</span>'+tbIcons.chev+'</button>';
   return '<button type="button"'+(x.cls?' class="'+x.cls+'"':'')+d+a+'>'+(x.html||'')+'</button>';})())).join('');
  // the tools in order, then More, then what stays at the right: save status, the app's own group (.rg), the hint and Ask agent
  const right=[...tb.querySelectorAll(':scope>.hint,:scope>.rg,:scope>.ask')],tools=[...tb.children].filter(e=>!right.includes(e));
  const mb=document.createElement('button'),mp=document.createElement('div'),sv=document.createElement('span');
  mb.type='button';mb.className='mbtn';mb.dataset.tip='More tools';mb.setAttribute('aria-label','More tools');mb.innerHTML=tbIcons.more;mp.className='mpan';sv.className='svst';sv.setAttribute('role','status');sv.setAttribute('aria-live','polite');
  tb.append(mb,sv);['hint','rg','ask'].forEach(c=>right.filter(e=>e.classList.contains(c)).forEach(e=>tb.append(e)));tb.append(mp);
  const pinned=tools.filter(e=>e.dataset.more),flow=tools.filter(e=>!e.dataset.more);let shownN=-1,lastW=0;
  mb.addEventListener('click',()=>tbMore(!mp.classList.contains('open')));
  // keep as many tools on the bar as fit; the rest go to the front of the More panel, in the same order
  function fitTools(force){
   const w=tb.clientWidth;if(!w||(w===lastW&&!force))return;lastW=w;
   flow.forEach(e=>tb.insertBefore(e,mb));
   const wide=e=>{const c=getComputedStyle(e);return e.offsetWidth+parseFloat(c.marginLeft)+parseFloat(c.marginRight)+2;};
   const ask=tb.querySelector(':scope>.ask'),room=w-24-(ask?ask.offsetWidth+10:0)-(tb.querySelector(':scope>.rg')?170:0)-128-36;
   let used=0,n=0;for(const e of flow){used+=wide(e);if(used>room)break;n++;}
   while(n&&n<flow.length&&flow[n-1].tagName==='I')n--;
   flow.slice(0,n).forEach(e=>tb.insertBefore(e,mb));mp.append(...flow.slice(n),...pinned);
   if(n!==shownN){shownN=n;tbMore(false);}
   mb.style.display=mp.querySelector('button,select')?'':'none';
  }
  document.body.appendChild(tb);fitTools();tb.fit=fitTools;if(window.ResizeObserver)new ResizeObserver(()=>fitTools()).observe(tb);
  tb.addEventListener('mousedown',e=>{if(!e.target.closest('.tbpop,select,input'))e.preventDefault();});   // a tool must not take the text selection away
  tb.addEventListener('change',e=>{const l=e.target.closest('select[data-t]');if(l&&o.onTool)o.onTool(l.dataset.t,l,l.value);});
  tb.addEventListener('click',e=>{const b=e.target.closest('button[data-t]');if(!b||b.classList.contains('dis'))return;if(o.onTool)o.onTool(b.dataset.t,b);});
  tb.state=(id,s)=>{const b=tb.querySelector('[data-t="'+id+'"]');if(!b)return;if('on' in s)b.classList.toggle('on',!!s.on);if('dis' in s){b.classList.toggle('dis',!!s.dis);if(b.tagName==='SELECT')b.disabled=!!s.dis;}if('label' in s){const l=b.querySelector('.tl');if(l)l.textContent=s.label;}if('value' in s)b.value=s.value;if('color' in s){const c=b.querySelector('.cb');if(c)c.style.background=s.color;}};
  tb.idle=v=>tb.classList.toggle('idle',!!v);
  // Save status at the right end: 'saving', 'saved' (fades after a moment), 'dirty' (waiting for you to save), 'error'
  let svT=null;
  tb.saved=st=>{const e=tb.querySelector('.svst');clearTimeout(svT);e.className='svst'+(st?' '+st:'');
   e.textContent=st==='saving'?'Saving…':st==='saved'?'✓ Saved':st==='dirty'?'● Unsaved changes':st==='error'?'Not saved':'';
   if(st==='saved')svT=setTimeout(()=>{e.classList.add('fade');},2200);};
  tb.enable=v=>document.body.classList.toggle('tbon',!!v);
  return tb;
 }
 toolbar.icons=tbIcons;toolbar.close=tbClose;
 toolbar.menu=(anchor,items,onPick)=>{
  const was=tbPopKind==='menu';tbClose();if(was)return;
  const p=document.createElement('div');p.className='tbpop tbm';tbPop=p;tbPopKind='menu';
  p.innerHTML=items.map(i=>'<button type="button" data-k="'+esc(i.k)+'"'+(i.cur?' class="tbcur"':'')+'>'+esc(i.label)+'</button>').join('');
  document.body.appendChild(p);tbPlace(p,anchor);
  p.addEventListener('mousedown',e=>e.preventDefault());
  p.addEventListener('click',e=>{const b=e.target.closest('button[data-k]');if(b){tbClose();onPick(b.dataset.k);}});
 };
 /* Web, mail, phone, page-anchor and relative links only. An address with no scheme gets https:// in front. Returns the safe address, '' to remove, or null if refused. */
 const safeUrl=v=>{v=String(v||'').trim();if(!v)return '';if(!/^[a-z][a-z0-9+.-]*:|^#|^\.{0,2}\//i.test(v))v='https://'+v;return /^(https?:|mailto:|tel:|#|\/|\.\/|\.\.\/)/i.test(v)?v:null;};
 toolbar.safeUrl=safeUrl;
 // Text colour for the selected text in an editable element: opens the colour palette, then wraps the selection in <span style="color:#RRGGBB">
 // (hex, not rgb(), so the Word export reads it). 'Default colour' sets the block's own colour. o.onApply(hex) runs afterwards.
 const hexOf=c=>{const m=/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/.exec(c||'');return m?'#'+[m[1],m[2],m[3]].map(n=>(+n).toString(16).padStart(2,'0')).join('').toUpperCase():(/^#[0-9a-f]{6}$/i.test(c||'')?c.toUpperCase():'');};
 toolbar.textColor=function(btn,el,o){
  o=o||{};const bg=o.mode==='bg',s=getSelection();if(!s.rangeCount||s.isCollapsed||!el)return;
  const r=s.getRangeAt(0).cloneRange(),n=s.anchorNode,e=n&&(n.nodeType===1?n:n.parentElement),cur=hexOf(e&&getComputedStyle(e)[bg?'backgroundColor':'color']),base=hexOf(getComputedStyle(el).color);
  const prop=bg?'background-color':'color';
  const apply=v=>{
   el.focus();const ss=getSelection();ss.removeAllRanges();ss.addRange(r);
   document.execCommand('styleWithCSS',false,true);
   if(bg)document.execCommand('hiliteColor',false,v||'transparent');else document.execCommand('foreColor',false,v||base||'#000000');
   el.querySelectorAll('[style*="color"]').forEach(x=>{
    const c=hexOf(x.style[bg?'backgroundColor':'color']);
    if(!c){if(bg&&/transparent|rgba\(0, 0, 0, 0\)/.test(x.style.backgroundColor||'')){x.style.removeProperty('background-color');if(!x.getAttribute('style')&&x.tagName==='SPAN'){while(x.firstChild)x.parentNode.insertBefore(x.firstChild,x);x.remove();}}return;}
    x.style.removeProperty(prop);const rest=x.style.cssText;x.setAttribute('style',prop+':'+c+';'+rest);});
   if(!bg)el.querySelectorAll('font[color]').forEach(f=>{const sp=document.createElement('span');sp.setAttribute('style','color:'+(f.getAttribute('color')||''));while(f.firstChild)sp.appendChild(f.firstChild);f.replaceWith(sp);});
   document.execCommand('styleWithCSS',false,false);   // so Bold, Italic and the rest go back to plain <b> and <i> tags
   el.dispatchEvent(new Event('input',{bubbles:true}));if(o.onApply)o.onApply(v||(bg?'#FFFF00':base));};
  palette(btn,{title:bg?'Highlight':'Text colour',value:cur,clearLabel:bg?'No highlight':'Default colour',onPick:apply,onClear:()=>apply(null)});
 };
 // Pictures: send one to the item's assets folder. PNG, JPEG and GIF go as they are; other kinds, and very large ones, are redrawn first so exports can use them.
 const MAXPX=2400;
 toolbar.uploadImage=async function(file,o){
  try{
   if(!/^image\//.test(file.type)||file.type==='image/svg+xml')throw new Error('Choose a PNG, JPEG, GIF or WebP picture');
   const u=URL.createObjectURL(file),im=new Image();
   try{await new Promise((ok,no)=>{im.onload=ok;im.onerror=()=>no(new Error('That picture could not be read'));im.src=u;});}finally{setTimeout(()=>URL.revokeObjectURL(u),1000);}
   let body=file;const big=Math.max(im.naturalWidth,im.naturalHeight)/MAXPX;
   if(file.type!=='image/gif'&&(big>1||!/^image\/(png|jpeg)$/.test(file.type))){
    const c=document.createElement('canvas'),k=Math.max(1,big);c.width=Math.round(im.naturalWidth/k);c.height=Math.round(im.naturalHeight/k);c.getContext('2d').drawImage(im,0,0,c.width,c.height);
    body=await new Promise(ok=>c.toBlob(ok,file.type==='image/jpeg'?'image/jpeg':'image/png',.9));if(!body)throw new Error('That picture could not be read');}
   if(body.size>15*1024*1024)throw new Error('Pictures can be up to 15 MB');
   const r=await fetch(o.url+'?name='+encodeURIComponent(file.name||'image'),{method:'POST',headers:{'Content-Type':body.type||'application/octet-stream'},body:body}),j=await r.json().catch(()=>({}));
   if(!r.ok)throw new Error(j.error||'Picture not saved ('+r.status+')');
   await o.onDone(j.src);return j.src;
  }catch(e){if(o.onError)o.onError(e.message);return null;}
 };
 toolbar.pickImage=function(o){const i=document.createElement('input');i.type='file';i.accept='image/png,image/jpeg,image/gif,image/webp';i.style.display='none';i.className='tbfile';document.querySelectorAll('.tbfile').forEach(x=>x.remove());document.body.appendChild(i);
  i.onchange=()=>{const f=i.files[0];i.remove();if(f)toolbar.uploadImage(f,o);};i.click();};
 // Pasting a web address over selected text makes that text a link (returns true when it did)
 toolbar.pasteLink=function(e){const s=getSelection();if(!s.rangeCount||s.isCollapsed)return false;const t=((e.clipboardData&&e.clipboardData.getData('text/plain'))||'').trim();if(!/^(https?:\/\/|mailto:|www\.)\S+$/i.test(t))return false;const u=safeUrl(t);if(!u)return false;e.preventDefault();document.execCommand('createLink',false,u);return true;};
 toolbar.link=(anchor,o)=>{
  tbClose();const p=document.createElement('div');p.className='tbpop tblink';tbPop=p;tbPopKind='link';
  p.innerHTML='<input type="text" placeholder="Paste or type a link" spellcheck="false" aria-label="Link address"><button type="button" class="ap">Apply</button>'+(o.removable?'<button type="button" class="rm">Remove</button>':'');
  document.body.appendChild(p);tbPlace(p,anchor);
  const inp=p.querySelector('input');inp.value=o.href||'';inp.focus();inp.select();
  const apply=()=>{const u=safeUrl(inp.value);if(u===null){if(o.onError)o.onError('That kind of link is not allowed. Use a web, mail or phone link.');return;}tbClose();o.onApply(u);};
  inp.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();apply();}else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();tbClose();if(o.onCancel)o.onCancel();}});
  p.querySelector('.ap').onclick=apply;
  const rm=p.querySelector('.rm');if(rm)rm.onclick=()=>{tbClose();o.onApply('');};
 };
 return {ICONS:ICONS,build:build,buildPresent:buildPresent,setLabel:setLabel,exportMenu:exportMenu,closeExport:closeExport,phone:phone,palette:palette,closePalette:closePalette,toolbar:toolbar};
})();
