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
  ey:I('M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z'),
  up:I('M6 15l6-6 6 6'),
  dl:I('M12 4v11M7 11l5 5 5-5M5 20h14')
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
  const b=(p,t,ic)=>'<button class="nv" data-p="'+p+'" title="'+esc(t)+'">'+ICONS[ic]+'</button>';
  el.innerHTML=(o.back?'<a class="bk" href="/" title="Back to the studio library">'+ICONS.back+'Studio</a><i class="sep"></i>':'')
   +b('prev','Previous','pv')+'<span class="cur"></span><div class="trk" data-p="seek"><b></b></div><span class="tot"></span>'+b('next','Next','nx')
   +'<i class="sp"></i><button class="tx" data-p="sec">'+esc(o.menuLabel||'Sections')+ICONS.up+'</button>'+b('fs','Full screen (F)','fs')
   +(o.extras||[]).map(x=>b(x.p,x.title,x.icon)).join('');
  return el;
 }
 function setLabel(btn,t){const n=Array.from(btn.childNodes).find(n=>n.nodeType===3&&n.nodeValue.trim());if(n)n.nodeValue=t;}
 return {ICONS:ICONS,build:build,buildPresent:buildPresent,setLabel:setLabel};
})();
