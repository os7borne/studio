(()=>{
const S=SHEETDATA,$=(s,r)=>(r||document).querySelector(s),$$=(s,r)=>[...(r||document).querySelectorAll(s)];
const base=location.pathname.replace(/[^\/]*$/,''),api=base+'sheet-ops';
const lib=(location.pathname.match(/^\/([^\/]+)\/[^\/]*$/)||[])[1];
const STATIC=typeof STUDIO_STATIC!=='undefined';
const showBack=!STATIC&&!!lib&&!/[?&]embed/.test(location.search);
const MAXR=5000,MAXC=52,RH=24,RHW=46,DEFW=100;
let CAN=true,CANC=true,MODE='present',COMMENTING=false,COMMENTS=[],cmPop=null;var PHU=null;
let ti=0,sel={ar:1,ac:1,fr:1,fc:1},NR=60,NC=14,editing=false,undo=[],redo=[],clip=null,queue=Promise.resolve();
let tt;function toast(m){const t=$('#toast');t.textContent=m;t.classList.add('on');clearTimeout(tt);tt=setTimeout(()=>t.classList.remove('on'),2600);}
const colL=n=>{let s='';while(n>0){const m=(n-1)%26;s=String.fromCharCode(65+m)+s;n=(n-m-1)/26;}return s;};
const colN=s=>[...s].reduce((a,c)=>a*26+c.charCodeAt(0)-64,0);
const refOf=(r,c)=>colL(c)+r;
const parseRef=s=>{const m=/^([A-Z]+)(\d+)$/.exec(s);return m?[+m[2],colN(m[1])]:null;};
const T=()=>S.tabs[ti];
const cell=ref=>T().cells[ref]||null;
const rawOf=ref=>{const c=cell(ref)||{};return {v:c.v==null?'':c.v,f:c.f||'',fmt:c.m||'',s:c.s||{}};};
const shown=ref=>{const c=cell(ref);return c?c.t:'';};
const editText=ref=>{const c=cell(ref);return !c?'':c.f!=null?'='+c.f:c.v==null?'':String(c.v);};
const colW=(t,c)=>(t.cols&&t.cols[colL(c)])||DEFW;
const rect=()=>({r1:Math.min(sel.ar,sel.fr),r2:Math.max(sel.ar,sel.fr),c1:Math.min(sel.ac,sel.fc),c2:Math.max(sel.ac,sel.fc)});
// Filter: the rows it hides are left out of everything done to a selection (style, clear, copy, paste, the readout)
let HID=new Set();
const boxOf=x=>{const [a,z]=x.split(':').map(parseRef);return {r1:a[0],c1:a[1],r2:(z||a)[0],c2:(z||a)[1]};};
function calcHid(){HID=new Set();const f=T().filter;if(!f)return;const b=boxOf(f.range);Object.entries(f.hide||{}).forEach(([k,v])=>{const s=new Set(v);for(let r=b.r1+1;r<=b.r2;r++)if(s.has(shown(k+r)))HID.add(r);});}
const nextRow=(r,d)=>{let n=r+d;while(HID.has(n))n+=d;return n<1||n>MAXR?r:n;};
const cells=()=>{const q=rect(),o=[];for(let r=q.r1;r<=q.r2;r++)if(!HID.has(r))for(let c=q.c1;c<=q.c2;c++)o.push(refOf(r,c));return o;};
const gr=$('#gr'),gw=$('#gw'),ed=$('#ed'),fx=$('#fx'),nb=$('#nb');
let tbl=null,painter=null;

// ---------------------------------------------------------------- talking to the server (one request at a time, in order)
function send(ops){
 const p=queue.then(async()=>{
  TB.saved('saving');
  try{const r=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ops})});
   const j=await r.json().catch(()=>({}));
   if(!r.ok){TB.saved('error');toast(j.error||(r.status===403?'You can view this sheet but not edit it':'Not saved ('+r.status+')'));await reload();return null;}
   TB.saved('saved');return j;}
  catch(e){TB.saved('error');toast('Not saved: '+e.message);await reload();return null;}
 });queue=p.catch(()=>{});return p;
}
async function reload(){try{const r=await fetch(base+'sheet-view.json',{credentials:'same-origin',cache:'no-store'});if(r.ok){const v=await r.json(),nm=T().name;S.tabs=v.tabs;ti=Math.max(0,S.tabs.findIndex(t=>t.name===nm));render();}}catch(e){}}
function applyResult(j,keepName){
 if(!j)return;
 if(j.views){const nm=keepName||T().name;S.tabs=j.views;ti=Math.max(0,S.tabs.findIndex(t=>t.name===nm));render();return;}
 let grew=false;
 j.tabs.forEach(m=>{const t=S.tabs.find(x=>x.id===m.id);if(t){if(t===T()&&JSON.stringify([t.freeze||{},t.filter||0])!==JSON.stringify([m.freeze||{},m.filter||0]))grew=true;t.filter=m.filter;t.cols=m.cols;t.freeze=m.freeze;t.rows=m.rows;t.ncols=m.ncols;}else S.tabs.push({...m,cells:{}});});
 Object.keys(j.changes||{}).forEach(tn=>{const t=S.tabs.find(x=>x.name===tn);if(!t)return;
  Object.entries(j.changes[tn]).forEach(([ref,cv])=>{if(cv===null)delete t.cells[ref];else t.cells[ref]=cv;
   if(t===T()){const p=parseRef(ref);if(p&&(p[0]>NR-2||p[1]>NC-1))grew=true;}});});
 if(grew||S.tabs.length!==$$('.tabs button.t').length){fit();render();return;}
 const t=T(),ch=(j.changes||{})[t.name];
 if(ch)Object.keys(ch).forEach(ref=>{const p=parseRef(ref);if(p)paint(p[0],p[1]);});
 syncBar();
}
// run ops, remembering how to undo them
function run(ops,inv,quiet){
 const p=send(ops);
 if(inv){undo.push({f:ops,i:inv});if(undo.length>100)undo.shift();redo=[];}
 p.then(j=>{applyResult(j);if(!quiet)updUndo();});updUndo();return p;
}
function updUndo(){const u=$('#undo'),r=$('#redo');if(u)u.disabled=!undo.length;if(r)r.disabled=!redo.length;}
function doUndo(){const e=undo.pop();if(!e)return;redo.push(e);send(e.i).then(j=>{applyResult(j);if(e.cm){COMMENTS=JSON.parse(JSON.stringify(e.cm));cmPersist().catch(()=>{});renderPins();}updUndo();});}
function doRedo(){const e=redo.pop();if(!e)return;undo.push(e);send(e.f).then(j=>{applyResult(j);if(e.cm1){COMMENTS=JSON.parse(JSON.stringify(e.cm1));cmPersist().catch(()=>{});renderPins();}updUndo();});}

// ---------------------------------------------------------------- the grid
function fit(){const t=T();NR=Math.min(MAXR,Math.max(NR,t.rows+25,60));NC=Math.min(MAXC,Math.max(NC,t.ncols+3,14));}
function render(){
 const t=T(),fz=t.freeze||{rows:0,cols:0};fit();calcHid();fpClose();
 let h='<table><colgroup><col style="width:'+RHW+'px">';
 for(let c=1;c<=NC;c++)h+='<col style="width:'+colW(t,c)+'px">';
 h+='</colgroup><thead><tr><th></th>';
 for(let c=1;c<=NC;c++)h+='<th data-c="'+c+'">'+colL(c)+'<div class="rs" data-c="'+c+'"></div></th>';
 h+='</tr></thead><tbody>';
 for(let r=1;r<=NR;r++){h+='<tr'+(HID.has(r)?' class="fh"':'')+'><th data-r="'+r+'">'+r+'</th>';for(let c=1;c<=NC;c++)h+='<td data-r="'+r+'" data-c="'+c+'"></td>';h+='</tr>';}
 h+='</tbody></table>';
 gw.innerHTML=h;tbl=gw.firstChild;gw.appendChild(ed);
 const tops=[];{let y=RH;for(let r=1;r<=fz.rows;r++){tops[r]=y;if(!HID.has(r))y+=RH;}}
 for(let r=1;r<=Math.min(NR,fz.rows);r++)tbl.rows[r].querySelectorAll('th').forEach(x=>{x.style.top=tops[r]+'px';x.style.zIndex=4;});
 let left=RHW;const lefts=[];for(let c=1;c<=fz.cols;c++){lefts[c]=left;left+=colW(t,c);}
 for(let r=1;r<=NR;r++)for(let c=1;c<=NC;c++){
  const td=tbl.rows[r].cells[c];
  if(c<=fz.cols){td.classList.add('fz');td.style.left=lefts[c]+'px';if(c===fz.cols)td.classList.add('fzc');}
  if(r<=fz.rows){td.classList.add('fzr');td.style.top=tops[r]+'px';if(r===fz.rows)td.classList.add('fzb');}
  paint(r,c);}
 renderTabs();paintSel();syncBar();renderPins();
}
function tdAt(r,c){return tbl&&tbl.rows[r]?tbl.rows[r].cells[c]:null;}
function paint(r,c){
 const td=tdAt(r,c);if(!td)return;const ref=refOf(r,c),cv=cell(ref);
 td.textContent=cv?cv.t:'';td.style.cssText=td.style.cssText.replace(/(font-weight|font-style|background|color|text-align|text-decoration|white-space|overflow-wrap|height|line-height|padding|vertical-align|border-left|border-right|border-top|border-bottom)[^;]*;?/g,'');
 td.classList.toggle('n',!!(cv&&cv.n));td.classList.toggle('e',!!(cv&&cv.e));
 const s=cv&&cv.s;
 if(s){if(s.b)td.style.fontWeight='700';if(s.i)td.style.fontStyle='italic';if(s.bg)td.style.background=s.bg;if(s.color)td.style.color=s.color;if(s.al)td.style.textAlign=s.al;
  if(s.u)td.style.textDecoration='underline';
  if(s.wrap){td.style.whiteSpace='normal';td.style.overflowWrap='anywhere';td.style.height='auto';td.style.lineHeight='18px';td.style.padding='3px 6px';td.style.verticalAlign='top';}
  if(s.bd){const L='1px solid #1B2330';if(s.bd.includes('l'))td.style.borderLeft=L;if(s.bd.includes('r'))td.style.borderRight=L;if(s.bd.includes('t'))td.style.borderTop=L;if(s.bd.includes('b'))td.style.borderBottom=L;}}
 const f=T().filter;if(f){const b=boxOf(f.range);if(r===b.r1&&c>=b.c1&&c<=b.c2){const x=document.createElement('button');x.type='button';x.className='fb'+((f.hide||{})[colL(c)]?' on':'');x.dataset.fc=c;x.setAttribute('aria-label','Filter column '+colL(c));x.innerHTML=StudioPill.toolbar.icons.filter;td.appendChild(x);}}
 td.classList.toggle('cm',COMMENTS.some(k=>k.status!=='done'&&k.blockId===T().name+'!'+ref));
}
let lastSel=[];
function paintSel(){
 lastSel.forEach(x=>x.classList.remove('sel','act','hl'));lastSel=[];
 if(!tbl)return;const q=rect();
 for(let r=q.r1;r<=q.r2;r++)for(let c=q.c1;c<=q.c2;c++){const td=tdAt(r,c);if(td){td.classList.add('sel');lastSel.push(td);}}
 const a=tdAt(sel.fr,sel.fc);
 const act=tdAt(sel.ar,sel.ac);if(act){act.classList.add('act');lastSel.push(act);}
 for(let c=q.c1;c<=q.c2;c++){const th=tbl.tHead.rows[0].cells[c];if(th){th.classList.add('hl');lastSel.push(th);}}
 for(let r=q.r1;r<=q.r2;r++){const th=tbl.rows[r]&&tbl.rows[r].cells[0];if(th){th.classList.add('hl');lastSel.push(th);}}
 syncBar();
}
function syncFz(){
 const z=$('#fz');if(!z)return;const f=T().freeze||{rows:0,cols:0},v=(f.rows||0)+','+(f.cols||0);
 [...z.options].forEach(o=>{if(o.dataset.x)o.remove();});
 if(![...z.options].some(o=>o.value===v)){const o=document.createElement('option');o.value=v;o.dataset.x='1';o.textContent='Freeze: '+(f.rows?f.rows+(f.rows>1?' rows':' row'):'')+(f.rows&&f.cols?', ':'')+(f.cols?f.cols+(f.cols>1?' columns':' column'):'');z.appendChild(o);}
 z.value=v;
}
// Excel-style readout for a selected range: Average, Count, Sum, Min and Max, drawn at the right of the tab bar.
function updStats(){
 const el=$('#stats');if(!el||!tbl)return;const q=rect();
 if(q.r1===q.r2&&q.c1===q.c2||editing){el.textContent='';el.style.display='none';return;}
 let cnt=0,num=0,sum=0,mn=Infinity,mx=-Infinity;
 for(let r=q.r1;r<=q.r2;r++)if(!HID.has(r))for(let c=q.c1;c<=q.c2;c++){
  const cv=cell(refOf(r,c));if(!cv||cv.e||(cv.t===''&&cv.f==null&&(cv.v==null||cv.v==='')))continue;
  cnt++;const x=cv.f!=null?cv.x:cv.v;
  if(cv.n&&typeof x==='number'&&isFinite(x)){num++;sum+=x;if(x<mn)mn=x;if(x>mx)mx=x;}
 }
 if(!cnt){el.textContent='';el.style.display='none';return;}
 const f=n=>{const a=Math.abs(n);return n.toLocaleString(undefined,{maximumFractionDigits:a>=1000?0:a>=1?2:4});};
 const part=(k,v)=>'<span><b>'+k+'</b> '+v+'</span>';
 el.innerHTML=(num?part('Average',f(sum/num)):'')+part('Count',cnt)+(num&&num!==cnt?part('Numbers',num):'')+(num?part('Sum',f(sum))+part('Min',f(mn))+part('Max',f(mx)):'');
 el.style.display='flex';
}
function syncBar(){updStats();TB.state('filter',{on:!!T().filter});TB.state('paint',{on:!!painter});
 syncFz();
 const q=rect(),single=q.r1===q.r2&&q.c1===q.c2;
 nb.value=single?refOf(sel.ar,sel.ac):refOf(q.r1,q.c1)+':'+refOf(q.r2,q.c2);
 if(!editing)fx.value=editText(refOf(sel.ar,sel.ac));
 const b=$('#bb');if(b){const all=cells();b.classList.toggle('on',all.length<=5000&&all.every(r=>(cell(r)||{}).s&&cell(r).s.b));
  [['bu','u'],['bw','wrap']].forEach(([id,k])=>{const x=$('#'+id);if(x)x.classList.toggle('on',all.length<=5000&&all.every(r=>(cell(r)||{}).s&&cell(r).s[k]));});
  const f=$('#fm');if(f&&document.activeElement!==f){const m=(cell(refOf(sel.ar,sel.ac))||{}).m||'';f.value=[...f.options].some(o=>o.value===m)?m:'';}}
}
function scrollTo_(r,c){
 const td=tdAt(r,c);if(!td)return;const g=gr.getBoundingClientRect(),b=td.getBoundingClientRect(),fz=T().freeze||{rows:0,cols:0};
 const top=g.top+RH+fz.rows*RH,left=g.left+RHW;
 if(b.top<top)gr.scrollTop-=top-b.top;else if(b.bottom>g.bottom-(gr.offsetHeight-gr.clientHeight))gr.scrollTop+=b.bottom-g.bottom+(gr.offsetHeight-gr.clientHeight)+2;
 if(b.left<left)gr.scrollLeft-=left-b.left;else if(b.right>g.right-(gr.offsetWidth-gr.clientWidth))gr.scrollLeft+=b.right-g.right+(gr.offsetWidth-gr.clientWidth)+2;
}
function select(r,c,extend){
 r=Math.max(1,Math.min(MAXR,r));c=Math.max(1,Math.min(MAXC,c));
 if(r>NR-1||c>NC){NR=Math.max(NR,r+10);NC=Math.max(NC,c+2);NR=Math.min(NR,MAXR);NC=Math.min(NC,MAXC);sel.fr=r;sel.fc=c;if(!extend){sel.ar=r;sel.ac=c;}render();scrollTo_(r,c);return;}
 sel.fr=r;sel.fc=c;if(!extend){sel.ar=r;sel.ac=c;}paintSel();scrollTo_(r,c);
}
// ---------------------------------------------------------------- tabs
function renderTabs(){
 const el=$('.tabs');el.innerHTML='';
 S.tabs.forEach((t,i)=>{const b=document.createElement('button');b.className='t'+(i===ti?' on':'');b.textContent=t.name;b.title=t.name;
  if(i===ti&&S.tabs.length>1&&CAN){const x=document.createElement('span');x.className='x';x.textContent='×';x.title='Delete this tab';x.onclick=e=>{e.stopPropagation();delTab(t);};b.appendChild(x);}
  b.onclick=()=>gotoTab(i);b.ondblclick=()=>{if(MODE==='edit'&&CAN)renameTab(t);};el.appendChild(b);});
 if(CAN){const a=document.createElement('button');a.className='add';a.textContent='+';a.title='Add a tab';a.onclick=addTab;el.appendChild(a);}
 updTabNav();
}
/* used by the server's PDF and PNG export: every tab's used range, one after another, as plain tables on a page of their own */
window.__printAll=(fit)=>{
 const keep=[ti,NR,NC];let pa=document.getElementById('pa');if(pa)pa.remove();
 pa=document.createElement('div');pa.id='pa';
 S.tabs.forEach((t,i)=>{let mr=1,mc=1;for(const k in t.cells){const p=parseRef(k);if(p){mr=Math.max(mr,p[0]);mc=Math.max(mc,p[1]);}}
  ti=i;NR=Math.min(mr,MAXR);NC=Math.min(mc,MAXC);render();
  const sec=document.createElement('section'),h=document.createElement('h2'),g=document.createElement('div');h.textContent=t.name;g.className='g';
  const tb=gw.querySelector('table').cloneNode(true);
  tb.querySelectorAll('.sel,.act,.hl').forEach(e=>e.classList.remove('sel','act','hl'));
  [...tb.querySelectorAll('tbody tr')].forEach((tr,k)=>{if(k>=mr)tr.remove();});
  tb.querySelectorAll('tr').forEach(tr=>[...tr.children].forEach((c,k)=>{if(k>mc)c.remove();}));
  [...tb.querySelectorAll('col')].forEach((c,k)=>{if(k>mc)c.remove();});
  g.appendChild(tb);sec.appendChild(h);sec.appendChild(g);pa.appendChild(sec);});
 ti=keep[0];NR=keep[1];NC=keep[2];render();
 const st=document.createElement('style');document.head.appendChild(st);
 for(const ss of [...document.styleSheets]){if(ss.ownerNode===st)continue;let rs;try{rs=[...ss.cssRules];}catch(e){continue;}
  for(const r of rs){if(r.type===1&&r.selectorText&&/#gr[ >]/.test(r.selectorText)){try{st.sheet.insertRule(r.cssText.replace(/#gr\b/g,'#pa .g'),st.sheet.cssRules.length);}catch(e){}}}}
 document.body.appendChild(pa);document.body.classList.add('pa');
 if(fit)[...pa.querySelectorAll('section')].forEach(sec=>{const w=sec.querySelector('table').getBoundingClientRect().width;if(w>1020)sec.style.zoom=(1020/w).toFixed(4);});
 return S.tabs.length;};
function gotoTab(i){if(i<0||i>=S.tabs.length||i===ti&&tbl)return;commitEdit();ti=i;sel={ar:1,ac:1,fr:1,fc:1};NR=60;NC=14;gr.scrollTop=gr.scrollLeft=0;render();}
function updTabNav(){const p=$('.pbar');if(!p)return;p.querySelector('.cur').textContent=String(ti+1).padStart(2,'0');p.querySelector('.tot').textContent=String(S.tabs.length).padStart(2,'0');
 p.querySelector('.trk b').style.width=(S.tabs.length?(ti+1)/S.tabs.length*100:0)+'%';p.querySelector('[data-p="prev"]').disabled=ti<=0;p.querySelector('[data-p="next"]').disabled=ti>=S.tabs.length-1;
 $('.pmenu').innerHTML=S.tabs.map((t,k)=>'<div data-pg="'+k+'" class="'+(k===ti?'act':'')+'"><b>'+(k+1)+'</b>'+esc(t.name)+'</div>').join('');}
const esc=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
function addTab(){let n=S.tabs.length+1,nm;do{nm='Sheet'+n++;}while(S.tabs.some(t=>t.name===nm));undo=[];redo=[];send([{op:'add_tab',name:nm,after:T().name}]).then(j=>{if(!j)return;S.tabs=[];j.tabs.forEach(m=>S.tabs.push({...m,cells:{}}));reload().then(()=>gotoTab(S.tabs.findIndex(t=>t.name===nm)));});}
function renameTab(t){const to=prompt('Tab name',t.name);if(!to||to===t.name)return;undo=[];redo=[];send([{op:'rename_tab',name:t.name,to}]).then(j=>applyResult(j,to));}
function delTab(t){if(!confirm('Delete the tab "'+t.name+'" and everything on it?'))return;undo=[];redo=[];send([{op:'remove_tab',name:t.name}]).then(j=>{ti=Math.max(0,ti-1);applyResult(j,(S.tabs[ti]||{}).name);});}

// ---------------------------------------------------------------- editing a cell
function coerce(text){
 const t=text.trim();
 if(t==='')return '';
 if(text[0]==="'")return text.slice(1);
 if(text[0]==='='&&text.length>1)return text;
 if(/^-?0\d/.test(t)&&!/^-?0\./.test(t))return text;
 if(/^-?\d+(\.\d+)?([eE][+-]?\d+)?$/.test(t))return Number(t);
 if(/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(t))return Number(t.replace(/,/g,''));
 if(/^(true|false)$/i.test(t))return t.toLowerCase()==='true';
 return text;
}
function valueFor(ref,text){
 const t=text.trim(),m=/^(-?\d+(\.\d+)?)%$/.exec(t);
 if(m){const c=cell(ref);const o={v:Math.round(Number(m[1])*1e10/100)/1e10};if(!c||!c.m)o.fmt=m[2]?'0.'+'0'.repeat(m[2].length-1)+'%':'0%';return o;}
 return coerce(text);
}
function startEdit(text,caretEnd){
 if(!CAN||MODE!=='edit'||COMMENTING)return false;
 const td=tdAt(sel.fr,sel.fc);if(!td)return false;
 sel.ar=sel.fr;sel.ac=sel.fc;paintSel();
 const g=gw.getBoundingClientRect(),b=td.getBoundingClientRect();
 ed.style.cssText='display:block;left:'+(b.left-g.left)+'px;top:'+(b.top-g.top)+'px;min-width:'+(b.width)+'px;height:'+b.height+'px';
 editing=true;ed.value=text==null?editText(refOf(sel.ar,sel.ac)):text;fx.value=ed.value;ed.focus();
 if(caretEnd!==false)ed.setSelectionRange(ed.value.length,ed.value.length);
 acUpdate();
 return true;
}
function stopEdit(){editing=false;clearPt();ptR=null;ed.style.display='none';gr.focus({preventScroll:true});}
function commitEdit(){
 if(!editing)return;acHide();clearPt();ptR=null;const ref=refOf(sel.ar,sel.ac),text=ed.value;editing=false;ed.style.display='none';
 if(text!==editText(ref)){
  const prev=rawOf(ref);setCells({[ref]:valueFor(ref,text)},{[ref]:prev});
 }
 syncBar();
}
function setCells(m,inv){const tab=T().name;return run([{op:'cells',tab,cells:m}],[{op:'cells',tab,cells:inv}]);}
function cancelEdit(){editing=false;clearPt();ptR=null;acHide();ed.style.display='none';syncBar();gr.focus({preventScroll:true});}
ed.addEventListener('input',()=>{fx.value=ed.value;ptR=null;clearPt();});
fx.addEventListener('focus',()=>{if(!editing&&CAN&&MODE==='edit'&&!COMMENTING){startEdit(null,true);fx.focus();}});
fx.addEventListener('input',()=>{if(editing)ed.value=fx.value;ptR=null;clearPt();});
// ---- formula autocomplete: type = then a function name; Up/Down choose, Tab or Enter completes, Esc closes
const FNS=S.fns||[],acEl=document.createElement('div');acEl.className='ac';document.body.appendChild(acEl);
let acItems=[],acI=0,acTok='';
function acHide(){acEl.style.display='none';acItems=[];}
function acInput(){return document.activeElement===fx?fx:ed;}
function enclosing(before){ // the function whose brackets we are inside, and which argument we are on
 const st=[];let q=false;
 for(let i=0;i<before.length;i++){const ch=before[i];if(ch==='"')q=!q;else if(!q){if(ch==='(')st.push({at:i,arg:0});else if(ch===')')st.pop();else if(ch===','&&st.length)st[st.length-1].arg++;}}
 if(!st.length)return null;const t=st[st.length-1],m=/([A-Za-z][A-Za-z.]*)$/.exec(before.slice(0,t.at));return m?{name:m[1].toUpperCase(),arg:t.arg}:null;
}
function acUpdate(){
 const inp=acInput();if(!editing||!inp.value||inp.value[0]!=='='){acHide();return;}
 const before=inp.value.slice(0,inp.selectionStart),m=/(?:^=|[+\-*\/^&(,<>:\s])([A-Za-z][A-Za-z.]*)$/.exec(before);
 let h='';acItems=[];acTok='';
 if(m){acTok=m[1];const u=acTok.toUpperCase();acItems=FNS.filter(f=>f[0].startsWith(u)).slice(0,8);}
 if(acItems.length){acI=Math.min(acI,acItems.length-1);
  h=acItems.map((f,i)=>'<div class="'+(i===acI?'on':'')+'" data-i="'+i+'"><b><i>'+esc(f[0].slice(0,acTok.length))+'</i>'+esc(f[0].slice(acTok.length))+'<em>('+esc(f[1])+')</em></b><span>'+esc(f[2])+'</span></div>').join('')+'<div class="hint">Tab or Enter to insert</div>';}
 else{const en=enclosing(before),f=en&&FNS.find(x=>x[0]===en.name);
  if(!f){acHide();return;}
  const args=f[1].split(/,\s*/).map((a,i)=>i===Math.min(en.arg,f[1].split(/,\s*/).length-1)?'<i style="color:#7fb0ff;font-style:normal">'+esc(a)+'</i>':esc(a));
  h='<div style="cursor:default"><b>'+esc(f[0])+'('+args.join(', ')+')</b><span>'+esc(f[2])+'</span></div>';}
 acEl.innerHTML=h;const r=inp.getBoundingClientRect();acEl.style.display='block';
 acEl.style.left=Math.max(8,Math.min(r.left,innerWidth-acEl.offsetWidth-8))+'px';
 const below=r.bottom+4;acEl.style.top=(below+acEl.offsetHeight>innerHeight-8?Math.max(8,r.top-acEl.offsetHeight-4):below)+'px';
}
function acAccept(i){
 const f=acItems[i];if(!f)return;const inp=acInput(),pos=inp.selectionStart,v=inp.value;
 const nv=v.slice(0,pos-acTok.length)+f[0]+'('+v.slice(pos);inp.value=nv;const np=pos-acTok.length+f[0].length+1;inp.setSelectionRange(np,np);
 ed.value=fx.value=nv;acHide();acUpdate();
}
acEl.addEventListener('mousedown',e=>{e.preventDefault();const d=e.target.closest('[data-i]');if(d)acAccept(+d.dataset.i);});
[ed,fx].forEach(el=>{
 el.addEventListener('keydown',e=>{
  if(acEl.style.display!=='block')return;
  if(acItems.length){
   if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();e.stopImmediatePropagation();acI=(acI+(e.key==='ArrowDown'?1:acItems.length-1))%acItems.length;acUpdate();}
   else if(e.key==='Tab'||e.key==='Enter'){e.preventDefault();e.stopImmediatePropagation();acAccept(acI);}
   else if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();acHide();}
  }else if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();acHide();}
 });
 el.addEventListener('input',()=>{acI=0;acUpdate();});
 el.addEventListener('keyup',e=>{if(!['ArrowUp','ArrowDown','Enter','Tab','Escape'].includes(e.key))acUpdate();});
 el.addEventListener('click',acUpdate);
});
[ed,fx].forEach(el=>{
 el.addEventListener('keydown',e=>{
  if(!editing)return;
  if(e.key==='Enter'){e.preventDefault();commitEdit();select(nextRow(sel.fr,e.shiftKey?-1:1),sel.fc);gr.focus({preventScroll:true});}
  else if(e.key==='Tab'){e.preventDefault();commitEdit();select(sel.fr,sel.fc+(e.shiftKey?-1:1));gr.focus({preventScroll:true});}
  else if(e.key==='Escape'){e.preventDefault();cancelEdit();}
  e.stopPropagation();
 });
 el.addEventListener('blur',()=>setTimeout(()=>{if(editing&&document.activeElement!==ed&&document.activeElement!==fx)commitEdit();},0));
});
function clearSel(){
 const m={},inv={};cells().forEach(r=>{if(shown(r)!==''||(cell(r)||{}).f!=null||(cell(r)||{}).v!=null){inv[r]=rawOf(r);m[r]='';}});
 if(Object.keys(m).length)setCells(m,inv);
}
function styleSel(fn,fmt){
 const list=cells();if(list.length>MAXR){toast('Select fewer cells');return;}
 const m={},inv={};list.forEach(r=>{const o=rawOf(r),s=fn?fn({...o.s},r):o.s;inv[r]=o;m[r]=fmt!==undefined?{fmt:fmt,s:s}:{s:s};});
 setCells(m,inv);
}

// ---- point mode: while a formula is being typed, clicking or dragging cells writes their reference into it
let ptR=null,ptA=null;
const edEl=()=>document.activeElement===fx?fx:ed;
function ptCan(el){const v=el.value;if(v[0]!=='=')return false;const b=v.slice(0,el.selectionStart).trimEnd();return b.length>0&&'=(,+-*/^&<>;:'.includes(b[b.length-1]);}
function clearPt(){$$('td.pt').forEach(x=>x.classList.remove('pt'));}
function ptPut(s0,r1,c1,r2,c2){
 const el=edEl(),ra=Math.min(r1,r2),rb=Math.max(r1,r2),ca=Math.min(c1,c2),cb=Math.max(c1,c2);
 const t=(ra===rb&&ca===cb)?refOf(ra,ca):refOf(ra,ca)+':'+refOf(rb,cb),v=el.value,oldEnd=ptR&&ptR.start===s0?ptR.end:s0;
 el.value=v.slice(0,s0)+t+v.slice(oldEnd);ed.value=fx.value=el.value;el.setSelectionRange(s0+t.length,s0+t.length);
 ptR={start:s0,end:s0+t.length,text:t};clearPt();
 for(let r=ra;r<=rb;r++)for(let c=ca;c<=cb;c++){const td=tdAt(r,c);if(td)td.classList.add('pt');}
 acHide();
}
function ptStart(td,e){
 const el=edEl(),caret=el.selectionStart;let s0;
 if(ptR&&caret===ptR.end&&el.value.slice(ptR.start,ptR.end)===ptR.text)s0=ptR.start;else if(ptCan(el))s0=caret;else return false;
 e.preventDefault();const r=+td.dataset.r,c=+td.dataset.c;ptA={r,c};ptPut(s0,r,c,r,c);drag='pt';el.focus();return true;
}

// ---------------------------------------------------------------- mouse
let drag=false,rz=null;
gw.addEventListener('mousedown',e=>{
 const rs=e.target.closest('.rs');
 if(rs&&MODE==='edit'&&CAN){const c=+rs.dataset.c;rz={c,x:e.clientX,w:colW(T(),c),col:tbl.querySelector('colgroup').children[c]};e.preventDefault();return;}
 const th=e.target.closest('th'),td=e.target.closest('td');
 if(e.target===ed)return;
 const fb=e.target.closest('.fb');if(fb&&MODE==='edit'&&CAN&&!COMMENTING&&!editing){e.preventDefault();e.stopPropagation();fpOpen(+fb.dataset.fc,fb);return;}
 if(editing&&td&&!COMMENTING&&ptStart(td,e))return;
 commitEdit();
 if(td){const r=+td.dataset.r,c=+td.dataset.c;
  if(COMMENTING){sel={ar:r,ac:c,fr:r,fc:c};paintSel();cmCell(r,c,e);return;}
  if(e.shiftKey)select(r,c,true);else{sel={ar:r,ac:c,fr:r,fc:c};paintSel();drag=true;}
  if(MODE==='present'&&COMMENTS.some(k=>k.blockId===T().name+'!'+refOf(r,c)))cmCell(r,c,e);
  gr.focus({preventScroll:true});e.preventDefault();}
 else if(th&&th.dataset.c){const c=+th.dataset.c;sel={ar:1,ac:c,fr:Math.min(NR,T().rows||1),fc:c};if(e.shiftKey)sel.ac=sel.ac;paintSel();drag='col';e.preventDefault();}
 else if(th&&th.dataset.r){const r=+th.dataset.r;sel={ar:r,ac:1,fr:r,fc:Math.min(NC,T().ncols||1)};paintSel();drag='row';e.preventDefault();}
});
gw.addEventListener('mouseover',e=>{
 if(!drag)return;const td=e.target.closest('td');if(drag==='pt'&&td&&ptR&&ptA){ptPut(ptR.start,ptA.r,ptA.c,+td.dataset.r,+td.dataset.c);return;}if(td&&drag===true){sel.fr=+td.dataset.r;sel.fc=+td.dataset.c;paintSel();}
 const th=e.target.closest('th');if(th&&drag==='col'&&th.dataset.c){sel.ac=Math.min(sel.ac,+th.dataset.c);sel.fc=+th.dataset.c;paintSel();}
});
addEventListener('mousemove',e=>{if(rz){const w=Math.max(30,Math.min(600,rz.w+e.clientX-rz.x));rz.col.style.width=w+'px';rz.nw=w;}});
addEventListener('mouseup',()=>{
 const picked=drag&&drag!=='pt';drag=false;if(picked&&painter)paintHere();
 if(rz){const r=rz;rz=null;if(r.nw&&r.nw!==r.w){const tab=T().name,k=colL(r.c);run([{op:'cols',tab,widths:{[k]:Math.round(r.nw)}}],[{op:'cols',tab,widths:{[k]:Math.round(r.w)}}]);}}
});
gw.addEventListener('dblclick',e=>{const td=e.target.closest('td');if(td&&MODE==='edit'&&CAN&&!COMMENTING){sel={ar:+td.dataset.r,ac:+td.dataset.c,fr:+td.dataset.r,fc:+td.dataset.c};startEdit(null,true);}});

// ---------------------------------------------------------------- keyboard, copy and paste
const tsv=(rows)=>rows.map(r=>r.map(x=>/[\t\n"]/.test(x)?'"'+x.replace(/"/g,'""')+'"':x).join('\t')).join('\n');
function parseTsv(t){
 const rows=[];let row=[],cur='',q=false;t=t.replace(/\r\n?/g,'\n');
 for(let i=0;i<t.length;i++){const ch=t[i];
  if(q){if(ch==='"'){if(t[i+1]==='"'){cur+='"';i++;}else q=false;}else cur+=ch;}
  else if(ch==='"'&&cur==='')q=true;else if(ch==='\t'){row.push(cur);cur='';}else if(ch==='\n'){row.push(cur);rows.push(row);row=[];cur='';}else cur+=ch;}
 row.push(cur);if(row.length>1||row[0]!==''||!rows.length)rows.push(row);
 return rows;
}
function copyData(){const q=rect(),rows=[],raw=[];for(let r=q.r1;r<=q.r2;r++){if(HID.has(r))continue;const a=[],b=[];for(let c=q.c1;c<=q.c2;c++){const ref=refOf(r,c);a.push(shown(ref));b.push(rawOf(ref));}rows.push(a);raw.push(b);}
 const text=tsv(rows);clip={text,raw};return text;}
document.addEventListener('copy',e=>{if(editing||cmPop)return;if(e.target.closest&&e.target.closest('input,textarea'))return;e.clipboardData.setData('text/plain',copyData());e.preventDefault();});
document.addEventListener('cut',e=>{if(editing||cmPop||!(CAN&&MODE==='edit'))return;if(e.target.closest&&e.target.closest('input,textarea'))return;e.clipboardData.setData('text/plain',copyData());e.preventDefault();clearSel();});
document.addEventListener('paste',e=>{
 if(editing||cmPop||!(CAN&&MODE==='edit')||COMMENTING)return;if(e.target.closest&&e.target.closest('input,textarea'))return;
 e.preventDefault();const text=e.clipboardData.getData('text/plain');if(!text)return;
 const q=rect(),inner=clip&&clip.text===text;let grid;
 if(inner)grid=clip.raw;else{grid=parseTsv(text.replace(/\n$/,''));}
 const h=grid.length,w=Math.max(...grid.map(r=>r.length));
 const fill=h===1&&w===1&&(q.r1!==q.r2||q.c1!==q.c2);
 const rr=fill?q.r2-q.r1+1:h,cc=fill?q.c2-q.c1+1:w;
 if(rr*cc>MAXR){toast('Paste at most '+MAXR+' cells at a time');return;}
 const m={},inv={},at=[];for(let r=q.r1;at.length<rr&&r<=MAXR;r++)if(!HID.has(r)&&!(fill&&r>q.r2))at.push(r);
 for(let i=0;i<at.length;i++)for(let j=0;j<cc;j++){const r=at[i],c=q.c1+j;if(r>MAXR||c>MAXC)continue;const ref=refOf(r,c),src=grid[fill?0:i][fill?0:j];if(src===undefined)continue;
  inv[ref]=rawOf(ref);m[ref]=inner?src:valueFor(ref,String(src));}
 if(Object.keys(m).length){setCells(m,inv);sel={ar:q.r1,ac:q.c1,fr:at[at.length-1]||q.r1,fc:Math.min(MAXC,q.c1+cc-1)};paintSel();}
});
document.addEventListener('keydown',e=>{
 const t=e.target;if(t===ed||t===fx||(t.closest&&t.closest('.cmpop'))||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)||document.querySelector('.modal'))return;
 const mod=e.metaKey||e.ctrlKey,k=e.key;
 if(mod&&(k==='z'||k==='Z')&&MODE==='edit'&&CAN){e.preventDefault();e.shiftKey?doRedo():doUndo();return;}
 if(mod&&(k==='y')&&MODE==='edit'&&CAN){e.preventDefault();doRedo();return;}
 if(mod&&(k==='b'||k==='i'||k==='u')&&MODE==='edit'&&CAN){e.preventDefault();toggle(k);return;}
 if(mod&&(k==='a')){e.preventDefault();sel={ar:1,ac:1,fr:Math.max(1,T().rows),fc:Math.max(1,T().ncols)};paintSel();return;}
 if(mod||e.altKey)return;
 const lk=k.toLowerCase();
 if(k==='Escape'){if(painter){painter=null;paintSync();}else if(cmPop)cmClose();else if(COMMENTING)setCommenting(false);return;}
 if(lk==='m'&&!e.shiftKey&&k.length===1){setMode(MODE==='edit'?'present':'edit');e.preventDefault();return;}
 if(lk==='c'&&MODE==='edit'&&CANC&&k.length===1){setCommenting(!COMMENTING);e.preventDefault();return;}
 const d={ArrowUp:[-1,0],ArrowDown:[1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]}[k];
 if(d){e.preventDefault();const big=false;select(d[0]?nextRow(sel.fr,d[0]):sel.fr,sel.fc+d[1],e.shiftKey);return;}
 if(k==='Tab'){e.preventDefault();select(sel.fr,sel.fc+(e.shiftKey?-1:1));return;}
 if(k==='Enter'){e.preventDefault();if(MODE==='edit'&&CAN&&!COMMENTING)startEdit(null,true);else select(nextRow(sel.fr,e.shiftKey?-1:1),sel.fc);return;}
 if(k==='F2'&&MODE==='edit'){e.preventDefault();startEdit(null,true);return;}
 if(k==='Home'){e.preventDefault();select(sel.fr,1);return;}
 if(k==='PageDown'){e.preventDefault();select(sel.fr+20,sel.fc);return;}
 if(k==='PageUp'){e.preventDefault();select(sel.fr-20,sel.fc);return;}
 if((k==='Delete'||k==='Backspace')&&MODE==='edit'&&CAN&&!COMMENTING){e.preventDefault();clearSel();return;}
 if(k.length===1&&MODE==='edit'&&CAN&&!COMMENTING){e.preventDefault();startEdit(k,true);return;}
});
function toggle(kind){
 const list=cells(),on=list.every(r=>{const s=(cell(r)||{}).s;return s&&s[kind];});
 styleSel(s=>{if(on)delete s[kind];else s[kind]=true;return s;});
}

// ---------------------------------------------------------------- the bars
const bar=document.createElement('div');bar.id='bar';document.body.appendChild(bar);
const FMTS=[['','General'],['#,##0','1,234'],['#,##0.00','1,234.56'],['0%','12%'],['0.0%','12.3%'],['#,##0;(#,##0)','(1,234) if negative'],['$#,##0','$1,234'],['$#,##0.00','$1,234.56'],['$#,##0;($#,##0)','($1,234) if negative'],['€#,##0','€1,234'],['€#,##0.00','€1,234.56'],['£#,##0','£1,234'],['£#,##0.00','£1,234.56'],['"₹"#,##0','₹1,234'],['¥#,##0','¥1,234'],['yyyy-mm-dd','2026-12-31'],['d mmm yyyy','31 Dec 2026']];
StudioPill.build(bar,{back:showBack,items:['<span id="edst"></span>',
 {id:'cm',label:'Comment',icon:'cm',title:'Comment on a cell (C)'},showBack&&{id:'dl',icon:'ex',title:'Export'},'sep',
 {id:'vwbtn',label:'View',icon:'ey',title:'Switch to view mode (M)'}]});
// The formatting tools live in the shared top tool bar (StudioPill.toolbar). Each keeps a page id (dom) so the handlers below find it.
const TBI=StudioPill.toolbar.icons;
const TB=StudioPill.toolbar({items:[{id:'undo',dom:'undo',tip:'Undo (⌘Z)',html:TBI.undo},{id:'redo',dom:'redo',tip:'Redo (⇧⌘Z)',html:TBI.redo},{id:'paint',dom:'pf',tip:'Paint format: copy how these cells look, then click where to use it',html:TBI.paint},'sep',
 {id:'bold',dom:'bb',tip:'Bold (⌘B)',html:TBI.bold},{id:'italic',dom:'bi',tip:'Italic (⌘I)',html:TBI.italic},{id:'underline',dom:'bu',tip:'Underline (⌘U)',html:TBI.underline},'sep',
 {id:'fill',dom:'bgc',tip:'Fill colour',color:'#FFF2CC',glyph:'fill'},{id:'tcolor',dom:'tcc',tip:'Text colour',color:'#0F2038',glyph:'text'},{id:'nof',dom:'nof',tip:'Remove fill and text colour',html:'∅',more:true},'sep',
 {id:'numfmt',dom:'fm',tip:'Number format',options:FMTS},
 {id:'align',dom:'al',tip:'Align',options:[['','Align'],['left','Left'],['center','Centre'],['right','Right']]},
 {id:'wrap',dom:'bw',tip:'Wrap text in the cell',html:TBI.wrap},
 {id:'borders',dom:'bd',tip:'Borders',options:[['','Borders'],['all','All borders'],['outer','Outer border'],['top','Top border'],['bottom','Bottom border'],['none','No borders']]},
 {id:'rows',dom:'rc',tip:'Insert or delete rows and columns at the selection',options:[['','Rows & columns'],['ir','Insert row above'],['ib','Insert row below'],['ic','Insert column left'],['id','Insert column right'],['dr','Delete row'],['dc','Delete column']]},
 {id:'sort',dom:'so',tip:'Sort the rows by the selected column (select a range, or one cell to sort the whole list around it; its heading stays on top)',options:[['','Sort'],['asc','Sort A to Z'],['desc','Sort Z to A']]},
 {id:'filter',dom:'fl',tip:'Filter: show only the rows you want',html:TBI.filter},
 {id:'freeze',dom:'fz',tip:'Freeze rows and columns so they stay in view while you scroll',options:[['0,0','Freeze: none'],['1,0','Freeze: 1 row'],['2,0','Freeze: 2 rows'],['3,0','Freeze: 3 rows'],['0,1','Freeze: 1 col'],['1,1','Freeze: 1 row, 1 col']]},
 {id:'decm',dom:'dm',tip:'Fewer decimals',html:'<span class="g sp">.0←</span>',more:true},{id:'decp',dom:'dp',tip:'More decimals',html:'<span class="g sp">.00→</span>',more:true},
 {id:'ask',tip:'Leave a request for your agent on these cells',ask:true}
 ],onTool:id=>{if(id==='ask')askAgent();else if(id==='filter')toggleFilter();else if(id==='paint')paintStart();}});
$('#cm').insertAdjacentHTML('beforeend','<span class="badge" style="display:none"></span>');
$$('#bar button').forEach(b=>{if(!b.textContent.trim()&&!b.id.match(/^(bb|bi|nof)$/))b.classList.add('ic');});
const pb=document.createElement('div');pb.className='pbar';
StudioPill.buildPresent(pb,{back:showBack,menuLabel:'Tabs',extras:STATIC?[{p:'pr',icon:'pr',title:'Print'}]:[{p:'cmt',icon:'cm',title:'Comments',cls:'mo'}].concat(showBack?[{p:'ex',icon:'ex',title:'Export'}]:[])});
document.body.appendChild(pb);
const pm=document.createElement('div');pm.className='pmenu';document.body.appendChild(pm);
PHU=StudioPill.phone.init({pb:pb,title:'Tabs',hint:'Tap a cell to leave a comment',toggle:()=>setCommenting(!COMMENTING),pick:k=>gotoTab(+k),rows:()=>S.tabs.map((t,k)=>({n:k+1,t:t.name,k:k,cur:k===ti}))});
pb.addEventListener('click',e=>{e.stopPropagation();const el=e.target.closest('[data-p]'),a=el&&el.dataset.p;if(!a)return;
 if(a==='prev')gotoTab(ti-1);else if(a==='next')gotoTab(ti+1);
 else if(a==='seek'){const r=el.getBoundingClientRect();gotoTab(Math.round((e.clientX-r.left)/r.width*(S.tabs.length-1)));}
 else if(a==='sec')pm.style.display=pm.style.display==='block'?'none':'block';
 else if(a==='ex')openExport(el);else if(a==='pr')print();});
pm.addEventListener('click',e=>{e.stopPropagation();const d=e.target.closest('[data-pg]');if(d){pm.style.display='none';gotoTab(+d.dataset.pg);}});
document.addEventListener('click',e=>{if(!pm.contains(e.target)&&!pb.contains(e.target))pm.style.display='none';},true);
function openExport(el){const tn=encodeURIComponent(T().name);StudioPill.exportMenu(el,[{label:'Excel',hint:'.xlsx: formulas, formats and widths kept',href:base+'export.xlsx'},{label:'CSV, this tab',hint:'.csv: the values as shown',href:base+'export.csv?tab='+tn},'sep',{label:'PDF',hint:'.pdf: every tab, landscape',href:base+'export.pdf'},{label:'PNG images',hint:'.png, or a zip with one image per tab',href:base+'export.png'},{label:'Print',hint:'Use the browser print dialog',fn:()=>print()},{label:'Markdown',hint:'.md: every tab as a table',href:base+'export.md'},{label:'Web page',hint:'.html: a read-only copy in one file',href:base+'export.html'}]);}
if($('#dl'))$('#dl').onclick=e=>openExport(e.currentTarget);$('#undo').onclick=doUndo;$('#redo').onclick=doRedo;updUndo();$('#vwbtn').onclick=()=>setMode('present');$('#cm').onclick=()=>setCommenting(!COMMENTING);
$('#bb').onmousedown=$('#bi').onmousedown=e=>e.preventDefault();
$('#bb').onclick=()=>toggle('b');$('#bi').onclick=()=>toggle('i');
$('#bu').onmousedown=$('#bw').onmousedown=$('#dm').onmousedown=$('#dp').onmousedown=e=>e.preventDefault();
$('#bu').onclick=()=>toggle('u');$('#bw').onclick=()=>toggle('wrap');
$('#bd').onchange=e=>{const v=e.target.value;e.target.value='';if(!v)return;const q=rect();
 styleSel((st,ref)=>{if(v==='none'){delete st.bd;return st;}const m=/^([A-Z]+)(\d+)$/.exec(ref),r=+m[2],c=colN(m[1]);let sd='';
  if(v==='all')sd='lrtb';else{if(r===q.r1&&(v==='outer'||v==='top'))sd+='t';if(r===q.r2&&(v==='outer'||v==='bottom'))sd+='b';if(v==='outer'){if(c===q.c1)sd+='l';if(c===q.c2)sd+='r';}}
  if(sd){const all=new Set((st.bd||'')+sd);st.bd=[...'lrtb'].filter(k=>all.has(k)).join('');}return st;});gr.focus();};
// decimals: add or remove a decimal place on the number format of the selected cells
function nextFmt(m,d){m=m||'';if(m.includes(';')){const p=m.split(';').map(x=>/[#0]/.test(x)?nextFmt(x,d):x);return p.includes(null)?null:p.join(';');}const bare=m.replace(/\[[^\]]*\]|"[^"]*"/g,'');if(/[ymdhs]/i.test(bare)&&!/[#0]/.test(bare))return null;
 if(!m)m='0';const hit=/\.(0+)/.exec(m),cur=hit?hit[1].length:0,n=Math.max(0,Math.min(8,cur+d));if(n===cur)return m;
 if(hit)return m.replace(/\.0+/,n?'.'+'0'.repeat(n):'');const i=m.lastIndexOf('0');return i<0?m:m.slice(0,i+1)+'.'+'0'.repeat(n)+m.slice(i+1);}
function decimals(d){const f=(cell(refOf(sel.ar,sel.ac))||{}).m||'',n=nextFmt(f,d);if(n===null){toast('Decimals apply to number formats');return;}if(n!==f){styleSel(null,n);}}
$('#dm').onclick=()=>decimals(-1);$('#dp').onclick=()=>decimals(1);
// ---- rows, columns and sorting: the server moves the cells and rewrites formulas; Undo puts back the whole sheet as the server sent it
function shiftRef(ref,axis,at,delta){const m=/^([A-Z]+)(\d+)$/.exec(ref);if(!m)return ref;let r=+m[2],c=colN(m[1]);const n=axis==='r'?r:c;let k;
 if(delta>0)k=n>=at?n+delta:n;else{const d=-delta;k=n>=at+d?n+delta:n>=at?at:n;}
 return axis==='r'?refOf(k,c):refOf(r,k);}
function shiftComments(axis,at,delta){const nm=T().name;COMMENTS.forEach(k=>{const m=/^(.*)!([A-Z]+\d+)$/.exec(k.blockId||'');if(m&&m[1]===nm)k.blockId=nm+'!'+shiftRef(m[2],axis,at,delta);});}
// the list around a cell: every row and column up to the first empty one
function region(r,c){const t=T(),full=(r1,r2,c1,c2)=>{for(let i=r1;i<=r2;i++)for(let j=c1;j<=c2;j++)if(shown(refOf(i,j))!=='')return true;return false;},b={r1:r,r2:r,c1:c,c2:c};let go=true;
 while(go){go=false;if(b.r1>1&&full(b.r1-1,b.r1-1,b.c1,b.c2)){b.r1--;go=true;}if(b.r2<t.rows&&full(b.r2+1,b.r2+1,b.c1,b.c2)){b.r2++;go=true;}
  if(b.c1>1&&full(b.r1,b.r2,b.c1-1,b.c1-1)){b.c1--;go=true;}if(b.c2<t.ncols&&full(b.r1,b.r2,b.c2+1,b.c2+1)){b.c2++;go=true;}}
 return b;}
const headed=b=>{let n=0;for(let c=b.c1;c<=b.c2;c++){const x=cell(refOf(b.r1,c));if(!x||x.t==='')continue;if(x.n||!(x.s&&x.s.b))return false;n++;}return n>0;};
// ---- filter: a funnel on each heading opens the list of values to show
function setFilter(f){const t=T(),o=t.filter;return run([{op:'filter',tab:t.name,range:f&&f.range,hide:f&&f.hide}],[{op:'filter',tab:t.name,range:o&&o.range,hide:o&&o.hide}]);}
function toggleFilter(){commitEdit();if(T().filter){setFilter(null);return;}
 const q=rect(),b=q.r1===q.r2?region(sel.ar,sel.ac):q;if(b.r2<=b.r1){toast('Click inside a list with headings first, then Filter');return;}
 setFilter({range:refOf(b.r1,b.c1)+':'+refOf(b.r2,b.c2),hide:{}});}
let fpop=null;
function fpClose(){if(fpop){fpop.remove();fpop=null;}}
function fpOpen(c,btn){
 const was=fpop&&+fpop.dataset.c===c;fpClose();if(was)return;const f=T().filter,b=boxOf(f.range),k=colL(c),off=new Set((f.hide||{})[k]||[]),vals=new Set();
 for(let r=b.r1+1;r<=b.r2;r++)vals.add(shown(k+r));const list=[...vals].sort((x,y)=>x===''?1:y===''?-1:x.localeCompare(y,undefined,{numeric:true}));
 const p=document.createElement('div');p.className='fpop';p.dataset.c=c;fpop=p;
 p.innerHTML='<input type="text" placeholder="Find a value" aria-label="Find a value" spellcheck="false"><div class="fa"><button type="button" data-a="all">All</button><button type="button" data-a="none">None</button></div><div class="fl"></div><div class="fz"><button type="button" data-a="clear">Show everything</button><button type="button" class="pri" data-a="ok">Apply</button></div>';
 const q=p.querySelector('input'),box=p.querySelector('.fl'),match=()=>{const s=q.value.trim().toLowerCase();return s?list.filter(v=>v.toLowerCase().includes(s)):list;};
 const draw=()=>{const m=match();box.innerHTML=m.slice(0,300).map(v=>'<label><input type="checkbox" data-i="'+list.indexOf(v)+'"'+(off.has(v)?'':' checked')+'><span>'+(v===''?'<em>Blank</em>':esc(v))+'</span></label>').join('')+(m.length>300?'<div class="fm">'+(m.length-300)+' more. Type above to find one</div>':m.length?'':'<div class="fm">No such value</div>');};
 draw();q.oninput=draw;
 box.onchange=e=>{const v=list[+e.target.dataset.i];if(e.target.checked)off.delete(v);else off.add(v);};
 const save=h=>{fpClose();const hide={...(f.hide||{})};if(h.length)hide[k]=h;else delete hide[k];setFilter({range:f.range,hide});gr.focus({preventScroll:true});};
 p.addEventListener('click',e=>{const a=e.target.dataset.a;if(a==='all'||a==='none'){match().forEach(v=>a==='all'?off.delete(v):off.add(v));draw();}
  else if(a==='clear')save([]);else if(a==='ok'){const h=list.filter(v=>off.has(v));if(h.length===list.length){toast('Leave at least one value ticked');return;}save(h);}});
 p.addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Escape'){fpClose();gr.focus({preventScroll:true});}else if(e.key==='Enter')p.querySelector('[data-a="ok"]').click();});
 document.body.appendChild(p);const r=btn.getBoundingClientRect();p.style.left=Math.max(8,Math.min(r.right-p.offsetWidth,innerWidth-p.offsetWidth-8))+'px';p.style.top=Math.min(r.bottom+6,innerHeight-p.offsetHeight-8)+'px';q.focus();
}
document.addEventListener('mousedown',e=>{if(fpop&&!e.target.closest('.fpop,.fb'))fpClose();});
gr.addEventListener('scroll',fpClose);
// ---- paint format: the look of the selected cells, repeated over the next cells you click or drag across
function paintSync(){document.body.classList.toggle('painting',!!painter);TB.state('paint',{on:!!painter});}
function paintStart(){commitEdit();if(painter)painter=null;else{const q=rect();painter=[];for(let r=q.r1;r<=q.r2;r++)if(!HID.has(r)){const a=[];for(let c=q.c1;c<=q.c2;c++){const o=rawOf(refOf(r,c));a.push({fmt:o.fmt,s:o.s});}painter.push(a);}if(!painter.length)painter=null;}paintSync();}
function paintHere(){
 const src=painter,q=rect(),one=q.r1===q.r2&&q.c1===q.c2;painter=null;paintSync();if(!(CAN&&MODE==='edit'))return;
 const m={},inv={},rows=[];for(let r=q.r1;r<=MAXR&&(one?rows.length<src.length:r<=q.r2);r++)if(!HID.has(r))rows.push(r);
 const c2=Math.min(MAXC,one?q.c1+src[0].length-1:q.c2);if(rows.length*(c2-q.c1+1)>MAXR){toast('Select fewer cells');return;}
 rows.forEach((r,i)=>{for(let c=q.c1;c<=c2;c++){const ref=refOf(r,c);inv[ref]=rawOf(ref);m[ref]=src[i%src.length][(c-q.c1)%src[0].length];}});setCells(m,inv);
}
function structure(op,axis,at,delta){
 const cm0=JSON.parse(JSON.stringify(COMMENTS));
 return send([op]).then(j=>{if(!j)return;
  if(axis){shiftComments(axis,at,delta);cmPersist().catch(()=>{});}
  undo.push({f:[op],i:[{op:'set_tabs',tabs:j.prev.tabs}],cm:cm0,cm1:axis?JSON.parse(JSON.stringify(COMMENTS)):null});if(undo.length>100)undo.shift();redo=[];
  applyResult(j);updUndo();renderPins();});}
$('#rc').onchange=e=>{const v=e.target.value;e.target.value='';if(!v)return;const q=rect(),t=T().name,hid=[...HID].filter(r=>r>=q.r1&&r<=q.r2).length,nr=q.r2-q.r1+1-(v==='dr'?0:hid),nc=q.c2-q.c1+1;
 if(v==='dr'&&hid){toast('The filter hides some of these rows. Take the filter off to delete them');return;}
 if(v==='ir')structure({op:'insert_rows',tab:t,at:q.r1,count:nr},'r',q.r1,nr);
 else if(v==='ib')structure({op:'insert_rows',tab:t,at:q.r2+1,count:nr},'r',q.r2+1,nr);
 else if(v==='ic')structure({op:'insert_cols',tab:t,at:q.c1,count:nc},'c',q.c1,nc);
 else if(v==='id')structure({op:'insert_cols',tab:t,at:q.c2+1,count:nc},'c',q.c2+1,nc);
 else if(v==='dr')structure({op:'delete_rows',tab:t,at:q.r1,count:nr},'r',q.r1,-nr);
 else if(v==='dc')structure({op:'delete_cols',tab:t,at:q.c1,count:nc},'c',q.c1,-nc);
 gr.focus();};
$('#so').onchange=e=>{const v=e.target.value;e.target.value='';if(!v)return;const q=rect(),single=q.r1===q.r2&&q.c1===q.c2,t=T(),fr=(t.freeze||{}).rows||0;
 let rng,header=false;
 const f=t.filter&&boxOf(t.filter.range);
 if(single){const inF=f&&sel.ar>=f.r1&&sel.ar<=f.r2&&sel.ac>=f.c1&&sel.ac<=f.c2,b=inF?f:region(sel.ar,sel.ac);rng=refOf(b.r1,b.c1)+':'+refOf(b.r2,b.c2);header=!!inF||b.r1<=fr||headed(b);}
 else rng=refOf(q.r1,q.c1)+':'+refOf(q.r2,q.c2);
 structure({op:'sort',tab:t.name,range:rng,by:colL(single?sel.ac:q.c1<=sel.ac&&sel.ac<=q.c2?sel.ac:q.c1),desc:v==='desc',header:header});gr.focus();};
[['bgc','bg','Fill colour','No fill'],['tcc','color','Text colour','Default text colour']].forEach(([id,key,title,none])=>{const b=$('#'+id);b.onmousedown=e=>e.preventDefault();
 b.onclick=()=>StudioPill.palette(b,{title:title,value:((rawOf(refOf(sel.fr,sel.fc))||{}).s||{})[key],clearLabel:none,
  onPick:v=>{b.querySelector('.cb').style.background=v;styleSel(s=>{s[key]=v;return s;});},onClear:()=>styleSel(s=>{delete s[key];return s;})});});
$('#nof').onclick=()=>styleSel(s=>{delete s.bg;delete s.color;return s;});
$('#al').onchange=e=>{const v=e.target.value;if(!v)return;styleSel(s=>{s.al=v;return s;});e.target.value='';gr.focus();};
$('#fm').onchange=e=>{styleSel(null,e.target.value);gr.focus();};
$('#fz').onchange=e=>{if(!e.target.value)return;const v=e.target.value.split(',').map(Number),t=T(),o=t.freeze||{rows:0,cols:0};if(v[0]===o.rows&&v[1]===o.cols)return;run([{op:'freeze',tab:t.name,rows:v[0],cols:v[1]}],[{op:'freeze',tab:t.name,rows:o.rows||0,cols:o.cols||0}]);gr.focus();};
function setMode(m){
 if(m==='edit'&&StudioPill.phone.is())m='present';
 if(m==='edit'&&!(CAN||CANC)){toast('You can view this sheet but not edit or comment on it');return;}
 commitEdit();fpClose();if(painter){painter=null;paintSync();}MODE=m;try{if(!matchMedia('(prefers-reduced-motion:reduce)').matches&&innerWidth>700){var b=document.body;b.classList.add('glide');clearTimeout(window.__gl);window.__gl=setTimeout(function(){b.classList.remove('glide')},520);}}catch(e){}document.body.classList.toggle('mode-edit',m==='edit');document.body.classList.toggle('mode-present',m==='present');document.body.classList.toggle('ro',m!=='edit'||!CAN);
 try{sessionStorage.setItem('shMode'+location.pathname,m);}catch(e){}
 if(m==='present'&&COMMENTING)setCommenting(false);
 TB.enable(CAN);
 fx.readOnly=!(m==='edit'&&CAN);renderTabs();
}
// ---------------------------------------------------------------- comments pinned to a cell (the same comments.json a deck or doc uses)
const CTYPES=['Change a value','Fix a formula','Add something','Delete something','Other'];
function cmPersist(){return fetch(base+'comments.json',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(COMMENTS,null,1)}).then(r=>{if(!r.ok)throw new Error(r.status===403?'You can view this sheet but not comment on it':'Not saved ('+r.status+')');toast('Comment saved');}).catch(e=>toast(e.message));}
function renderPins(){
 if(tbl)$$('td.cm',tbl).forEach(x=>x.classList.remove('cm'));
 COMMENTS.forEach(k=>{if(k.status==='done')return;const m=/^(.*)!([A-Z]+\d+)$/.exec(k.blockId||'');if(!m||m[1]!==T().name)return;const p=parseRef(m[2]),td=p&&tdAt(p[0],p[1]);if(td)td.classList.add('cm');});
 const n=COMMENTS.filter(c=>c.status!=='done').length,bd=$('#cm .badge');bd.textContent=n;bd.style.display=n?'':'none';if(PHU)PHU.badge(n);
}
function cmClose(){if(cmPop){cmPop.remove();cmPop=null;}document.body.classList.remove('cmsheet');}
function cmCell(r,c,e,range){
 const ref=refOf(r,c),id=T().name+'!'+ref,old=range?null:COMMENTS.find(k=>k.blockId===id&&k.status!=='done')||COMMENTS.find(k=>k.blockId===id);
 const tg={kind:'cell',tab:T().name,ref:ref,text:(editText(ref)||'(empty)').slice(0,120)};if(cell(ref)&&cell(ref).f!=null)tg.shown=shown(ref);if(range)tg.range=range;
 cmOpen(old||{id:Date.now().toString(36),blockId:id,title:T().name+' '+ref+(shown(ref)?': '+shown(ref).slice(0,50):''),page:1,type:'Change a value',text:'',target:tg,status:'open',isNew:true},e.clientX,e.clientY);
}
// Ask agent: a comment on the selected cells, which the agent finds with get_open_comments
function askAgent(){
 commitEdit();const q=rect(),td=tdAt(sel.fr,sel.fc)||gr,b=td.getBoundingClientRect(),one=q.r1===q.r2&&q.c1===q.c2;
 cmCell(q.r1,q.c1,{clientX:b.right-10,clientY:b.bottom-10},one?'':refOf(q.r1,q.c1)+':'+refOf(q.r2,q.c2));
}
function cmOpen(c,cx,cy){
 cmClose();const pop=document.createElement('div');pop.className='cmpop';
 pop.style.cssText='left:'+Math.max(8,Math.min(cx+16,innerWidth-356))+'px;top:'+Math.max(8,Math.min(cy+16,innerHeight-330))+'px';
 const ro=!CANC;
 pop.innerHTML='<div class="hd">Comment <span>'+esc((c.target&&c.target.tab||'')+' '+(c.target&&(c.target.range||c.target.ref)||''))+'</span></div>'
  +'<select>'+CTYPES.map(t=>'<option'+(t===c.type?' selected':'')+'>'+t+'</option>').join('')+'</select>'
  +'<textarea rows="4" placeholder="What should change? Be as specific as you like."></textarea>'
  +'<div class="bt"><button data-a="x">'+(ro?'Close':'Cancel')+'</button>'+(ro?'':(c.isNew?'':'<button class="dg" data-a="d">Delete</button><button data-a="m">'+(c.status==='done'?'Reopen':'Mark done')+'</button>')+'<button class="pri" data-a="s">Save</button>')+'</div>';
 if(c.reply){const rp=document.createElement('div');rp.className='rp';const lb=document.createElement('b');lb.textContent=(c.status==='done'?'IMPLEMENTED':'REPLY')+(c.replyAt?' · '+c.replyAt:'');rp.appendChild(lb);rp.appendChild(document.createTextNode(c.reply));pop.querySelector('.hd').after(rp);}
 const ta=pop.querySelector('textarea'),sel_=pop.querySelector('select');ta.value=c.text;ta.readOnly=ro;{const rp=c.target&&c.target.ref&&parseRef(c.target.ref);StudioPill.phone.cmpop(pop,sel_,rp&&tdAt(rp[0],rp[1]));}
 pop.style.userSelect='text';
 pop.addEventListener('click',e=>{e.stopPropagation();const a=e.target.dataset&&e.target.dataset.a;if(!a)return;
  if(a==='s'){if(!ta.value.trim()){ta.focus();return;}c.text=ta.value.trim();c.type=sel_.value;delete c.isNew;if(!COMMENTS.includes(c))COMMENTS.push(c);}
  else if(a==='d'){COMMENTS=COMMENTS.filter(x=>x!==c);}
  else if(a==='m'){c.status=c.status==='done'?'open':'done';}
  if(a!=='x'){cmPersist();renderPins();}cmClose();});
 pop.addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Escape')cmClose();});
 document.body.appendChild(pop);cmPop=pop;if(!ro&&!StudioPill.phone.is())ta.focus();
}
function setCommenting(v){
 if(v&&!CANC){toast('You can view this sheet but not comment on it');return;}
 COMMENTING=v;document.body.classList.toggle('commenting',v);$('#cm').classList.toggle('on',v);if(PHU)PHU.commenting(v);
 if(!v)cmClose();else{commitEdit();toast('Click a cell to comment on it. Esc to finish');}
}
document.addEventListener('mousedown',e=>{if(cmPop&&!cmPop.contains(e.target)&&!e.target.closest('td'))cmClose();});

// ---------------------------------------------------------------- go
if(!STATIC)fetch(base+'comments.json',{credentials:'same-origin'}).then(r=>r.ok?r.json():[]).catch(()=>[]).then(j=>{COMMENTS=Array.isArray(j)?j:[];renderPins();});
(async()=>{
 if(STATIC){CAN=false;CANC=false;}else try{const r=await fetch('/api/me'+(lib?'?deck='+encodeURIComponent(lib):''),{credentials:'same-origin'});if(r.ok){const j=await r.json();if(j&&j.role){CAN=['editor','admin'].includes(j.role);CANC=CAN||j.role==='commenter';}}}catch(e){}
 if(!CANC){$('#cm').style.display='none';const mb=pb.querySelector('[data-p="cmt"]');if(mb)mb.remove();}
 let m0='present';try{m0=/mode=edit/.test(location.search)?'edit':(sessionStorage.getItem('shMode'+location.pathname)||'present');}catch(e){}
 setMode(m0==='edit'&&(CAN||CANC)?'edit':'present');
 renderTabs();
})();
$('.shhd h1').textContent=S.title||'Sheet';
setMode('present');render();gr.focus({preventScroll:true});
addEventListener('resize',()=>{});
})();
