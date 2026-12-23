(()=>{
const D=DOCDATA,spec=D.spec,M=spec.meta;
const $=(s,r)=>(r||document).querySelector(s),$$=(s,r)=>[...(r||document).querySelectorAll(s)];
const PW=1240,PH=1754,PADT=110,PADB=110,GAP=18,FOOT=50,AVAIL=PH-PADT-PADB-FOOT;
const base=location.pathname.replace(/[^\/]*$/,''),api=base+'apply-ops';
const lib=(location.pathname.match(/^\/([^\/]+)\/[^\/]*$/)||[])[1];
let CUR=1,READ=false,EDIT=false,CAN=true,CANC=true,COMMENTING=false,COMMENTS=[],cmPop=null,cmHot=null;var PHU=null;
const esc=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
let tt;function toast(m){const t=$('#toast');t.textContent=m;t.classList.add('on');clearTimeout(tt);tt=setTimeout(()=>t.classList.remove('on'),2600);}
const blockOf=id=>spec.blocks.find(b=>b.id===id);

// Undo and Redo keep the whole block list as it was before each change (kept per tab, so a reload does not lose them)
const UNDO={get(k){try{return JSON.parse(sessionStorage.getItem(k)||'[]');}catch(e){return[];}},set(k,v){sessionStorage.setItem(k,JSON.stringify(v.slice(-30)));},
 push(){const u=UNDO.get('docUndo');u.push(spec.blocks);UNDO.set('docUndo',u);UNDO.set('docRedo',[]);},
 drop(){const u=UNDO.get('docUndo');u.pop();UNDO.set('docUndo',u);}};
let saveUI=()=>{};
async function send(ops,reload,noUndo){
 saveUI('saving');
 if(!noUndo&&ops.some(o=>o.op!=='meta'))UNDO.push();
 try{const r=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ops:ops})});
  const j=await r.json().catch(()=>({}));
  if(!r.ok){saveUI('error');if(!noUndo&&ops.some(o=>o.op!=='meta'))UNDO.drop();toast(j.error||('Not saved ('+r.status+')'));return false;}
  saveUI('saved');
  if(reload){
   // update the open page in place; reload only if the server's answer cannot be applied
   let ok=false;try{ok=patchBlocks(j,ops);}catch(e){ok=false;}
   if(!ok){sessionStorage.setItem('docY',String(scrollY));sessionStorage.setItem('docEdit',EDIT?'1':'');location.reload();}
  }
  return true;
 }catch(e){saveUI('error');if(!noUndo&&ops.some(o=>o.op!=='meta'))UNDO.drop();toast('Not saved: '+e.message);return false;}
}

// ---- the title block and the page flow
const title=document.createElement('div');title.className='blk dtitle';title.dataset.type='title';
title.innerHTML='<div class="dt1" data-m="title" data-ph="Title"></div><div class="dt2" data-m="subtitle" data-ph="Subtitle"></div><div class="dt3"><span data-m="author" data-ph="Author"></span><span data-m="date" data-ph="Date"></span></div><div class="rl"></div>';
$$('[data-m]',title).forEach(e=>{e.innerHTML=M[e.dataset.m]||'';});
const flow=$('#flow');flow.insertBefore(title,flow.firstChild);
const BLKS=$$('.blk',flow);

// Apply a block change to the page that is open, without reloading: swap in the blocks the server re-rendered, keep the rest, then
// paginate again and put the reader back where they were (on the block they just worked on, if it is still there).
function patchBlocks(j,ops){
 if(!j||!Array.isArray(j.spec_blocks)||!j.html)return false;
 const have=new Map(BLKS.filter(b=>b.dataset.bid).map(b=>[b.dataset.bid,b])),tpl=document.createElement('template'),next=[];
 for(const b of j.spec_blocks){
  let el;
  if(j.html[b.id]!==undefined){tpl.innerHTML=String(j.html[b.id]).trim();el=tpl.content.firstElementChild;if(!el)return false;}
  else{el=have.get(b.id);if(!el)return false;}   // nothing to patch from: the caller reloads
  next.push(el);
 }
 const fresh=next.filter(el=>!el.isConnected||j.html[el.dataset.bid]!==undefined);
 const o=ops&&ops[0],aid=o&&['move','replace'].includes(o.op)?o.id:null,anchor=aid&&have.get(aid),top=anchor&&anchor.isConnected?anchor.getBoundingClientRect().top:null,y=scrollY;
 const t=BLKS.find(b=>b.dataset.type==='title');
 fresh.forEach(el=>{if(j.html[el.dataset.bid]!==undefined)addCtl(el);});
 BLKS.length=0;if(t)BLKS.push(t);next.forEach(el=>BLKS.push(el));
 spec.blocks=j.spec_blocks;
 try{VIZ.renderAll(flow);}catch(e){}
 if(EDIT)fresh.forEach(el=>wire(el,true));
 paginate();
 const a=aid&&BLKS.find(b=>b.dataset.bid===aid);
 if(a&&top!==null)scrollTo(scrollX,scrollY+a.getBoundingClientRect().top-top);else scrollTo(scrollX,y);
 return true;
}
function addCtl(b){
 if(!b.dataset.bid)return;
 const c=document.createElement('div');c.className='ctl';
 c.innerHTML='<button data-a="up" data-tip="Move up" aria-label="Move up"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg></button><button data-a="down" data-tip="Move down" aria-label="Move down"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14"/><path d="m19 12-7 7-7-7"/></svg></button><i></i><button data-a="dup" data-tip="Duplicate" aria-label="Duplicate"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2.2"/><path d="M5 15V6.2A2.2 2.2 0 0 1 7.2 4H16"/></svg></button><i></i><button data-a="json" data-tip="Edit all settings" aria-label="Edit all settings"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h9"/><path d="M17 7h3"/><circle cx="15" cy="7" r="2"/><path d="M4 17h3"/><path d="M11 17h9"/><circle cx="9" cy="17" r="2"/></svg></button><i></i><button class="del" data-a="del" data-tip="Delete" aria-label="Delete"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16"/><path d="M10 11v6M14 11v6"/><path d="M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12"/><path d="M9 7V4h6v3"/></svg></button><i></i><button class="add" data-a="add" data-tip="Add a block after this" aria-label="Add a block after this"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14"/><path d="M5 12h14"/></svg><span>Add block</span></button>';
 b.appendChild(c);
}
BLKS.forEach(addCtl);
// Only the block under the pointer shows its bar and outline (one at a time); it stays a moment after the pointer leaves so the bar can be reached.
(function(){
 let hot=null,t=null;
 const set=b=>{if(b===hot)return;if(hot)hot.classList.remove('hot');hot=b;if(hot)hot.classList.add('hot');};
 document.addEventListener('pointermove',e=>{
  if(!document.body.classList.contains('editing')){set(null);return;}
  const b=e.target.closest&&e.target.closest('.blk');
  if(b&&b.dataset.bid){clearTimeout(t);set(b);}
  else if(hot&&!t)t=setTimeout(()=>{t=null;set(null);},250);
  if(b)clearTimeout(t),t=null;
 },{passive:true});
 document.addEventListener('pointerleave',()=>{clearTimeout(t);t=setTimeout(()=>{t=null;set(null);},250);});
 document.addEventListener('focusin',e=>{const b=e.target.closest&&e.target.closest('.blk');if(b&&b.dataset.bid){clearTimeout(t);t=null;set(b);}});
})();

function paginate(){
 const pages=$('#pages');
 // rebuilding the pages empties them for a moment, which makes the browser jump the scroll; remember the first block in view and put it back
 const y0=scrollY,vis=!READ&&BLKS.find(b=>b.dataset.bid&&b.isConnected&&b.getBoundingClientRect().bottom>0),vt=vis?vis.getBoundingClientRect().top:0;
 BLKS.forEach(b=>flow.appendChild(b));pages.innerHTML='';
 const hs=new Map(BLKS.map(b=>[b,b.offsetHeight]));
 const list=BLKS.filter(b=>b.dataset.type!=='pagebreak'||true);
 let cur=null,col=null,used=0;
 const newPage=()=>{cur=document.createElement('div');cur.className='sheet';col=document.createElement('div');col.className='col';cur.appendChild(col);pages.appendChild(cur);used=0;};
 newPage();
 list.forEach((b,i)=>{
  if(b.dataset.type==='pagebreak'){col.appendChild(b);newPage();return;}
  const h=hs.get(b);let need=h;
  const nx=list[i+1];
  if(b.dataset.type==='heading'&&nx&&nx.dataset.type!=='heading'&&nx.dataset.type!=='pagebreak')need+=GAP+Math.min(hs.get(nx),160);
  if(used>0&&used+need>AVAIL)newPage();
  col.appendChild(b);used+=h+GAP;
  if(h>AVAIL)b.dataset.tall='1';
 });
 const sheets=$$('.sheet',pages);
 // drop a trailing empty page left by a final page break
 const last=sheets[sheets.length-1];if(last&&!$$('.blk',last).length&&sheets.length>1)last.remove();
 const all=$$('.sheet',pages);
 all.forEach((s,i)=>{const f=document.createElement('div');f.className='foot';f.innerHTML='<span>'+(D.footer||'')+'</span><span>Page '+(i+1)+' of '+all.length+'</span>';s.appendChild(f);});
 fit();
 if(typeof renderPins==='function'&&COMMENTS.length)renderPins();
 CUR=Math.min(CUR,all.length);buildToc();updPg();
 if(!READ&&y0>0){if(vis&&vis.isConnected)scrollTo(scrollX,scrollY+vis.getBoundingClientRect().top-vt);else scrollTo(scrollX,y0);}
 const tall=BLKS.filter(b=>b.dataset.tall).length;if(tall&&EDIT)toast(tall+' block(s) are taller than a page and will be cut off');
}
function fit(){document.documentElement.style.setProperty('--z',(READ?Math.min((innerWidth-24)/PW,(innerHeight-24)/PH):Math.min(1,(innerWidth-32)/PW)).toFixed(4));}
addEventListener('resize',fit);

// ---- the bars, exactly as on a deck: it opens in view mode (the view bar); M switches to edit mode (the edit bar)
const STATIC=typeof STUDIO_STATIC!=='undefined';
const showBack=!STATIC&&!!lib&&!/[?&]embed/.test(location.search);
const bar=$('#bar');
const plain=s=>String(s).replace(/<[^>]+>/g,'');
let MODE='present';
StudioPill.build(bar,{back:showBack,items:['<span id="edst"></span>',
 {id:'addst',label:'Add at start',icon:'ad',hidden:1,title:'Add a block at the start'},'sep',
 {id:'ed',label:'Edit',icon:'ed',title:'Edit text, move and delete blocks (E)'},{id:'cm',label:'Comment',icon:'cm',title:'Add comments (C)'},showBack&&{id:'dl',icon:'ex',title:'Export'},'sep',
 {id:'vwbtn',label:'View',icon:'ey',title:'Switch to view mode (M)'}]});
$('#cm').insertAdjacentHTML('beforeend','<span class="badge" style="display:none"></span>');
const pb=document.createElement('div');pb.className='pbar';
StudioPill.buildPresent(pb,{back:showBack,menuLabel:'Contents',extras:STATIC?[{p:'pr',icon:'pr',title:'Print or save as PDF'}]:[{p:'cmt',icon:'cm',title:'Comments',cls:'mo'}].concat(showBack?[{p:'ex',icon:'ex',title:'Export'}]:[])});
document.body.appendChild(pb);
const pm=document.createElement('div');pm.className='pmenu';document.body.appendChild(pm);
const z2=n=>String(n).padStart(2,'0');
const pageCount=()=>$$('.sheet',$('#pages')).length;
// contents menu: the title, then every heading with its page
let TOC=[];
function buildToc(){
 TOC=[[plain(M.title||'Document'),1]];
 $$('.sheet',$('#pages')).forEach((s,i)=>$$('.blk[data-type="heading"]',s).forEach(h=>{const el=h.querySelector('[class^="dh"]')||h,t=(el.textContent||'').trim();if(t&&TOC.length<40)TOC.push([t,i+1]);}));
 pm.innerHTML=TOC.map((m,k)=>(k===1?'<hr>':'')+'<div data-pg="'+m[1]+'"><b>'+(k||'')+'</b>'+esc(m[0])+'<em>'+m[1]+'</em></div>').join('');
}
function updPg(){const t=pageCount();
 pb.querySelector('.cur').textContent=z2(CUR);pb.querySelector('.tot').textContent=z2(t);pb.querySelector('.trk b').style.width=(t?CUR/t*100:0)+'%';
 pb.querySelector('[data-p="prev"]').disabled=CUR<=1;pb.querySelector('[data-p="next"]').disabled=CUR>=t;
 let act=0;TOC.forEach((m,k)=>{if(m[1]<=CUR)act=k;});pm.querySelectorAll('div').forEach((d,k)=>d.classList.toggle('act',k===act));}
function showSheet(){$$('.sheet',$('#pages')).forEach((s,i)=>s.classList.toggle('cur',i===CUR-1));}
function goPage(n){n=Math.max(1,Math.min(pageCount(),n));if(READ){CUR=n;showSheet();updPg();return;}const s=$$('.sheet',$('#pages'))[n-1];if(s)s.scrollIntoView({behavior:'smooth',block:'start'});}
function trackPage(){if(READ)return;const mid=innerHeight*.4;let best=1,bd=1e9;$$('.sheet',$('#pages')).forEach((s,i)=>{const r=s.getBoundingClientRect(),d=(r.top<=mid&&r.bottom>=mid)?0:Math.min(Math.abs(r.top-mid),Math.abs(r.bottom-mid));if(d<bd){bd=d;best=i+1;}});if(best!==CUR){CUR=best;updPg();}}
addEventListener('scroll',trackPage,{passive:true});
PHU=StudioPill.phone.init({pb:pb,title:'Contents',hint:'Tap a paragraph, table or chart to leave a comment',toggle:()=>setCommenting(!COMMENTING),pick:k=>goPage(parseInt(k)),
 rows:()=>{let act=0;TOC.forEach((m,k)=>{if(m[1]<=CUR)act=k;});return TOC.map((m,k)=>({n:k||'',t:m[0],k:m[1],cur:k===act}));}});
pb.addEventListener('click',e=>{e.stopPropagation();const el=e.target.closest('[data-p]'),a=el&&el.dataset.p;if(!a)return;
 if(a==='prev')goPage(CUR-1);else if(a==='next')goPage(CUR+1);
 else if(a==='seek'){const r=el.getBoundingClientRect();goPage(Math.round((e.clientX-r.left)/r.width*(pageCount()-1))+1);}
 else if(a==='sec')pm.style.display=pm.style.display==='block'?'none':'block';
 else if(a==='fs')setRead(!READ);
 else if(a==='pr')print();
 else if(a==='ex')openExport(el);});
function openExport(el){StudioPill.exportMenu(el,[{label:'Word',hint:'.docx: real headings, lists, tables and charts you can edit',href:base+'export.docx'},{label:'PDF',hint:'.pdf: A4, drawn like the page',href:base+'export.pdf'},{label:'PNG images',hint:'.zip: one image per page',href:base+'export.png'},{label:'Print',hint:'Use the browser print dialog',fn:()=>print()},'sep',{label:'Markdown',hint:'.md: headings, lists and tables as text',href:base+'export.md'},{label:'Web page',hint:'.html: one file that opens anywhere',href:base+'export.html'}]);}
if($('#dl'))$('#dl').onclick=e=>{e.stopPropagation();openExport(e.currentTarget);};
pm.addEventListener('click',e=>{e.stopPropagation();const d=e.target.closest('[data-pg]');if(!d)return;pm.style.display='none';goPage(parseInt(d.dataset.pg));});
document.addEventListener('click',e=>{if(!pm.contains(e.target)&&!pb.contains(e.target))pm.style.display='none';},true);
let pbT=null;
function pbWake(){pb.classList.remove('idle');clearTimeout(pbT);pbT=setTimeout(()=>{if(pm.style.display==='block'||pb.matches(':hover')){pbWake();return;}pb.classList.add('idle');},3000);}
addEventListener('mousemove',e=>{if(MODE==='present'&&(e.clientY>innerHeight-170))pbWake();});
addEventListener('touchstart',()=>{if(MODE==='present')pbWake();},{passive:true});
// full screen: the doc one page at a time, fitted to the screen (a doc's version of a deck's full screen)
function setRead(on){
 if(on===READ)return;
 if(on&&MODE!=='present')setMode('present');
 READ=on;document.body.classList.toggle('reading',on);
 if(on){showSheet();scrollTo(0,0);try{const r=document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen();if(r&&r.catch)r.catch(()=>{});}catch(e){}}
 else{try{if(document.fullscreenElement)document.exitFullscreen();}catch(e){}$$('.sheet',$('#pages')).forEach(s=>s.classList.toggle('cur',false));const s=$$('.sheet',$('#pages'))[CUR-1];if(s)s.scrollIntoView({block:'start'});}
 fit();pbWake();
}
document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&READ)setRead(false);});
document.addEventListener('click',e=>{if(!READ||e.target.closest('.pbar,.pmenu'))return;goPage(CUR+(e.clientX<innerWidth*.3?-1:1));});
function setMode(m,force){
 if(m==='edit'&&StudioPill.phone.is())m='present';
 if(m===MODE&&!force)return;
 if(m==='edit'&&!(CAN||CANC)){toast('You can view this document but not edit or comment on it');return;}
 if(m==='edit'&&READ)setRead(false);
 MODE=m;try{if(!matchMedia('(prefers-reduced-motion:reduce)').matches&&innerWidth>700){var b=document.body;b.classList.add('glide');clearTimeout(window.__gl);window.__gl=setTimeout(function(){b.classList.remove('glide')},520);}}catch(e){}document.body.classList.toggle('mode-edit',m==='edit');document.body.classList.toggle('mode-present',m==='present');
 try{sessionStorage.setItem('docMode'+location.pathname,m);}catch(e){}
 if(m==='present'){if(EDIT)setEdit(false);if(COMMENTING)setCommenting(false);}
 else{pb.classList.remove('vis');pm.style.display='none';}
 updPg();if(m==='present')pbWake();
}
$('#vwbtn').onclick=()=>setMode('present');
$('#ed').onclick=()=>setEdit(!EDIT);
$('#cm').onclick=()=>setCommenting(!COMMENTING);
$('#addst').onclick=e=>menu(e.currentTarget,null);
let MODE0='present';try{MODE0=/mode=edit/.test(location.search)?'edit':(sessionStorage.getItem('docMode'+location.pathname)||'present');}catch(e){}
setMode('present',true);

function setEdit(on){
 if(on&&!CAN){toast('You can view this document but not edit it');return;}
 if(on&&MODE!=='edit')return;
 if(on&&COMMENTING)setCommenting(false);
 EDIT=on;document.body.classList.toggle('editing',on);$('#ed').classList.toggle('on',on);$('#addst').style.display=on?'':'none';
 $$('.blk',flow).concat($$('.blk',$('#pages'))).forEach(b=>wire(b,on));
 paginate();
}
function wire(b,on){
 const t=b.dataset.type,id=b.dataset.bid;
 if(t==='title'){$$('[data-m]',b).forEach(e=>{e.contentEditable=on?'true':'false';if(!on)e.removeAttribute('contenteditable');});return;}
 const f=D.editable[t];
 if(f){const el=t==='quote'?$('p',b):b.firstElementChild;if(el&&!el.classList.contains('ctl')){if(on)el.setAttribute('contenteditable','true'),el.dataset.f='html';else el.removeAttribute('contenteditable');}}
 if(D.lists.includes(t)){$$('li',b).forEach(li=>{if(on)li.setAttribute('contenteditable','true');else li.removeAttribute('contenteditable');});}
}

// ---- inline text edits
document.addEventListener('keydown',e=>{
 const el=e.target;if(!EDIT||!el.isContentEditable)return;
 if(e.key==='Enter'&&!el.closest('li')){e.preventDefault();el.blur();}
 if(e.key==='Escape')el.blur();
});
document.addEventListener('focusout',async e=>{
 const el=e.target;if(!EDIT||!el.isContentEditable)return;
 const clean=h=>h.replace(/<br\s*\/?>\s*$/i,'').replace(/&nbsp;/g,' ').trim();
 if(el.dataset.m){const k=el.dataset.m,v=clean(el.innerHTML);if(v===(M[k]||''))return;if(await send([{op:'meta',meta:{[k]:v}}])){M[k]=v;toast('Saved');}return;}
 const b=el.closest('.blk');if(!b||!b.dataset.bid)return;const cur=blockOf(b.dataset.bid);if(!cur)return;
 let nb=JSON.parse(JSON.stringify(cur));
 if(D.lists.includes(cur.type)){nb.items=$$('li',b).map(li=>clean(li.innerHTML)).filter(Boolean);if(JSON.stringify(nb.items)===JSON.stringify(cur.items))return;if(!nb.items.length){toast('A list needs at least one item. Use × to delete it.');return;}}
 else if(el.dataset.f==='html'){nb.html=clean(el.innerHTML);if(nb.html===cur.html)return;}
 else return;
 if(await send([{op:'replace',id:cur.id,block:nb}])){Object.assign(cur,nb);toast('Saved');paginate();}
});

// ---- top tool bar (edit mode): block type, text styles, link, lists and clear formatting for the text being edited.
// The bar itself is StudioPill.toolbar (shared by every kind of document); this wires its tools to the text.
(function(){
 const TBI=StudioPill.toolbar.icons;
 const KINDS=[['Paragraph','paragraph'],['Heading 1','h1'],['Heading 2','h2'],['Heading 3','h3'],['Quote','quote'],['Bulleted list','bullets'],['Numbered list','numbered']];
 const kindOf=b=>!b?null:b.type==='heading'?'h'+(b.level||2):['paragraph','quote','bullets','numbered'].includes(b.type)?b.type:null;
 const elOf=n=>n&&(n.nodeType===1?n:n.parentElement);
 const edEl=()=>{const s=getSelection();if(!s.rangeCount)return null;const e=elOf(s.anchorNode),el=e&&e.closest('[contenteditable="true"]');return el&&!tb.contains(el)?el:null;};
 const curBlock=()=>{const el=edEl(),b=el&&el.closest('.blk');return b&&b.dataset.bid?blockOf(b.dataset.bid):null;};
 const anchorIn=()=>{const s=getSelection(),e=s.rangeCount&&elOf(s.anchorNode);return e?e.closest('a'):null;};
 async function convert(kind){
  const cur=curBlock(),el=edEl();if(!cur||!el)return;const blk=el.closest('.blk');
  const t=h=>h.replace(/<br\s*\/?>\s*$/i,'').replace(/&nbsp;/g,' ').trim();
  const html=D.lists.includes(cur.type)?$$('li',blk).map(li=>t(li.innerHTML)).filter(Boolean).join('<br>'):t(el.innerHTML);
  const items=html.split(/<br\s*\/?>/i).map(s=>s.trim()).filter(Boolean);
  let nb;
  if(kind==='paragraph')nb={type:'paragraph',html:html};
  else if(/^h[123]$/.test(kind))nb={type:'heading',level:+kind[1],html:html};
  else if(kind==='quote')nb={type:'quote',html:html,by:cur.by||''};
  else nb={type:kind,items:items.length?items:['First point']};
  if(cur.align&&nb.html!==undefined)nb.align=cur.align;
  if(cur.indent&&(kind==='paragraph'||kind==='quote'))nb.indent=cur.indent;
  if(nb.html==='')nb.html=kind==='paragraph'?'Write here.':'New heading';
  await send([{op:'replace',id:cur.id,block:nb}],true);
 }
 // Undo: first the typing in the block you are in (the browser's own undo); otherwise the last change to the document
 const typed=()=>{const el=edEl(),b=el&&el.closest('.blk'),c=b&&b.dataset.bid&&blockOf(b.dataset.bid);if(!c||D.lists.includes(c.type))return false;return el.dataset.f==='html'&&el.innerHTML.replace(/<br\s*\/?>\s*$/i,'').trim()!==(c.html||'').trim();};
 async function undo(redo){
  if(typed()){document.execCommand(redo?'redo':'undo');sync();return;}
  const from=redo?'docRedo':'docUndo',to=redo?'docUndo':'docRedo',st=UNDO.get(from);if(!st.length){toast(redo?'Nothing to redo':'Nothing to undo');return;}
  const prev=st.pop(),other=UNDO.get(to);other.push(spec.blocks);UNDO.set(from,st);UNDO.set(to,other);
  if(!await send([{op:'blocks',blocks:prev}],true,true)){st.push(prev);other.pop();UNDO.set(from,st);UNDO.set(to,other);}
 }
 async function setIndent(d){
  const cur=curBlock();if(!cur||!['paragraph','quote'].includes(cur.type))return;
  const n=Math.max(0,Math.min(4,(cur.indent||0)+d));if(n===(cur.indent||0))return;
  const nb=JSON.parse(JSON.stringify(cur));if(n)nb.indent=n;else delete nb.indent;
  const el=edEl();if(el&&el.dataset.f==='html')nb.html=el.innerHTML.replace(/<br\s*\/?>\s*$/i,'').replace(/&nbsp;/g,' ').trim();
  await send([{op:'replace',id:cur.id,block:nb}],true);
 }
 async function setAlign(v){
  const cur=curBlock();if(!cur||!['paragraph','heading','quote'].includes(cur.type)||(cur.align||'left')===v)return;
  const nb=JSON.parse(JSON.stringify(cur));if(v==='left')delete nb.align;else nb.align=v;
  const el=edEl();if(el&&el.dataset.f==='html')nb.html=el.innerHTML.replace(/<br\s*\/?>\s*$/i,'').replace(/&nbsp;/g,' ').trim();   // keep what you have typed so far
  await send([{op:'replace',id:cur.id,block:nb}],true);
 }
 function linkBox(){
  const s=getSelection(),el=edEl();if(!el||!s.rangeCount)return;
  const r=s.getRangeAt(0).cloneRange(),a0=anchorIn();if(s.isCollapsed&&!a0)return;
  const back=()=>{if(!r.startContainer.isConnected||!el.contains(r.startContainer)){toast('Select the text again, then add the link');return false;}el.focus();const ss=getSelection();ss.removeAllRanges();ss.addRange(r);return true;};
  StudioPill.toolbar.link(tb.querySelector('[data-t="link"]'),{href:a0?a0.getAttribute('href')||'':'',removable:!!a0,onError:toast,
   onCancel:()=>{if(back())sync();},
   onApply:u=>{if(!back())return;if(!u)document.execCommand('unlink');else document.execCommand('createLink',false,u);sync();}});
 }
 const tb=StudioPill.toolbar({
  items:[{id:'undo',tip:'Undo',html:TBI.undo},{id:'redo',tip:'Redo',html:TBI.redo},'sep',{id:'type',tip:'Block type',label:'Paragraph',menu:true},'sep',
   {id:'bold',tip:'Bold (Ctrl B)',html:TBI.bold},{id:'italic',tip:'Italic (Ctrl I)',html:TBI.italic},{id:'underline',tip:'Underline (Ctrl U)',html:TBI.underline},{id:'strike',tip:'Strikethrough',html:TBI.strike},{id:'sup',tip:'Superscript',html:TBI.sup},{id:'sub',tip:'Subscript',html:TBI.sub},{id:'tcolor',tip:'Text colour',color:'#0F2038',glyph:'text'},{id:'hilite',tip:'Highlight',color:'#FFF2CC',glyph:'hl'},'sep',
   {id:'link',tip:'Link (Ctrl K)',html:TBI.link},'sep',
   {id:'align',tip:'Align the block',options:[['left','Left'],['center','Centre'],['right','Right']]},
   {id:'outdent',tip:'Decrease indent',html:TBI.outdent},{id:'indent',tip:'Increase indent',html:TBI.indent},
   {id:'ul',tip:'Bulleted list',html:TBI.ul},{id:'ol',tip:'Numbered list',html:TBI.ol},'sep',
   {id:'clear',tip:'Clear formatting',html:TBI.clear},
   {hint:'Press Edit (E) to change the text'}],
  onTool:(id,btn)=>{
   if(id==='bold'||id==='italic'||id==='underline'){document.execCommand(id);sync();}
   else if(id==='clear'){document.execCommand('removeFormat');document.execCommand('unlink');sync();}
   else if(id==='link')linkBox();
   else if(id==='strike'){document.execCommand('strikeThrough');sync();}
   else if(id==='sup'){document.execCommand('superscript');sync();}
   else if(id==='sub'){document.execCommand('subscript');sync();}
   else if(id==='hilite'){const el=edEl();if(el)StudioPill.toolbar.textColor(btn,el,{mode:'bg',onApply:c=>tb.state('hilite',{color:c})});}
   else if(id==='indent'||id==='outdent')setIndent(id==='indent'?1:-1);
   else if(id==='tcolor'){const el=edEl();if(el)StudioPill.toolbar.textColor(btn,el,{onApply:c=>tb.state('tcolor',{color:c})});}
   else if(id==='align')setAlign(btn.value);
   else if(id==='undo')undo(false);else if(id==='redo')undo(true);
   else if(id==='type'){const k=kindOf(curBlock());StudioPill.toolbar.menu(btn,KINDS.map(o=>({k:o[1],label:o[0],cur:o[1]===k})),convert);}
   else if(id==='ul'||id==='ol'){const k=id==='ul'?'bullets':'numbered';convert(kindOf(curBlock())===k?'paragraph':k);}
  }});
 function sync(){
  tb.enable(CAN);   // only where this person can edit
  const on=EDIT&&MODE==='edit',el=on?edEl():null,s=getSelection(),b=el?curBlock():null,k=kindOf(b),inA=el?anchorIn():null;
  tb.idle(!on);
  ['bold','italic','underline'].forEach(n=>{let v=false;try{v=!!(el&&document.queryCommandState(n));}catch(e){}tb.state(n,{dis:!el,on:v});});
  tb.state('clear',{dis:!el});
  ['strike','sup','sub'].forEach(n=>{let v=false;try{v=!!(el&&document.queryCommandState({strike:'strikeThrough',sup:'superscript',sub:'subscript'}[n]));}catch(e){}tb.state(n,{dis:!el,on:v});});
  tb.state('hilite',{dis:!(el&&!s.isCollapsed)});
  {const ok=b&&['paragraph','quote'].includes(b.type),n=(b&&b.indent)||0;tb.state('indent',{dis:!ok||n>=4});tb.state('outdent',{dis:!ok||n<=0});}
  tb.state('tcolor',{dis:!(el&&!s.isCollapsed)});tb.state('align',{dis:!(el&&b&&['paragraph','heading','quote'].includes(b.type)),value:(b&&b.align)||'left'});
  tb.state('undo',{dis:!(on&&(typed()||UNDO.get('docUndo').length))});tb.state('redo',{dis:!(on&&(UNDO.get('docRedo').length))});
  tb.state('link',{dis:!(el&&(!s.isCollapsed||inA)),on:!!inA});
  tb.state('ul',{dis:!k,on:k==='bullets'});tb.state('ol',{dis:!k,on:k==='numbered'});
  tb.state('type',{dis:!k,label:k?KINDS.find(x=>x[1]===k)[0]:(el?'Text':'Paragraph')});
 }
 document.addEventListener('selectionchange',sync);
 document.addEventListener('paste',e=>{if(EDIT&&edEl())StudioPill.toolbar.pasteLink(e);});
 document.addEventListener('input',()=>sync());
 new MutationObserver(sync).observe(document.body,{attributes:true,attributeFilter:['class']});
 document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!e.shiftKey&&!e.altKey&&e.key.toLowerCase()==='k'&&EDIT&&edEl()){e.preventDefault();if(!tb.querySelector('[data-t="link"]').classList.contains('dis'))linkBox();}});
 saveUI=tb.saved;
 sync();
})();

// ---- block buttons
function closeMenu(){$$('.menu').forEach(m=>m.remove());}
function menu(anchor,after){
 closeMenu();const m=document.createElement('div');m.className='menu';
 Object.keys(D.starters).forEach(k=>{const bt=document.createElement('button');bt.textContent=k==='callout'?'Callout':k[0].toUpperCase()+k.slice(1);bt.onclick=()=>{closeMenu();send([{op:'add',after:after,block:D.starters[k]}],true);};m.appendChild(bt);});
 const r=anchor.getBoundingClientRect();document.body.appendChild(m);
 m.style.left=Math.max(8,Math.min(innerWidth-300,r.left))+'px';m.style.top=(r.top>innerHeight/2?Math.max(8,r.top-m.offsetHeight-8):Math.min(innerHeight-260,r.bottom+6))+'px';
}
document.addEventListener('click',e=>{if(!e.target.closest('.menu')&&!e.target.closest('[data-a=add]')&&!e.target.closest('#addst'))closeMenu();});
function jsonEditor(b){
 const {id,...rest}=b;const ov=document.createElement('div');ov.className='modal';
 ov.innerHTML='<div><span>Edit this block ('+esc(b.type)+'). Change the settings, then Save.</span><textarea spellcheck="false"></textarea><span class="er" style="color:#c0392b"></span><span class="row"><button class="x">Cancel</button><button class="ok">Save</button></span></div>';
 document.body.appendChild(ov);const ta=$('textarea',ov);ta.value=JSON.stringify(rest,null,1);
 $('.x',ov).onclick=()=>ov.remove();
 $('.ok',ov).onclick=async()=>{let nb;try{nb=JSON.parse(ta.value);}catch(e){$('.er',ov).textContent='That is not valid JSON: '+e.message;return;}
  if(await send([{op:'replace',id:id,block:nb}],true))ov.remove();};
}
document.addEventListener('click',e=>{
 const bt=e.target.closest('.ctl button');if(!bt)return;e.preventDefault();
 const b=bt.closest('.blk'),id=b.dataset.bid,i=spec.blocks.findIndex(x=>x.id===id),a=bt.dataset.a;
 if(a==='up'){if(i>0)send([{op:'move',id:id,before:spec.blocks[i-1].id}],true);}
 else if(a==='down'){if(i<spec.blocks.length-1)send([{op:'move',id:id,after:spec.blocks[i+1].id}],true);}
 else if(a==='dup')send([{op:'dup',id:id}],true);
 else if(a==='del'){if(confirm('Delete this '+b.dataset.type+' block? You can get it back from History.'))send([{op:'delete',id:id}],true);}
 else if(a==='add')menu(bt,id);
 else if(a==='json')jsonEditor(spec.blocks[i]);
});


// ---- comments: pinned to a block, saved to comments.json (same file and shape the deck uses; agents read them with get_open_comments)
const TYPES=['Edit text','Add something','Delete something','Restructure','Other'];
function pageOf(b){const sh=b.closest('.sheet');return sh?$$('.sheet',$('#pages')).indexOf(sh)+1:1;}
function excerpt(b){const c=b.cloneNode(true);$$('.ctl,.cpin',c).forEach(x=>x.remove());return (c.textContent||'').trim().replace(/\s+/g,' ').slice(0,120);}
function cmPersist(){return fetch(base+'comments.json',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(COMMENTS,null,1)}).then(r=>{if(!r.ok)throw new Error(r.status===403?'You can view this document but not comment on it':'Not saved ('+r.status+')');toast('Comment saved');}).catch(e=>toast(e.message));}
function cmBlock(c){return c.blockId==='title'?title:$$('.blk',$('#pages')).concat($$('.blk',flow)).find(b=>b.dataset.bid===c.blockId)||null;}
function renderPins(){
 $$('.cpin').forEach(p=>p.remove());const cnt=new Map();let drift=false;
 COMMENTS.forEach(c=>{let b=cmBlock(c);const orphan=!b;if(orphan){b=title;c.orphan=true;}else if(c.orphan){delete c.orphan;drift=true;}
  const k=(cnt.get(b)||0);cnt.set(b,k+1);
  const pg=pageOf(b);if(c.page!==pg&&!orphan){c.page=pg;drift=true;}
  const p=document.createElement('div');p.className='cpin'+(c.status==='done'?' done':'');p.textContent=c.status==='done'?'✓':(k+1);
  p.style.top=(15+k*34)+'px';p.title=(orphan?'(original block was removed) ':'')+(c.status==='done'&&c.reply?'Implemented: '+c.reply+' | ':'')+c.text;
  p.addEventListener('click',e=>{e.stopPropagation();cmOpen(c,e.clientX,e.clientY);});b.appendChild(p);});
 const n=COMMENTS.filter(c=>c.status!=='done').length,bd=$('#cm .badge');bd.textContent=n;bd.style.display=n?'':'none';if(PHU)PHU.badge(n);
 if(drift&&CANC&&COMMENTS.length)cmPersist();
}
function cmClose(){if(cmPop){cmPop.remove();cmPop=null;}document.body.classList.remove('cmsheet');}
function cmOpen(c,cx,cy){
 cmClose();const pop=document.createElement('div');pop.className='cmpop';
 pop.style.cssText='left:'+Math.max(8,Math.min(cx+16,innerWidth-356))+'px;top:'+Math.max(8,Math.min(cy+16,innerHeight-330))+'px';
 pop.innerHTML='<div class="hd">Comment <span>'+(c.orphan?'original block removed':'page '+(c.page||1))+(c.target&&c.target.kind?' &middot; '+esc(c.target.kind):'')+'</span></div>'
  +'<select>'+TYPES.map(t=>'<option'+(t===c.type?' selected':'')+'>'+t+'</option>').join('')+'</select>'
  +'<textarea rows="4" placeholder="What should change? Be as specific as you like."></textarea>'
  +'<div class="bt"><button data-a="x">Cancel</button>'+(c.isNew?'':'<button class="dg" data-a="d">Delete</button><button data-a="m">'+(c.status==='done'?'Reopen':'Mark done')+'</button>')+'<button class="pri" data-a="s">Save</button></div>';
 if(c.reply){const rp=document.createElement('div');rp.className='rp';const lb=document.createElement('b');lb.textContent=(c.status==='done'?'IMPLEMENTED':'REPLY')+(c.replyAt?' · '+c.replyAt:'');rp.appendChild(lb);rp.appendChild(document.createTextNode(c.reply));pop.querySelector('.hd').after(rp);}
 const ta=pop.querySelector('textarea'),sel=pop.querySelector('select');ta.value=c.text;StudioPill.phone.cmpop(pop,sel,cmBlock(c)||title);
 pop.addEventListener('click',e=>{e.stopPropagation();const a=e.target.dataset&&e.target.dataset.a;if(!a)return;
  if(a==='s'){if(!ta.value.trim()){ta.focus();return;}c.text=ta.value.trim();c.type=sel.value;delete c.isNew;if(!COMMENTS.includes(c))COMMENTS.push(c);}
  else if(a==='d'){COMMENTS=COMMENTS.filter(x=>x!==c);}
  else if(a==='m'){c.status=c.status==='done'?'open':'done';}
  if(a!=='x'){cmPersist();renderPins();}cmClose();});
 document.body.appendChild(pop);cmPop=pop;if(!StudioPill.phone.is())ta.focus();
}
function setCommenting(v){
 if(v&&!CANC){toast('You can view this document but not comment on it');return;}
 if(v&&EDIT)setEdit(false);
 COMMENTING=v;document.body.classList.toggle('commenting',v);$('#cm').classList.toggle('on',v);if(PHU)PHU.commenting(v);
 if(!v){cmClose();if(cmHot){cmHot.classList.remove('cmhot');cmHot=null;}}
 toast(v?'Click a block to comment on it. Esc to finish':'');
}
$('#pages').addEventListener('mouseover',e=>{if(!COMMENTING)return;const b=e.target.closest('.blk');if(cmHot&&cmHot!==b)cmHot.classList.remove('cmhot');cmHot=b;if(b)b.classList.add('cmhot');});
$('#pages').addEventListener('click',e=>{
 if(!COMMENTING||e.target.closest('.cpin'))return;const b=e.target.closest('.blk');if(!b)return;e.preventDefault();
 const sel=String(getSelection()||'').trim().slice(0,200);const isT=b.dataset.type==='title',id=isT?'title':b.dataset.bid;
 const kind=b.querySelector('.viz')?'chart or diagram':(isT?'title block':b.dataset.type);
 const tg={kind:kind,text:excerpt(b)};if(sel)tg.selection=sel;
 cmOpen({id:Date.now().toString(36),blockId:id,title:excerpt(b).slice(0,80),page:pageOf(b),type:['paragraph','heading','quote','note','banner','bullets','numbered'].includes(b.dataset.type)||isT?'Edit text':'Other',text:'',target:tg,status:'open',isNew:true},e.clientX,e.clientY);
});
document.addEventListener('keydown',e=>{ // the same keys as a deck: M mode, E edit, C comment, F full screen, arrows turn pages, Esc leaves
 const t=e.target,typing=t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
 if(typing||e.metaKey||e.ctrlKey||e.altKey||document.querySelector('.modal'))return;
 const k=e.key.toLowerCase();
 if(k==='m'){setMode(MODE==='edit'?'present':'edit');e.preventDefault();}
 else if(k==='e'&&MODE==='edit'&&CAN){setEdit(!EDIT);e.preventDefault();}
 else if(k==='c'&&MODE==='edit'&&CANC&&!cmPop){setCommenting(!COMMENTING);e.preventDefault();}
 else if(k==='f'){setRead(!READ);e.preventDefault();}
 else if(e.key==='ArrowRight'&&!cmPop){goPage(CUR+1);e.preventDefault();}
 else if(e.key==='ArrowLeft'&&!cmPop){goPage(CUR-1);e.preventDefault();}
 else if(READ&&(e.key===' '||e.key==='PageDown'||e.key==='Enter'||e.key==='ArrowDown')){goPage(CUR+1);e.preventDefault();}
 else if(READ&&(e.key==='PageUp'||e.key==='Backspace'||e.key==='ArrowUp')){goPage(CUR-1);e.preventDefault();}
 else if(READ&&e.key==='Home'){goPage(1);e.preventDefault();}
 else if(READ&&e.key==='End'){goPage(pageCount());e.preventDefault();}
 else if(e.key==='Escape'&&READ){setRead(false);}
 else if(e.key==='Escape'&&EDIT&&!document.querySelector('.menu'))setEdit(false);
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&COMMENTING&&!cmPop)setCommenting(false);else if(e.key==='Escape'&&cmPop)cmClose();});
if(!STATIC)fetch(base+'comments.json',{credentials:'same-origin'}).then(r=>r.ok?r.json():[]).catch(()=>[]).then(j=>{COMMENTS=Array.isArray(j)?j:[];renderPins();});

// ---- go
(async()=>{
 if(STATIC){CAN=false;CANC=false;}else try{const r=await fetch('/api/me'+(lib?'?deck='+encodeURIComponent(lib):''),{credentials:'same-origin'});if(r.ok){const j=await r.json();if(j&&j.role){CAN=['editor','admin'].includes(j.role);CANC=CAN||j.role==='commenter';}}}catch(e){}
 if(!CAN)$('#ed').style.display='none';
 if(!CANC){$('#cm').style.display='none';const mb=pb.querySelector('[data-p="cmt"]');if(mb)mb.remove();}
 try{const m0=MODE0;
  if(m0==='edit'&&(CAN||CANC)){setMode('edit');if(sessionStorage.getItem('docEdit')==='1'&&CAN)setEdit(true);}sessionStorage.removeItem('docEdit');}catch(e){}
})();
// After a reload (only when a change could not be applied in place) go back to where the reader was. Fonts and images change the page's height as
// they arrive and each repaginate resets the scroll, so the position is set again after each one, until the reader scrolls.
try{history.scrollRestoration='manual';}catch(e){}
let RESY=+sessionStorage.getItem('docY')||0,settled=false;sessionStorage.removeItem('docY');
const putBack=()=>{if(RESY&&!settled)scrollTo(0,RESY);};
addEventListener('wheel',()=>{settled=true;},{passive:true});addEventListener('touchmove',()=>{settled=true;},{passive:true});
const go=()=>{try{VIZ.renderAll();}catch(e){}paginate();renderPins();putBack();};
go();
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(()=>{paginate();putBack();});
addEventListener('load',()=>{paginate();putBack();setTimeout(()=>{settled=true;},800);});
})();
