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
 return {ICONS:ICONS,build:build,buildPresent:buildPresent,setLabel:setLabel,exportMenu:exportMenu,closeExport:closeExport,phone:phone};
})();
