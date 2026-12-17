(()=>{
const D=DOCDATA,spec=D.spec,M=spec.meta;
const $=(s,r)=>(r||document).querySelector(s),$$=(s,r)=>[...(r||document).querySelectorAll(s)];
const PW=1240,PH=1754,PADT=110,PADB=110,GAP=18,FOOT=50,AVAIL=PH-PADT-PADB-FOOT;
const base=location.pathname.replace(/[^\/]*$/,''),api=base+'apply-ops';
const lib=(location.pathname.match(/^\/([^\/]+)\/[^\/]*$/)||[])[1];
let EDIT=false,CAN=true;
const esc=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
let tt;function toast(m){const t=$('#toast');t.textContent=m;t.classList.add('on');clearTimeout(tt);tt=setTimeout(()=>t.classList.remove('on'),2600);}
const blockOf=id=>spec.blocks.find(b=>b.id===id);

async function send(ops,reload){
 try{const r=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ops:ops})});
  const j=await r.json().catch(()=>({}));
  if(!r.ok){toast(j.error||('Not saved ('+r.status+')'));return false;}
  if(reload){sessionStorage.setItem('docY',String(scrollY));location.reload();}
  return true;
 }catch(e){toast('Not saved: '+e.message);return false;}
}

// ---- the title block and the page flow
const title=document.createElement('div');title.className='blk dtitle';title.dataset.type='title';
title.innerHTML='<div class="dt1" data-m="title" data-ph="Title"></div><div class="dt2" data-m="subtitle" data-ph="Subtitle"></div><div class="dt3"><span data-m="author" data-ph="Author"></span><span data-m="date" data-ph="Date"></span></div><div class="rl"></div>';
$$('[data-m]',title).forEach(e=>{e.innerHTML=M[e.dataset.m]||'';});
const flow=$('#flow');flow.insertBefore(title,flow.firstChild);
const BLKS=$$('.blk',flow);

function addCtl(b){
 if(!b.dataset.bid)return;
 const c=document.createElement('div');c.className='ctl';
 c.innerHTML='<button data-a="up" title="Move up">&uarr;</button><button data-a="down" title="Move down">&darr;</button><button data-a="dup" title="Duplicate">&#10064;</button><button data-a="add" title="Add a block after this">+</button><button data-a="json" title="Edit all settings">{ }</button><button class="del" data-a="del" title="Delete">&times;</button>';
 b.appendChild(c);
}
BLKS.forEach(addCtl);

function paginate(){
 const pages=$('#pages');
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
 const n=$('#bar .pgs');if(n)n.textContent=all.length+(all.length===1?' page':' pages');
 const tall=BLKS.filter(b=>b.dataset.tall).length;if(tall&&EDIT)toast(tall+' block(s) are taller than a page and will be cut off');
}
function fit(){document.documentElement.style.setProperty('--z',Math.min(1,(innerWidth-32)/PW).toFixed(4));}
addEventListener('resize',fit);

// ---- the bar
const bar=$('#bar');
const plain=s=>String(s).replace(/<[^>]+>/g,'');
bar.innerHTML=(lib&&!/[?&]embed/.test(location.search)?'<a href="/" id="bk">&larr; Studio</a>':'')+'<span class="ttl">'+esc(plain(M.title))+'</span><span class="sp"></span><span class="pgs" style="opacity:.7"></span><button id="ed">Edit</button><button id="addst" style="display:none">+ Add at start</button><button id="pr">Print / PDF</button>';
$('#pr').onclick=()=>print();
$('#ed').onclick=()=>setEdit(!EDIT);
$('#addst').onclick=e=>menu(e.target,null);

function setEdit(on){
 if(on&&!CAN){toast('You can view this document but not edit it');return;}
 EDIT=on;document.body.classList.toggle('editing',on);$('#ed').classList.toggle('on',on);$('#ed').textContent=on?'Done':'Edit';$('#addst').style.display=on?'':'none';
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
 if(el.dataset.m){const k=el.dataset.m,v=clean(el.innerHTML);if(v===(M[k]||''))return;if(await send([{op:'meta',meta:{[k]:v}}])){M[k]=v;if(k==='title')$('#bar .ttl').textContent=plain(v);toast('Saved');}return;}
 const b=el.closest('.blk');if(!b||!b.dataset.bid)return;const cur=blockOf(b.dataset.bid);if(!cur)return;
 let nb=JSON.parse(JSON.stringify(cur));
 if(D.lists.includes(cur.type)){nb.items=$$('li',b).map(li=>clean(li.innerHTML)).filter(Boolean);if(JSON.stringify(nb.items)===JSON.stringify(cur.items))return;if(!nb.items.length){toast('A list needs at least one item. Use × to delete it.');return;}}
 else if(el.dataset.f==='html'){nb.html=clean(el.innerHTML);if(nb.html===cur.html)return;}
 else return;
 if(await send([{op:'replace',id:cur.id,block:nb}])){Object.assign(cur,nb);toast('Saved');paginate();}
});

// ---- block buttons
function closeMenu(){$$('.menu').forEach(m=>m.remove());}
function menu(anchor,after){
 closeMenu();const m=document.createElement('div');m.className='menu';
 Object.keys(D.starters).forEach(k=>{const bt=document.createElement('button');bt.textContent=k==='callout'?'Callout':k[0].toUpperCase()+k.slice(1);bt.onclick=()=>{closeMenu();send([{op:'add',after:after,block:D.starters[k]}],true);};m.appendChild(bt);});
 const r=anchor.getBoundingClientRect();document.body.appendChild(m);
 m.style.left=Math.max(8,Math.min(innerWidth-300,r.left))+'px';m.style.top=Math.min(innerHeight-260,r.bottom+6)+'px';
}
document.addEventListener('click',e=>{if(!e.target.closest('.menu')&&!e.target.closest('[data-a=add]')&&e.target.id!=='addst')closeMenu();});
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

// ---- go
(async()=>{
 try{const r=await fetch('/api/me'+(lib?'?deck='+encodeURIComponent(lib):''),{credentials:'same-origin'});if(r.ok){const j=await r.json();if(j&&j.role&&!['editor','admin'].includes(j.role))CAN=false;}}catch(e){}
 if(!CAN)$('#ed').style.display='none';
})();
const go=()=>{try{VIZ.renderAll();}catch(e){}paginate();const y=+sessionStorage.getItem('docY');if(y){sessionStorage.removeItem('docY');scrollTo(0,y);}};
go();
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(paginate);
addEventListener('load',paginate);
})();
