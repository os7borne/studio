if(/[?&]thumb\b/.test(location.search))document.documentElement.classList.add('thumb');

const slides=[...document.querySelectorAll('.slide')];
let i=0;
let CTXW=0,RAILW=0;
/* Phones: a portrait phone (under 700px wide) or a phone held sideways. They get a one-row bar, a slide list sheet, swipe, and comments (no editing). */
const PHQ=matchMedia('(max-width:700px),(max-height:500px) and (pointer:coarse)'),PH=()=>PHQ.matches,PHP=()=>matchMedia('(max-width:700px)').matches;
document.body.classList.add('deck','phui');var PHU=null;
function fit(){const ph=PH()&&PHP(),I=(!PH()&&innerWidth>700&&document.body.classList.contains('mode-edit'))?14:0,TBH=I&&document.body.classList.contains('tbon')?48:0,w=innerWidth-2*I-CTXW-RAILW,s=Math.min((w-(ph?32:0))/1440,(innerHeight-2*I-TBH)/810),st=document.getElementById('stage');st.style.left=(I+RAILW+w/2)+'px';st.style.transform='translate(-50%,-50%) scale('+s+')';
 if(ph){const sh=810*s,top=document.body.classList.contains('cmsheet')?60:52+Math.max(0,(innerHeight-52-92-sh-130)/2);st.style.top=(top+sh/2)+'px';st.style.setProperty('--ips',String(1/s));const c=document.querySelector('.pcap');if(c)c.style.top=(top+sh+22)+'px';}
 else{st.style.top=TBH?(I+TBH+(innerHeight-2*I-TBH)/2)+'px':'';st.style.setProperty('--ips','1');}
 const t=document.querySelector('.edtb');if(t)t.style.left=(I+RAILW+w/2)+'px';}
function show0(n){i=Math.max(0,Math.min(slides.length-1,n));slides.forEach((s,k)=>s.classList.toggle('on',k===i));location.hash='#'+(i+1);if(typeof pbUpdate==='function')pbUpdate();if(typeof repin==='function')repin();}
addEventListener('resize',fit);if(PHQ.addEventListener)PHQ.addEventListener('change',()=>{if(typeof phSync==='function')phSync();fit();});addEventListener('hashchange',()=>{const n=(parseInt(location.hash.slice(1))||1)-1;if(n!==i)show(n);});
addEventListener('keydown',e=>{
 if(['ArrowRight','PageDown',' ','Enter'].includes(e.key)){e.preventDefault();show(i+1);}
 else if(['ArrowLeft','PageUp','Backspace'].includes(e.key)){e.preventDefault();show(i-1);}
 else if(e.key==='Home')show(0);else if(e.key==='End')show(slides.length-1);
 else if(e.key==='f'){document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();}
});
document.getElementById('stage').addEventListener('click',e=>{const g=e.target.closest('[data-go]');if(g){e.stopPropagation();const v=g.dataset.go;if(v==='+1')show(i+1);else if(v==='-1')show(i-1);else show(parseInt(v)-1);return;}const r=e.currentTarget.getBoundingClientRect();show(e.clientX<r.left+r.width*0.2?i-1:i+1);});

/* ---- inline text editing, saved to edits.json (via serve.py) with a browser fallback ---- */
VIZ.renderAll();
const INLINE=new Set(['B','I','EM','STRONG','BR','SPAN','A','SUP','SUB','U']);
const EDS=[];const ORIG={};let editing=false;const EDITS={};const ORIGM={};
/* Boxes people add to a slide are kept in edits.json too: {add:'text',h,x,y,w} under <slide id>:a..., {add:'image',src,iw,x,y,s} under <slide id>:p... */
const isMed=k=>/:([mv]\d+|p\w+)$/.test(k),isAdd=k=>/:[ap][a-z]\w+$/.test(k);const mt=el=>el.dataset.el?(el.closest('.ic')||el):el;const keyOf=el=>el.dataset.ed||el.dataset.el;
const byKey=k=>{const e=document.querySelector('#stage [data-ed="'+k+'"],#stage [data-el="'+k+'"]');return e?mt(e):null;};
const medSig=el=>el.classList.contains('viz')?el.dataset.spec:el.tagName==='IMG'?(el.dataset.o||el.getAttribute('src')||''):('svg'+el.innerHTML.length);
const picUrl=n=>/^data:image\//.test(n)?n:'assets/'+n;
function setPic(t,n){if(n){t.dataset.src=n;t.src=picUrl(n);t.style.objectFit='contain';}else if(t.dataset.src&&!isAdd(t.dataset.el)){delete t.dataset.src;t.src=ORIGM[t.dataset.el];t.style.objectFit='';}}
function addBox(k,e){ // put an added text box or picture on its slide, once
 const have=byKey(k);if(have)return have;const sid=k.slice(0,k.lastIndexOf(':')),sl=slides.find(s=>(s.dataset.sid||'')===sid);if(!sl)return null;
 const el=document.createElement(e.add==='image'?'img':'div');el.className='addb';
 if(e.add==='image'){el.alt='';el.dataset.el=k;el.setAttribute('width',e.iw||400);ORIGM[k]='';setPic(el,e.src);el.style.objectFit='';}
 else{el.dataset.ed=k;ORIG[k]='';el.innerHTML=e.h||'';EDS.push(el);if(editing)el.setAttribute('contenteditable','true');}
 sl.appendChild(el);setPos(el,e.x||0,e.y||0);return el;}
function getScale(t){const v=parseFloat(t.style.scale);return v>0?v:1;}
function setScale(t,s){t.style.scale=String(Math.round(s*1000)/1000);t.style.transformOrigin='0 0';}
const initSlide=(sl,si)=>{let n=0;const sid=sl.dataset.sid||String(si);sl.querySelectorAll('*').forEach(el=>{
 if(el.closest('svg,.pn,.footer'))return;
 if(el.parentElement&&el.parentElement.closest('[data-ed]'))return;
 const hasText=[...el.childNodes].some(c=>c.nodeType===3&&c.textContent.trim());
 if(!hasText)return;
 if([...el.children].some(c=>!INLINE.has(c.tagName)))return;
 const k=sid+':'+(n++);el.dataset.ed=k;ORIG[k]=el.innerHTML;EDS.push(el);});
 let mi=0,vi=0;sl.querySelectorAll('img,svg,.viz').forEach(el=>{const vz=el.closest('.viz');if((el.parentElement&&el.parentElement.closest('svg'))||el.closest('[data-ed]')||(vz&&vz!==el))return;el.dataset.el=sid+(el.classList.contains('viz')?':v'+(vi++):':m'+(mi++));ORIGM[el.dataset.el]=medSig(el);});};
slides.forEach(initSlide);
const tb=document.createElement('div');tb.className='edtb';
const IC=StudioPill.ICONS;
const BACK=!VIEW_ONLY&&/^\/[^\/]+\/(deck\.html)?$/.test(location.pathname);
StudioPill.build(tb,{back:BACK,items:['<span id="edst"></span>',
 {id:'dlbtn',label:'Download changes',hidden:1,title:'Download your edits and comments as one file'},
 {id:'imbtn',label:'Import changes',hidden:1,title:'Load a changes file'},'sep',
 {id:'edbtn',label:'Edit',icon:'ed',title:'Edit text, move and resize (E)'},{id:'cmbtn',label:'Comment',icon:'cm',title:'Add comments (C)'},{id:'slbtn',label:'Slides',icon:'sl',title:'Show or hide the slide thumbnails'},
 typeof SOURCES!=='undefined'&&SOURCES&&!VIEW_ONLY&&{id:'ctbtn',label:'Context',icon:'ct',title:'Everything this deck was built from'},BACK&&{id:'exbtn',icon:'ex',title:'Export'},'sep',
 {id:'pmbtn',label:'View',icon:'ey',title:'Switch to view mode (M)'}]});
document.body.appendChild(tb);
const st=t=>{document.getElementById('edst').textContent=t||'';};
let saveT=null;
/* Storage adapter. Default: the studio server (GET and PUT next to the page). A host can define window.DECK_STORE = {load(name)->Promise<json>, save(name, text)->Promise} before this script to store edits and comments elsewhere. */
const SK=location.pathname.replace(/[^\w]+/g,'_');
const store=window.DECK_STORE||{load:n=>fetch(n+'?'+Date.now()).then(r=>{if(!r.ok)throw 0;return r.json();}),save:(n,b)=>fetch(n,{method:'PUT',headers:{'Content-Type':'application/json'},body:b}).then(r=>{if(!r.ok)throw 0;})};
function showXfer(){['dlbtn','imbtn'].forEach(id=>{const b=document.getElementById(id);if(b)b.style.display='';});}
/* Saving: every change is saved a moment after it is made. Only the keys that changed are sent, one request at a time; what fails is sent again. */
let PEND={},sending=null,retryT=null;
const saveNote=t=>{if(window.__tbSaved)window.__tbSaved(t);};
if(!store.patch&&!window.DECK_STORE)store.patch=c=>fetch('save-edits',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({changes:c})}).then(async r=>{if(!r.ok){const e=new Error((await r.json().catch(()=>({}))).error||('Not saved ('+r.status+')'));e.code=r.status;throw e;}});
function persist(keys){
 try{localStorage.setItem('deck_edits'+SK,JSON.stringify(EDITS,null,1));}catch(e){}
 keys.forEach(k=>{PEND[k]=EDITS[k]===undefined?null:EDITS[k];});return pump();
}
function pump(){
 if(sending)return sending;clearTimeout(retryT);if(!Object.keys(PEND).length)return Promise.resolve(true);
 const c=PEND;PEND={};saveNote('saving');
 sending=(store.patch?store.patch(c):store.save('edits.json',JSON.stringify(EDITS,null,1))).then(()=>true,e=>{PEND=Object.assign(c,PEND);
   if(location.protocol==='file:'||window.DECK_STORE||[404,405,501].includes(e.code)){PEND={};showXfer();st('Saved in this browser only. Use Download changes to keep a copy');saveNote('');return true;}
   saveNote('error');st(e.code?e.message:'Not saved. Trying again');if(!e.code||e.code>=500)retryT=setTimeout(pump,4000);return false;})
  .then(ok=>{sending=null;if(!ok)return false;if(Object.keys(PEND).length)return pump();if(!DIRTY.size)saveNote('saved');if(/^Not saved/.test(document.getElementById('edst').textContent))st(editing?'Editing. Esc to finish':'');return true;});
 return sending;
}
function setW(el,w){el.style.width=w+'px';el.style.maxWidth='none';if(el.parentElement&&/flex/.test(getComputedStyle(el.parentElement).display))el.style.flex='none';}
function clrW(el){el.style.scale='';el.style.transformOrigin='';el.style.width='';el.style.maxWidth='';el.style.flex='';el.style.translate='';if(el.dataset.zp){if(el.dataset.zp==='2')el.style.position='';el.style.zIndex='';delete el.dataset.zp;}}
function getPos(el){const m=(el.style.translate||'').match(/(-?[\d.]+)px\s+(-?[\d.]+)px/);return m?[parseFloat(m[1]),parseFloat(m[2])]:[0,0];}
function setPos(el,x,y){el.style.translate=x+'px '+y+'px';if(!el.dataset.zp){el.dataset.zp='1';if(getComputedStyle(el).position==='static'){el.style.position='relative';el.dataset.zp='2';}el.style.zIndex='6';}}
function applyEdits(){Object.keys(EDITS).forEach(k=>{const ad=!!EDITS[k].add;if(ad&&!addBox(k,EDITS[k]))return;if(isMed(k)){const t=byKey(k);if(t&&(ad||EDITS[k].o===ORIGM[k])){if(EDITS[k].src)setPic(t,EDITS[k].src);if(ad)t.style.objectFit='';if(EDITS[k].s)setScale(t,EDITS[k].s);if(EDITS[k].x||EDITS[k].y)setPos(t,EDITS[k].x||0,EDITS[k].y||0);if(EDITS[k].d){t.dataset.spec=JSON.stringify(EDITS[k].d);VIZ.draw(t);}if(EDITS[k].del){t.style.display='none';t.dataset.del='1';}}return;}const el=document.querySelector('[data-ed="'+k+'"]');if(el&&(ad||EDITS[k].o===ORIG[k])){if(EDITS[k].h!==undefined)el.innerHTML=EDITS[k].h;if(EDITS[k].w)setW(el,EDITS[k].w);if(EDITS[k].x||EDITS[k].y)setPos(el,EDITS[k].x||0,EDITS[k].y||0);if(EDITS[k].del){el.style.display='none';el.dataset.del='1';}}});
 document.getElementById('edreset').style.display=Object.keys(EDITS).length?'':'none';}
function loadEdits(){
 const fromLS=()=>{try{return JSON.parse(localStorage.getItem('deck_edits'+SK)||'{}');}catch(e){return {};}};
 if(VIEW_ONLY&&BAKED){Object.assign(EDITS,BAKED.edits||{});applyEdits();return;}
 store.load('edits.json').then(j=>{Object.assign(EDITS,j);}).catch(()=>{Object.assign(EDITS,BAKED?BAKED.edits||{}:{},fromLS());if(location.protocol==='file:')showXfer();}).finally(applyEdits);
}
function setEditing(v){if(v&&window.RLV<3)return;if(v&&commenting)setCommenting(false);editing=v;document.body.classList.toggle('editing',v);if(!v){rzHide();}document.getElementById('edbtn').classList.toggle('on',v);
 EDS.forEach(el=>{if(v)el.setAttribute('contenteditable','true');else el.removeAttribute('contenteditable');});
 if(!v&&document.activeElement)document.activeElement.blur();
 st(v?'Editing. Esc to finish':'');}
document.getElementById('edbtn').addEventListener('click',e=>{e.stopPropagation();setEditing(!editing);});
/* ---- top tool bar (edit mode): Bold, Italic, Underline and Link for the text box you are in. The bar is StudioPill.toolbar, shared with docs and sheets. ---- */
(function(){
 const TBI=StudioPill.toolbar.icons;
 const elOf=n=>n&&(n.nodeType===1?n:n.parentElement);
 const edEl=()=>{const s=getSelection();if(!s.rangeCount)return null;const e=elOf(s.anchorNode),el=e&&e.closest('[data-ed][contenteditable="true"]');return el||null;};
 const anchorIn=()=>{const s=getSelection(),e=s.rangeCount&&elOf(s.anchorNode);return e?e.closest('a'):null;};
 function linkBox(){
  const s=getSelection(),el=edEl();if(!el||!s.rangeCount)return;
  const r=s.getRangeAt(0).cloneRange(),a0=anchorIn();if(s.isCollapsed&&!a0)return;
  const back=()=>{if(!r.startContainer.isConnected||!el.contains(r.startContainer)){st('Select the text again, then add the link');return false;}el.focus();const ss=getSelection();ss.removeAllRanges();ss.addRange(r);return true;};
  StudioPill.toolbar.link(tb.querySelector('[data-t="link"]'),{href:a0?a0.getAttribute('href')||'':'',removable:!!a0,onError:st,
   onCancel:()=>{if(back())sync();},
   onApply:u=>{if(!back())return;if(!u)document.execCommand('unlink');else document.execCommand('createLink',false,u);el.dispatchEvent(new Event('input',{bubbles:true}));sync();}});
 }
 // Undo / Redo: a snapshot of every text box and picture after each change (up to 30 steps, until the page is reloaded)
 const keys=()=>{const o={};document.querySelectorAll('[data-ed],[data-el]').forEach(e=>{o[keyOf(e)]=1;});return Object.keys(o);};
 function snap(){const o={};keys().forEach(k=>{if(isMed(k)){const t=byKey(k);if(!t)return;const p=getPos(t);if(isAdd(k)&&t.dataset.del)return;o[k]={src:t.dataset.src||'',s:t.style.scale?getScale(t):0,x:p[0],y:p[1],del:t.dataset.del?1:0,d:t.classList.contains('viz')?t.dataset.spec:''};}
  else{const el=document.querySelector('[data-ed="'+k+'"]');if(!el)return;if(isAdd(k)&&el.dataset.del)return;const p=getPos(el);o[k]={h:el.innerHTML,w:el.style.width,x:p[0],y:p[1],del:el.dataset.del?1:0};}});return o;}
 function put(k,e){if(isMed(k)){const t=byKey(k);if(!t)return;clrW(t);if(t.tagName==='IMG')setPic(t,e.src);if(isAdd(k)&&!e.x&&!e.y)setPos(t,0,0);if(t.classList.contains('viz')&&e.d){t.dataset.spec=e.d;VIZ.draw(t);}if(e.s)setScale(t,e.s);if(e.x||e.y)setPos(t,e.x,e.y);if(e.del){t.style.display='none';t.dataset.del='1';}else{t.style.display='';delete t.dataset.del;}}
  else{const el=document.querySelector('[data-ed="'+k+'"]');if(!el)return;el.innerHTML=e.h;clrW(el);if(e.w)setW(el,parseFloat(e.w));if(e.x||e.y)setPos(el,e.x,e.y);if(e.del){el.style.display='none';el.dataset.del='1';}else{el.style.display='';delete el.dataset.del;}}}
 let hist=[],at=0,hT=null,applying=false;
 function commit(){clearTimeout(hT);hT=null;if(applying||!hist.length)return;const n=snap();if(JSON.stringify(n)===JSON.stringify(hist[at]))return;hist=hist.slice(0,at+1);hist.push(n);if(hist.length>31)hist.shift();at=hist.length-1;sync();}
 window.__dkReset=()=>{clearTimeout(hT);hT=null;hist=[];at=0;sync();};
 window.__dkNow=()=>{if(!hist.length)hist=[snap()],at=0;commit();};
 window.__dkCommit=()=>{if(!hist.length||applying)return;clearTimeout(hT);hT=setTimeout(commit,450);};
 function step(d){commit();const to=at+d;if(to<0||to>=hist.length)return;const from=hist[at],tgt=hist[to];applying=true;
  Object.keys(from).forEach(k=>{if(!(k in tgt)&&isAdd(k)){const t=byKey(k);if(t){t.style.display='none';t.dataset.del='1';DIRTY.add(k);}}});   // undoing 'add a box' takes it away
  Object.keys(tgt).forEach(k=>{if(JSON.stringify(tgt[k])!==JSON.stringify(from[k])){put(k,tgt[k]);DIRTY.add(k);}});
  at=to;applying=false;refresh();if(window.rzHide)rzHide();sync();}
 const tb=StudioPill.toolbar({
  items:[{id:'undo',tip:'Undo',html:TBI.undo},{id:'redo',tip:'Redo',html:TBI.redo},'sep',{id:'bold',tip:'Bold (Ctrl B)',html:TBI.bold},{id:'italic',tip:'Italic (Ctrl I)',html:TBI.italic},{id:'underline',tip:'Underline (Ctrl U)',html:TBI.underline},{id:'tcolor',tip:'Text colour',color:'#FFFFFF',glyph:'text'},'sep',
   {id:'link',tip:'Link (Ctrl K)',html:TBI.link},{id:'align',tip:'Align the text',options:[['left','Left'],['center','Centre'],['right','Right']]},{id:'fsize',tip:'Font size of the selected text',options:[['','Size'],['12','12'],['14','14'],['16','16'],['18','18'],['20','20'],['24','24'],['28','28'],['32','32'],['40','40'],['48','48'],['56','56'],['64','64']]},{id:'ul',tip:'Bulleted list',html:TBI.ul},{id:'ol',tip:'Numbered list',html:TBI.ol},'sep',{id:'textbox',tip:'Add a text box',html:TBI.textbox},{id:'image',tip:'Add a picture',html:TBI.image},'sep',{id:'clear',tip:'Clear formatting',html:TBI.clear,more:true},{id:'ask',tip:'Leave a request for your agent on this box',ask:true},
   '<span class="rg"><button type="button" id="edreset" class="txt" data-tip="Put every slide back as it was built" style="display:none">Reset edits</button></span>',
   {hint:'Press Edit to change the text'}],
  onTool:(id,btn)=>{
   if(id==='undo')step(-1);else if(id==='redo')step(1);
   else if(id==='bold'||id==='italic'||id==='underline'){document.execCommand(id);sync();}
   else if(id==='clear'){document.execCommand('removeFormat');document.execCommand('unlink');sync();}
   else if(id==='link')linkBox();
   else if(id==='textbox')newText();else if(id==='image')StudioPill.toolbar.pickImage({url:'upload-image',onError:st,onDone:newPic});
   else if(id==='ask'){const el=editing&&(edEl()||(rzEl&&rzEl.isConnected&&slides[i].contains(rzEl)?rzEl:null));if(!el){setCommenting(true);return;}const w=String(getSelection()||'').trim().slice(0,200),r=el.getBoundingClientRect();cmForEl(el,r.left,Math.max(60,Math.min(r.bottom,innerHeight-340)),w);}
   else if(id==='ul'||id==='ol'){const el=edEl();if(el){document.execCommand(id==='ul'?'insertUnorderedList':'insertOrderedList');el.dispatchEvent(new Event('input',{bubbles:true}));sync();}}
   else if(id==='fsize'){const el=edEl(),v=parseInt(btn.value,10);if(el&&v&&!getSelection().isCollapsed){document.execCommand('fontSize',false,'7');
    el.querySelectorAll('font[size="7"]').forEach(f=>{const sp=document.createElement('span');sp.style.fontSize=v+'px';while(f.firstChild)sp.appendChild(f.firstChild);sp.querySelectorAll('[style*="font-size"]').forEach(y=>{y.style.fontSize='';});f.replaceWith(sp);});
    el.dispatchEvent(new Event('input',{bubbles:true}));sync();}btn.value='';}
   else if(id==='tcolor'){const el=edEl();if(el)StudioPill.toolbar.textColor(btn,el,{onApply:c=>tb.state('tcolor',{color:c})});}
   else if(id==='align'){const el=edEl();if(el){document.execCommand('justify'+{left:'Left',center:'Center',right:'Right'}[btn.value]);el.dispatchEvent(new Event('input',{bubbles:true}));sync();}}
  }});
 let was=null;
 function sync(){
  const en=!VIEW_ONLY&&window.RLV>=3;if(en!==was){was=en;tb.enable(en);fit();}   // RLV arrives a moment after load
  const on=editing,el=on?edEl():null,s=getSelection(),inA=el?anchorIn():null;
  tb.idle(!on);
  if(on&&!hist.length)hist=[snap()],at=0;
  tb.state('undo',{dis:!(on&&at>0)});tb.state('redo',{dis:!(on&&at<hist.length-1)});
  ['bold','italic','underline'].forEach(n=>{let v=false;try{v=!!(el&&document.queryCommandState(n));}catch(e){}tb.state(n,{dis:!el,on:v});});
  tb.state('ul',{dis:!el,on:!!(el&&document.queryCommandState('insertUnorderedList'))});tb.state('ol',{dis:!el,on:!!(el&&document.queryCommandState('insertOrderedList'))});
  {let fs='';if(el&&!s.isCollapsed){const n=s.anchorNode,e=n&&(n.nodeType===1?n:n.parentElement),px=e?Math.round(parseFloat(getComputedStyle(e).fontSize)):0;if([12,14,16,18,20,24,28,32,40,48,56,64].includes(px))fs=String(px);}tb.state('fsize',{dis:!(el&&!s.isCollapsed),value:fs});}
  tb.state('clear',{dis:!el});tb.state('tcolor',{dis:!(el&&!s.isCollapsed)});
  {let al='left';if(el){const n=s.anchorNode,e=n&&(n.nodeType===1?n:n.parentElement),t=e?getComputedStyle(e).textAlign:'left';al=t==='center'?'center':(t==='right'||t==='end')?'right':'left';}tb.state('align',{dis:!el,value:al});}
  tb.state('link',{dis:!(el&&(!s.isCollapsed||inA)),on:!!inA});
 }
 document.addEventListener('selectionchange',sync);
 document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!e.shiftKey&&!e.altKey&&e.key.toLowerCase()==='k'&&editing&&edEl()){e.preventDefault();if(!tb.querySelector('[data-t="link"]').classList.contains('dis'))linkBox();}});
 new MutationObserver(sync).observe(document.body,{attributes:true,attributeFilter:['class']});
 window.__tbSaved=tb.saved;sync();
})();

document.getElementById('edreset').addEventListener('click',e=>{e.stopPropagation();if(!confirm('Put every slide back as it was built? This removes all edits made by hand, including text boxes and pictures added here.'))return;
 flush();if(window.__dkNow)window.__dkNow();const all=Object.keys(EDITS);
 all.forEach(k=>{const med=isMed(k),t=byKey(k);delete EDITS[k];if(!t)return;if(isAdd(k)){t.style.display='none';t.dataset.del='1';return;}clrW(t);t.style.display='';delete t.dataset.del;
  if(!med)t.innerHTML=ORIG[k];else if(t.tagName==='IMG')setPic(t,'');else if(t.classList.contains('viz')){t.dataset.spec=ORIGM[k];VIZ.draw(t);}});
 rzHide();persist(all);refresh();if(window.__dkNow)window.__dkNow();});

const rzh=document.createElement('div');rzh.className='rzknob';rzh.title='Drag to change width';document.body.appendChild(rzh);
const ICM={im:'<svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 4M15 9h.01"/></svg>',mv:'<svg viewBox="0 0 24 24"><path d="M12 3v18M3 12h18M12 3l-3 3M12 3l3 3M12 21l-3-3M12 21l3-3M3 12l3-3M3 12l3 3M21 12l-3-3M21 12l-3 3"/></svg>',cm:'<svg viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/></svg>',dl:'<svg viewBox="0 0 24 24"><path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13M10 11v6M14 11v6"/></svg>',tb:'<svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM4 10h16M4 15h16M10 5v14"/></svg>'};
const mvh=document.createElement('div');mvh.className='etb';
mvh.innerHTML='<button class="mvb" title="Drag to move">'+ICM.mv+'</button><button class="datab" title="Edit chart data" style="display:none">'+ICM.tb+'</button><button class="imgb" title="Replace this picture" style="display:none">'+ICM.im+'</button><button class="cmtb" title="Comment on this box">'+ICM.cm+'</button><button class="dlb" title="Delete (Del)">'+ICM.dl+'</button>';
document.body.appendChild(mvh);let mvDrag=null,hotEl=null;
const mvb=mvh.querySelector('.mvb'),cmtb=mvh.querySelector('.cmtb'),delh=mvh.querySelector('.dlb'),datab=mvh.querySelector('.datab'),imgb=mvh.querySelector('.imgb');
function rzHide(){vzClose();rzh.style.display='none';mvh.style.display='none';if(hotEl){hotEl.classList.remove('edhot');hotEl=null;}}
const SNAP=8;
function slideScale(el){return el.closest('.slide').getBoundingClientRect().width/1440;}
function snapTargets(el){const sl=el.closest('.slide');const sr=sl.getBoundingClientRect();const sc=sr.width/1440;
 const tt=sl.querySelector('.title');const M=tt?Math.max(10,Math.round((tt.getBoundingClientRect().left-sr.left)/sc)):30;
 const tx=[M,720,1440-M],ty=[M,405,810-M];
 sl.querySelectorAll('[data-ed],[data-el]').forEach(o=>{if(o===el||o.contains(el)||el.contains(o)||!o.offsetWidth||getComputedStyle(o).display==='none')return;
  const r=o.getBoundingClientRect();const l=(r.left-sr.left)/sc,rr=(r.right-sr.left)/sc,t=(r.top-sr.top)/sc,b=(r.bottom-sr.top)/sc;
  tx.push(l,(l+rr)/2,rr);ty.push(t,(t+b)/2,b);});
 return {sl,sc,tx,ty};}
function snapBest(vals,targets){let best=null;vals.forEach(v=>targets.forEach(t=>{const d=t-v;if(Math.abs(d)<=SNAP&&(best===null||Math.abs(d)<Math.abs(best.d)))best={d,t};}));return best;}
function snapGuides(T,xs,ys){T.sl.querySelectorAll('.snapg').forEach(g=>g.remove());
 xs.forEach(x=>{const g=document.createElement('div');g.className='snapg';g.style.cssText='position:absolute;pointer-events:none;z-index:24;background:#ff3d7f;left:'+x+'px;top:0;width:1px;height:810px';T.sl.appendChild(g);});
 ys.forEach(y=>{const g=document.createElement('div');g.className='snapg';g.style.cssText='position:absolute;pointer-events:none;z-index:24;background:#ff3d7f;top:'+y+'px;left:0;height:1px;width:1440px';T.sl.appendChild(g);});}
function snapClear(){document.querySelectorAll('.snapg').forEach(g=>g.remove());}
function snapMove(el,T){const r=el.getBoundingClientRect(),sr=T.sl.getBoundingClientRect();
 const l=(r.left-sr.left)/T.sc,rr=(r.right-sr.left)/T.sc,t=(r.top-sr.top)/T.sc,b=(r.bottom-sr.top)/T.sc;
 const bx=snapBest([l,(l+rr)/2,rr],T.tx),by=snapBest([t,(t+b)/2,b],T.ty);const p=getPos(el);
 setPos(el,Math.round((p[0]+(bx?bx.d:0))*10)/10,Math.round((p[1]+(by?by.d:0))*10)/10);
 snapGuides(T,bx?[bx.t]:[],by?[by.t]:[]);}
function snapResize(el,T){const r=el.getBoundingClientRect(),sr=T.sl.getBoundingClientRect();const rr=(r.right-sr.left)/T.sc;
 const bx=snapBest([rr],T.tx);if(bx)setW(el,Math.max(40,Math.round(el.offsetWidth+bx.d)));snapGuides(T,bx?[bx.t]:[],[]);}
let rzEl=null,rzDrag=null;
function rzPlace(el){datab.style.display=el.classList.contains('viz')?'flex':'none';imgb.style.display=el.tagName==='IMG'?'flex':'none';const med=!!el.dataset.el;const tg=mt(el);const r=tg.getBoundingClientRect();rzEl=el;rzh.classList.toggle('corner',med);
 rzh.style.left=r.right+'px';rzh.style.top=(med?r.bottom:r.top+r.height/2)+'px';rzh.style.display='block';
 const top=r.top-37;mvh.style.left=Math.max(6,r.left)+'px';mvh.style.top=(top<4?r.bottom+6:top)+'px';mvh.style.display='flex';
 if(hotEl&&hotEl!==tg)hotEl.classList.remove('edhot');tg.classList.add('edhot');hotEl=tg;}
let hovT=null,hovEl=null;
document.getElementById('stage').addEventListener('mouseover',e=>{if(!editing||rzDrag||mvDrag)return;
 let el=e.target.closest('[data-ed],[data-el]');if(el&&el.dataset.ed&&getComputedStyle(el).display==='inline')el=null;hovEl=el;
 if(!el){clearTimeout(hovT);return;}
 if(el===rzEl){clearTimeout(hovT);return;}
 clearTimeout(hovT);
 if(!rzEl||rzh.style.display!=='block'){rzPlace(el);return;}
 /* a toolbar is already showing: only switch if the pointer rests on the new box, so crossing a neighbouring box on the way to the toolbar does not steal it */
 hovT=setTimeout(()=>{if(hovEl===el&&!rzDrag&&!mvDrag)rzPlace(el);},240);});
mvh.addEventListener('mouseenter',()=>clearTimeout(hovT));rzh.addEventListener('mouseenter',()=>clearTimeout(hovT));
rzh.addEventListener('mousedown',e=>{e.preventDefault();e.stopPropagation();const t=mt(rzEl);rzDrag={x:e.clientX,y:e.clientY,w:t.offsetWidth,s0:getScale(t),med:!!rzEl.dataset.el,sc:slideScale(rzEl),T:snapTargets(t)};document.body.classList.add('dragging');});
addEventListener('mousemove',e=>{if(!rzDrag)return;if(rzDrag.med){const t=mt(rzEl);const dx=(e.clientX-rzDrag.x)/rzDrag.sc;setScale(t,Math.min(6,Math.max(.15,rzDrag.s0*(rzDrag.w*rzDrag.s0+dx)/(rzDrag.w*rzDrag.s0))));DIRTY.add(keyOf(rzEl));refresh();rzPlace(rzEl);return;}setW(rzEl,Math.max(40,Math.round(rzDrag.w+(e.clientX-rzDrag.x)/rzDrag.sc)));if(e.altKey)snapClear();else snapResize(rzEl,rzDrag.T);DIRTY.add(rzEl.dataset.ed);refresh();rzPlace(rzEl);});
mvb.addEventListener('mousedown',e=>{e.preventDefault();e.stopPropagation();const t=mt(rzEl);const p=getPos(t);mvDrag={x:e.clientX,y:e.clientY,px:p[0],py:p[1],sc:slideScale(rzEl),T:snapTargets(t)};document.body.classList.add('dragging');});
addEventListener('mousemove',e=>{if(!mvDrag)return;const t=mt(rzEl);setPos(t,Math.round(mvDrag.px+(e.clientX-mvDrag.x)/mvDrag.sc),Math.round(mvDrag.py+(e.clientY-mvDrag.y)/mvDrag.sc));if(e.altKey)snapClear();else snapMove(t,mvDrag.T);DIRTY.add(keyOf(rzEl));refresh();rzPlace(rzEl);});
function dragEnd(){rzDrag=null;mvDrag=null;snapClear();document.body.classList.remove('dragging');}
addEventListener('mouseup',dragEnd);addEventListener('blur',dragEnd);document.addEventListener('mouseleave',dragEnd);
function delSel(){if(!rzEl)return;const t=mt(rzEl);t.style.display='none';t.dataset.del='1';DIRTY.add(keyOf(rzEl));rzHide();refresh();}
delh.addEventListener('click',e=>{e.stopPropagation();delSel();});
const DIRTY=new Set();
const refresh=()=>{if(window.__dkCommit)window.__dkCommit();if(DIRTY.size){saveNote('saving');clearTimeout(saveT);saveT=setTimeout(flush,700);}document.getElementById('edreset').style.display=Object.keys(EDITS).length||DIRTY.size?'':'none';};
/* one box as it is on the page now -> what edits.json keeps for it, or undefined when it is back to the original */
function editOf(k){const t=byKey(k),med=isMed(k),add=isAdd(k);if(!t)return EDITS[k];const p=getPos(t),e={};
 if(add){if(t.dataset.del||(!med&&!t.textContent.trim()))return undefined;e.add=med?'image':'text';if(med)e.iw=+t.getAttribute('width');else e.h=t.innerHTML;}else e.o=med?ORIGM[k]:ORIG[k];
 if(med){if(t.dataset.src)e.src=t.dataset.src;if(t.style.scale)e.s=getScale(t);if(t.classList.contains('viz')&&t.dataset.spec!==ORIGM[k])e.d=JSON.parse(t.dataset.spec);}
 else{if(!add&&t.innerHTML!==ORIG[k])e.h=t.innerHTML;if(t.style.width)e.w=parseFloat(t.style.width);}
 if(p[0]||p[1]){e.x=p[0];e.y=p[1];}if(t.dataset.del)e.del=true;
 return add||Object.keys(e).length>1?e:undefined;}
function flush(){clearTimeout(saveT);if(!DIRTY.size)return pump();const keys=[...DIRTY];DIRTY.clear();keys.forEach(k=>{const e=editOf(k);if(e===undefined)delete EDITS[k];else EDITS[k]=e;});return persist(keys);}
/* ---- adding a text box or a picture to the slide on screen ---- */
function newBox(e,w,h){const sl=slides[i],k=sl.dataset.sid+':'+(e.add==='image'?'p':'a')+'z'+Date.now().toString(36)+Math.floor(Math.random()*1296).toString(36);
 let x=Math.round(720-w/2),y=Math.round(405-h/2);const sc=slideScale(sl),used=[...sl.querySelectorAll('.addb')].filter(b=>!b.dataset.del).map(b=>{const p=getPos(b),r=b.getBoundingClientRect();return {x:p[0],y:p[1],r:p[0]+r.width/sc,b:p[1]+r.height/sc};});
 const hits=(px,py)=>used.some(u=>px<u.r&&px+w>u.x&&py<u.b&&py+h>u.y);   // not on top of a box added earlier, when there is room
 {const ys=[y,...used.map(u=>u.b+16),...used.map(u=>u.y-h-16)].map(Math.round),xs=[x,...used.map(u=>u.r+16),...used.map(u=>u.x-w-16)].map(Math.round);
  const free=ys.flatMap(b=>xs.map(a=>[a,b])).filter(([a,b])=>a>=30&&b>=80&&a+w<=1410&&b+h<=770&&!hits(a,b)).sort((p,q)=>Math.hypot(p[0]-x,p[1]-y)-Math.hypot(q[0]-x,q[1]-y))[0];if(free)[x,y]=free;else x+=24*used.length%240,y+=24*used.length%240;}
 if(window.__dkNow)window.__dkNow();const el=addBox(k,Object.assign(e,{x,y}));DIRTY.add(k);return el;}
function newText(){if(!editing)setEditing(true);const el=newBox({add:'text',h:''},360,40);setW(el,360);rzPlace(el);el.focus();}
function newPic(src){if(!editing)setEditing(true);const im=new Image();im.onload=()=>{const w=Math.max(40,Math.round(Math.min(im.naturalWidth,560,420*im.naturalWidth/im.naturalHeight))),el=newBox({add:'image',src,iw:w},w,w*im.naturalHeight/im.naturalWidth);rzPlace(el);refresh();};im.onerror=()=>st('That picture could not be shown');im.src=picUrl(src);}
document.getElementById('stage').addEventListener('focusout',e=>{const el=e.target;if(!el.dataset||!el.dataset.ed||!isAdd(el.dataset.ed)||el.dataset.del||el.textContent.trim())return; // a text box left empty goes away
 setTimeout(()=>{if(document.activeElement===el||el.textContent.trim())return;el.style.display='none';el.dataset.del='1';DIRTY.add(el.dataset.ed);if(rzEl===el)rzHide();refresh();},0);});
imgb.addEventListener('click',e=>{e.stopPropagation();const t=rzEl;if(t&&t.tagName==='IMG')StudioPill.toolbar.pickImage({url:'upload-image',onError:st,onDone:src=>{if(window.__dkNow)window.__dkNow();t.addEventListener('load',()=>rzPlace(t),{once:true});setPic(t,src);DIRTY.add(t.dataset.el);refresh();}});});
document.addEventListener('paste',e=>{if(!editing||(e.target.closest&&e.target.closest('input,textarea')))return;const d=e.clipboardData,f=d&&[...d.files].find(x=>/^image\//.test(x.type));
 if(f&&!d.getData('text/plain')){e.preventDefault();e.stopPropagation();StudioPill.toolbar.uploadImage(f,{url:'upload-image',onError:st,onDone:newPic});}},true);
document.getElementById('stage').addEventListener('input',e=>{const el=e.target.closest('[data-ed]');if(!el)return;DIRTY.add(el.dataset.ed);refresh();rzPlace(el);});
function show(n){if(n!==i&&DIRTY.size)flush();show0(n);rzHide();cmClose();}
addEventListener('beforeunload',e=>{if(DIRTY.size||sending||Object.keys(PEND).length){flush();e.preventDefault();e.returnValue='';}});
document.getElementById('stage').addEventListener('paste',e=>{if(!editing)return;if(StudioPill.toolbar.pasteLink(e))return;e.preventDefault();document.execCommand('insertText',false,(e.clipboardData||window.clipboardData).getData('text/plain'));});
/* capture phase: while editing, keys type and clicks place the cursor instead of navigating */
addEventListener('keydown',e=>{
 if(e.key==='s'&&(e.metaKey||e.ctrlKey)&&mode==='edit'){e.preventDefault();e.stopPropagation();flush();return;}
 if(e.target.closest&&e.target.closest('.cmpop')){e.stopPropagation();if(e.key==='Escape')cmClose();return;}
 if(e.target.closest&&e.target.closest('.vzed')){e.stopPropagation();if(e.key==='Escape')vzClose();return;}
 if(editing&&rzEl&&rzEl.dataset.el&&(e.key==='Delete'||e.key==='Backspace')&&!(e.target.closest&&e.target.closest('[data-ed]'))){e.stopPropagation();e.preventDefault();delSel();return;}
 if(editing&&e.target.closest&&e.target.closest('[data-ed]')){
  e.stopPropagation();
  if(e.key==='Escape'){setEditing(false);}
  else if(e.key==='Enter'){const li=getSelection().anchorNode&&(getSelection().anchorNode.parentElement||{}).closest;if(isAdd(e.target.dataset.ed||'')&&li&&getSelection().anchorNode.parentElement.closest('li'))return;e.preventDefault();if(e.shiftKey||isAdd(e.target.dataset.ed||''))document.execCommand('insertLineBreak');else e.target.blur();}
  return;}
 if(e.key==='m'&&!e.metaKey&&!e.ctrlKey){e.stopPropagation();setMode(mode==='edit'?'present':'edit');}
 else if(e.key==='e'&&!e.metaKey&&!e.ctrlKey){e.stopPropagation();if(mode==='edit')setEditing(!editing);}
 else if(e.key==='c'&&!e.metaKey&&!e.ctrlKey){e.stopPropagation();if(mode==='edit')setCommenting(!commenting);}
 else if(e.key==='Escape'&&editing){setEditing(false);}
 else if(e.key==='Escape'&&commenting){setCommenting(false);}
},true);
document.getElementById('stage').addEventListener('click',e=>{if(commenting){if(e.target.closest('.cpin'))return;e.stopPropagation();e.preventDefault();cmNew(e);return;}if(editing){e.stopPropagation();e.preventDefault();}},true);

/* ---- chart and diagram data editor: a small table per viz, redraws live ---- */
const vzed=document.createElement('div');vzed.className='vzed';vzed.style.display='none';document.body.appendChild(vzed);
let vzEl=null,vzSp=null,vzHead=[],vzRows=[],vzSer=false;
function vzClose(){vzed.style.display='none';vzEl=null;}
function vzRead(){vzed.querySelectorAll('thead input').forEach((i,k)=>{vzHead[k+(vzSer?1:0)]=i.value;});vzed.querySelectorAll('tbody tr').forEach((tr,r)=>{tr.querySelectorAll('input').forEach((i,c)=>{vzRows[r][c]=i.value;});});}
function vzRender(){const kind=vzSp.kind;
 let h='<div class="vzh"><b>Edit data</b><span>'+kind+'</span></div><div class="vzt"><table><thead><tr>';
 vzHead.forEach((c,k)=>{h+=(vzSer&&k>0)?'<th><input value="'+String(c).replace(/"/g,'&quot;')+'"></th>':'<th>'+c+'</th>';});
 h+='<th></th></tr></thead><tbody>';
 vzRows.forEach((r,i)=>{h+='<tr>';r.forEach(v=>{h+='<td><input value="'+String(v==null?'':v).replace(/"/g,'&quot;')+'"></td>';});h+='<td><button class="vzx" data-i="'+i+'" title="Remove row">&times;</button></td></tr>';});
 h+='</tbody></table></div><div class="vzb"><button data-a="row">+ Row</button>'+(vzSer?'<button data-a="col">+ Series</button>':'')+'<i></i><button data-a="cancel">Cancel</button><button data-a="apply" class="on">Apply</button></div>';
 vzed.innerHTML=h;}
function vzOpen(el){const sp=JSON.parse(el.dataset.spec),tb=VIZ.table(sp);if(!tb){st('No data table for this '+sp.kind);return;}
 vzEl=el;vzSp=sp;vzHead=tb.head.slice();vzRows=tb.rows.map(r=>r.slice());vzSer=!!tb.cols;vzRender();vzed.style.display='block';
 const r=el.getBoundingClientRect(),w=vzed.offsetWidth;vzed.style.left=Math.max(8,Math.min(innerWidth-w-8,r.right+12>innerWidth-w-8?r.left:r.right+12))+'px';vzed.style.top=Math.max(8,Math.min(innerHeight-vzed.offsetHeight-8,r.top))+'px';}
vzed.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('button');if(!b)return;vzRead();
 if(b.classList.contains('vzx')){vzRows.splice(+b.dataset.i,1);vzRender();return;}
 const a=b.dataset.a;
 if(a==='row'){vzRows.push(vzHead.map(()=>''));vzRender();}
 else if(a==='col'){vzHead.push('Series '+vzHead.length);vzRows.forEach(r=>r.push(''));vzRender();}
 else if(a==='cancel')vzClose();
 else if(a==='apply'){const el=vzEl;try{const ns=VIZ.apply(vzSp,vzHead,vzRows);el.dataset.spec=JSON.stringify(ns);VIZ.draw(el);DIRTY.add(keyOf(el));refresh();vzClose();rzPlace(el);}catch(err){st('Could not apply: '+err.message);}}});
datab.addEventListener('click',e=>{e.stopPropagation();if(rzEl&&rzEl.classList.contains('viz'))vzOpen(rzEl);});
/* ---- comments: pinned notes saved to comments.json for Claude to apply ---- */
let commenting=false,COMMENTS=[],cmPop=null;
const cmbtn=document.getElementById('cmbtn');
function cmPersist(){const b=JSON.stringify(COMMENTS,null,1);try{localStorage.setItem('deck_comments'+SK,b);}catch(e){}
 store.save('comments.json',b).then(()=>st('Comments saved to comments.json')).catch(()=>{showXfer();st('Comments saved in this browser only. Use Download changes to keep a copy');});}
function cmSlide(c){/* comments follow their slide id, so reordering or deleting other slides keeps them on the right page */
 let k=c.slideId?slides.findIndex(s=>s.dataset.sid===c.slideId):-1;
 if(!c.slideId&&slides[c.slide-1]){c.slideId=slides[c.slide-1].dataset.sid;k=c.slide-1;cmDrift=true;}
 if(k<0){c.orphan=true;return 1;}
 if(c.orphan){delete c.orphan;cmDrift=true;}
 if(c.slide!==k+1){c.slide=k+1;cmDrift=true;}return k;}
let cmDrift=false;
function renderPins(){document.querySelectorAll('.cpin').forEach(p=>p.remove());const cnt={};cmDrift=false;let orph=0;
 COMMENTS.forEach(c=>{const k=cmSlide(c);const sl=slides[k];if(!sl)return;cnt[k]=(cnt[k]||0)+1;let px=c.x,py=c.y;if(c.orphan){px=60+34*orph;py=60;orph++;}
  const p=document.createElement('div');p.className='cpin'+(c.status==='done'?' done':'');p.textContent=c.status==='done'?'✓':cnt[k];
  p.style.left=px+'px';p.style.top=py+'px';if(c.target&&c.target.key&&!c.orphan)p.dataset.key=c.target.key;p.title=(c.orphan?'(original page was removed) ':'')+(c.status==='done'&&c.reply?'Implemented: '+c.reply+' | ':'')+c.text;
  p.addEventListener('click',e=>{e.stopPropagation();cmOpen(c,e.clientX,e.clientY);});sl.appendChild(p);});
 const n=COMMENTS.filter(c=>c.status!=='done').length;cmbtn.innerHTML=IC.cm+'Comment'+(n?'<span class="badge">'+n+'</span>':'');if(PHU)PHU.badge(n);
 if(cmDrift){cmDrift=false;cmPersist();}repin();}
function cmClose(){if(cmPop){cmPop.remove();cmPop=null;}if(document.body.classList.contains('cmsheet')){document.body.classList.remove('cmsheet');fit();}}
function cmTarget(el){const k=el.dataset.ed||el.dataset.el;const tg={key:k};
 if(el.classList.contains('viz')){tg.kind='chart or diagram';try{tg.text=JSON.parse(el.dataset.spec).kind;}catch(e){}}else if(el.tagName==='IMG'){tg.kind='image';tg.src=el.getAttribute('src');}else if(el.tagName.toLowerCase()==='svg'){tg.kind='icon or diagram';}else{tg.kind='text';tg.text=el.textContent.trim().slice(0,120);}
 const cx=el.closest('.card,.row,.pillar,.bx,.step,li');if(cx&&cx!==el)tg.context=cx.textContent.trim().replace(/\s+/g,' ').slice(0,80);return tg;}
function cmForEl(el,cx,cy,words){const sl=el.closest('.slide');const r=el.getBoundingClientRect(),sr=sl.getBoundingClientRect(),sc=sr.width/1440;const tg=cmTarget(el);if(words)tg.selection=words;
 cmOpen({id:Date.now().toString(36),slideId:sl.dataset.sid,title:(sl.querySelector('.title')||{}).textContent||'',slide:slides.indexOf(sl)+1,x:Math.round((r.right-sr.left)/sc),y:Math.round((r.top-sr.top)/sc),type:tg.kind==='text'?'Edit text':'Other',text:'',target:tg,status:'open',isNew:true},cx,cy);}
function cmNew(e){const sl=slides[i];const r=sl.getBoundingClientRect();const sc=r.width/1440;
 const t=document.elementFromPoint(e.clientX,e.clientY);const el=t&&t.closest('[data-ed],[data-el]');
 if(el){cmForEl(el,e.clientX,e.clientY);return;}
 const tg={kind:'area',text:t?(t.textContent||'').trim().slice(0,120):''};
 cmOpen({id:Date.now().toString(36),slideId:sl.dataset.sid,title:(sl.querySelector('.title')||{}).textContent||'',slide:i+1,x:Math.round((e.clientX-r.left)/sc),y:Math.round((e.clientY-r.top)/sc),type:'Edit text',text:'',target:tg,status:'open',isNew:true},e.clientX,e.clientY);}
let cmHot=null;
document.getElementById('stage').addEventListener('mouseover',e=>{if(!commenting)return;const el=e.target.closest&&e.target.closest('[data-ed],[data-el]');if(cmHot&&cmHot!==el)cmHot.classList.remove('cmhot');cmHot=el;if(el)el.classList.add('cmhot');});
function repin(){const sl=slides[i];const sr=sl.getBoundingClientRect(),sc=sr.width/1440;sl.querySelectorAll('.cpin[data-key]').forEach(p=>{const te=sl.querySelector('[data-ed="'+p.dataset.key+'"],[data-el="'+p.dataset.key+'"]');if(!te)return;const r=te.getBoundingClientRect();if(!r.width)return;p.style.left=((r.right-sr.left)/sc)+'px';p.style.top=((r.top-sr.top)/sc)+'px';});}
cmtb.addEventListener('click',e=>{e.stopPropagation();if(!rzEl)return;const b=cmtb.getBoundingClientRect();cmForEl(rzEl,b.left,b.bottom);});
function cmOpen(c,cx,cy){cmClose();const pop=document.createElement('div');pop.className='cmpop';
 pop.style.cssText='left:'+Math.max(8,Math.min(cx+16,innerWidth-356))+'px;top:'+Math.max(8,Math.min(cy+16,innerHeight-330))+'px';
 const types=['Edit text','Add text, image or icon','Delete something','Redesign this page','Other'];
 pop.innerHTML='<div class="hd">Comment <span>'+(c.orphan?'original page removed':'page '+c.slide)+(c.target&&c.target.kind?' &middot; '+c.target.kind:'')+'</span></div>'
  +'<select>'+types.map(t=>'<option'+(t===c.type?' selected':'')+'>'+t+'</option>').join('')+'</select>'
  +'<textarea rows="4" placeholder="What should change? Be as specific as you like."></textarea>'
  +'<div class="bt"><button data-a="x">Cancel</button>'+(c.isNew?'':'<button class="dg" data-a="d">Delete</button><button data-a="m">'+(c.status==='done'?'Reopen':'Mark done')+'</button>')+'<button class="pri" data-a="s">Save</button></div>';
 if(c.reply){const rp=document.createElement('div');rp.className='rp';const lb=document.createElement('b');lb.textContent=(c.status==='done'?'IMPLEMENTED':'REPLY')+(c.replyAt?' \u00b7 '+c.replyAt:'');rp.appendChild(lb);rp.appendChild(document.createTextNode(c.reply));pop.querySelector('.hd').after(rp);}
 const ta=pop.querySelector('textarea'),sel=pop.querySelector('select');ta.value=c.text;
 pop.addEventListener('click',e=>{e.stopPropagation();const a=e.target.dataset&&e.target.dataset.a;if(!a)return;
  if(a==='s'){if(!ta.value.trim()){ta.focus();return;}c.text=ta.value.trim();c.type=sel.value;delete c.isNew;if(!COMMENTS.includes(c))COMMENTS.push(c);}
  else if(a==='d'){COMMENTS=COMMENTS.filter(x=>x!==c);}
  else if(a==='m'){c.status=c.status==='done'?'open':'done';}
  if(a!=='x'){cmPersist();renderPins();}cmClose();});
 StudioPill.phone.cmpop(pop,sel);if(PH())fit();
 document.body.appendChild(pop);cmPop=pop;if(!PH())ta.focus();}
function setCommenting(v){if(v&&window.RLV<2)return;if(v&&editing)setEditing(false);commenting=v;if(v)repin();else if(cmHot){cmHot.classList.remove('cmhot');cmHot=null;}document.body.classList.toggle('commenting',v);cmbtn.classList.toggle('on',v);if(PHU)PHU.commenting(v);if(typeof phSync==='function')phSync();if(!v)cmClose();st(v?'Click the slide to comment. Esc to finish':'');}
cmbtn.addEventListener('click',e=>{e.stopPropagation();setCommenting(!commenting);});
function loadComments(){if(VIEW_ONLY){COMMENTS=(BAKED&&BAKED.comments)||[];renderPins();return;}
 store.load('comments.json').then(j=>{COMMENTS=j;}).catch(()=>{try{COMMENTS=JSON.parse(localStorage.getItem('deck_comments'+SK)||'null')||(BAKED&&BAKED.comments)||[];}catch(e){COMMENTS=[];}}).finally(renderPins);}
loadComments();

/* ---- presentation mode (clean, default) vs edit mode (all controls) ---- */
let mode='present';
const pb=document.createElement('div');pb.className='pbar';
StudioPill.buildPresent(pb,{back:BACK,menuLabel:'Sections',extras:(VIEW_ONLY?[]:[{p:'cmt',icon:'cm',title:'Comments',cls:'mo'}]).concat(BACK?[{p:'ex',icon:'ex',title:'Export'}]:[])});
document.body.appendChild(pb);
PHU=StudioPill.phone.init({pb:pb,title:'Slides',hint:'Tap the slide to leave a comment',toggle:()=>setCommenting(!commenting),pick:k=>show(+k),
 rows:()=>{const rows=[];let last='';slides.forEach((sl,k)=>{const t=sl.querySelector('.title'),g=k===0?'':((sl.querySelector('.tag')||{}).textContent||'').trim();if(g!==last){if(g)rows.push({g:g});last=g;}rows.push({n:k+1,t:((k===0?'Cover':(t?t.textContent:sl.dataset.sid))||'').trim(),k:k,cur:k===i});});return rows;}});
const pm=document.createElement('div');pm.className='pmenu';
const PM=[['Cover',1,1,''],['Summary and contents',2,2,'']].concat(SECS.map((s,k)=>[s[0],s[1],s[2],k+1])).concat([['Annexure',slides.length,slides.length,'']]);
pm.innerHTML=PM.map((m,k)=>(k===2||k===PM.length-1?'<hr>':'')+'<div data-pg="'+m[1]+'"><b>'+m[3]+'</b>'+m[0]+'<em>'+(m[1]===m[2]?m[1]:m[1]+'\u2013'+m[2])+'</em></div>').join('');
document.body.appendChild(pm);
const z2=n=>String(n).padStart(2,'0');
function pbUpdate(){pb.querySelector('.cur').textContent=z2(i+1);pb.querySelector('.tot').textContent=z2(slides.length);pb.querySelector('.trk b').style.width=((i+1)/slides.length*100)+'%';
 pm.querySelectorAll('div').forEach((d,k)=>d.classList.toggle('act',(i+1)>=PM[k][1]&&(i+1)<=PM[k][2]));
 pb.querySelector('[data-p="prev"]').disabled=i===0;pb.querySelector('[data-p="next"]').disabled=i===slides.length-1;if(typeof phSync==='function')phSync();}
pb.addEventListener('click',e=>{e.stopPropagation();const el=e.target.closest('[data-p]');const a=el&&el.dataset.p;if(!a)return;
 if(a==='prev')show(i-1);else if(a==='next')show(i+1);
 else if(a==='seek'){const r=el.getBoundingClientRect();show(Math.round((e.clientX-r.left)/r.width*(slides.length-1)));}
 else if(a==='sec'){if(PH())PHU.open();else pm.style.display=pm.style.display==='block'?'none':'block';}
 else if(a==='fs')document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
 else if(a==='ex')openExport(el);});
function openExport(el){const b=location.pathname.replace(/[^\/]*$/,'');StudioPill.exportMenu(el,[{label:'PowerPoint',hint:'.pptx: editable text, shapes, tables and charts',href:b+'export.pptx'},{label:'PDF',hint:'.pdf: every slide, 16:9, drawn like the page',href:b+'export.pdf'},{label:'PNG images',hint:'.zip: one image per slide',href:b+'export.png'},'sep',{label:'Markdown',hint:'.md: the text of every slide as an outline',href:b+'export.md'},{label:'Web page',hint:'.html: a view-only copy in one file',href:b+'export.html'}]);}
if(document.getElementById('exbtn'))document.getElementById('exbtn').addEventListener('click',e=>{e.stopPropagation();openExport(e.currentTarget);});
pm.addEventListener('click',e=>{e.stopPropagation();const d=e.target.closest('[data-pg]');if(!d)return;pm.style.display='none';show(parseInt(d.dataset.pg)-1);});
document.addEventListener('click',e=>{if(!pm.contains(e.target)&&!pb.contains(e.target))pm.style.display='none';},true);
addEventListener('hashchange',pbUpdate);
let pbT=null;
function pbWake(){pb.classList.remove('idle');clearTimeout(pbT);pbT=setTimeout(()=>{if(pm.style.display==='block'||pb.matches(':hover')){pbWake();return;}pb.classList.add('idle');},3000);}
addEventListener('mousemove',e=>{if(mode==='present'&&(e.clientY>innerHeight-170))pbWake();});
addEventListener('touchstart',()=>{if(mode==='present')pbWake();},{passive:true});
function setMode(m,force){
 if(VIEW_ONLY&&m!=='present')return;
 if(PH()&&m!=='present')m='present';
 if(m===mode&&!force)return;
 if(DIRTY.size)flush();
 mode=m;try{if(!matchMedia('(prefers-reduced-motion:reduce)').matches&&innerWidth>700){var b=document.body;b.classList.add('glide');clearTimeout(window.__gl);window.__gl=setTimeout(function(){b.classList.remove('glide')},520);}}catch(e){}document.body.classList.toggle('mode-edit',m==='edit');document.body.classList.toggle('mode-present',m==='present');
 try{sessionStorage.setItem('deck_mode',m);}catch(e){}
 if(m==='present'){setEditing(false);setCommenting(false);if(window.ctClose)window.ctClose();st('');}
 if(window.railR)railSync();
 else{pb.classList.remove('vis');pm.style.display='none';}
 fit();pbUpdate();if(m==='present')pbWake();}
document.querySelectorAll('a.bk').forEach(a=>a.addEventListener('click',e=>{if(DIRTY.size||sending){e.preventDefault();flush().then(ok=>{if(ok)location.href='/';});}}));
document.getElementById('pmbtn').addEventListener('click',e=>{e.stopPropagation();setMode('present');});
/* ---- changes file: for a deck opened from disk, which cannot write to its folder ---- */
document.getElementById('dlbtn').addEventListener('click',e=>{e.stopPropagation();const b=new Blob([JSON.stringify({studio:1,deck:document.title,edits:EDITS,comments:COMMENTS},null,1)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='deck-changes.json';document.body.appendChild(a);a.click();a.remove();st('Downloaded deck-changes.json. Put it back with: python3 -m studio import <deck folder> deck-changes.json');});
const imf=document.createElement('input');imf.type='file';imf.accept='.json,application/json';imf.style.display='none';document.body.appendChild(imf);
document.getElementById('imbtn').addEventListener('click',e=>{e.stopPropagation();imf.click();});
imf.addEventListener('change',()=>{const f=imf.files[0];if(!f)return;f.text().then(t=>{const j=JSON.parse(t);if(j.studio!==1)throw 0;Object.assign(EDITS,j.edits||{});const m={};COMMENTS.forEach(c=>m[c.id]=c);(j.comments||[]).forEach(c=>m[c.id]=c);COMMENTS=Object.values(m);
 try{localStorage.setItem('deck_edits'+SK,JSON.stringify(EDITS,null,1));localStorage.setItem('deck_comments'+SK,JSON.stringify(COMMENTS,null,1));}catch(e){}location.reload();}).catch(()=>st('That is not a studio changes file'));imf.value='';});
/* ---- slide structure: reorder, duplicate, delete, add. The server changes deck.json and rebuilds; edits and comments follow slide ids. ---- */
const slbtn=document.getElementById('slbtn'),slEsc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
/* ---- the slide rail: a live thumbnail of every slide down the left in edit mode. Click to go to a slide; drag to reorder; hover for duplicate and delete.
   Structure changes go to the server, which changes deck.json and rebuilds; saved edits and comments follow slide ids. ---- */
const rail=document.createElement('aside');rail.className='rail';rail.setAttribute('aria-label','Slides');rail.style.display='none';document.body.appendChild(rail);
const RT=152,RW=208;rail.style.setProperty('--rk',String(RT/1440));
const RI={dup:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
 del:'<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M6 6l1 14a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-14"/></svg>'};
let railIO=null,railPref='';try{railPref=localStorage.getItem('deck_rail')||'';}catch(e){}
const canStruct=()=>window.RLV>=3;
function railMsg(t){const m=rail.querySelector('.rmsg');if(m){m.textContent=t||'';m.style.display=t?'block':'none';}}
function railThumb(k){const s=slides[k],box=rail.querySelector('.rt[data-k="'+k+'"]');if(!s||!box)return;
 const c=s.cloneNode(true);c.classList.add('on');c.removeAttribute('id');c.querySelectorAll('[contenteditable]').forEach(x=>x.removeAttribute('contenteditable'));c.querySelectorAll('.cpin').forEach(x=>x.remove());
 box.textContent='';box.appendChild(c);box.dataset.f='1';}
function railBuild(){const secOf=sl=>{const g=sl.querySelector('.tag');return g?g.textContent.trim():'';},cs=canStruct();
 let h='<div class="rhd"><b>Slides</b><span>'+slides.length+'</span></div><div class="rmsg" style="display:none"></div><div class="rls">',last='';
 slides.forEach((sl,k)=>{const t=sl.querySelector('.title'),sec=k===0?'':secOf(sl),name=((k===0?'Cover':(t?t.textContent:sl.dataset.sid))||'').trim();
  if(sec!==last){if(sec)h+='<div class="rg">'+slEsc(sec)+'</div>';last=sec;}
  h+='<div class="rit'+(k===i?' cur':'')+'" data-k="'+k+'"'+(cs&&k?' draggable="true"':'')+' title="'+slEsc(name)+'"><span class="rn">'+(k+1)+'</span><div class="rt" data-k="'+k+'" role="img" aria-label="Slide '+(k+1)+': '+slEsc(name)+'"></div>'
   +(cs&&k?'<span class="rb"><button data-a="dup" title="Duplicate this slide" aria-label="Duplicate slide '+(k+1)+'">'+RI.dup+'</button><button data-a="del" title="Delete this slide" aria-label="Delete slide '+(k+1)+'">'+RI.del+'</button></span>':'')+'</div>';});
 rail.innerHTML=h+'</div>'+(cs?'<div class="rft"><button data-a="add" title="Add a slide after the current one">+ Add a slide</button></div>':'');
 if(railIO)railIO.disconnect();
 railIO=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting&&!e.target.dataset.f)railThumb(+e.target.dataset.k);}),{root:rail.querySelector('.rls'),rootMargin:'300px 0px'});
 rail.querySelectorAll('.rt').forEach(b=>railIO.observe(b));railCur();}
function railCur(){rail.querySelectorAll('.rit').forEach(x=>x.classList.toggle('cur',+x.dataset.k===i));const c=rail.querySelector('.rit.cur');if(c)c.scrollIntoView({block:'nearest'});}
function railShow(v){const was=RAILW;RAILW=v?RW:0;rail.style.display=v?'flex':'none';if(slbtn)slbtn.classList.toggle('on',v);if(v)railBuild();if(was!==RAILW)fit();}
function railSync(){window.railR=1;railShow(mode==='edit'&&!PH()&&railPref!=='0');}
/* Apply a slide change to the page that is open, without reloading: swap in the slides the server re-rendered (the new slide, and any whose page number moved),
   keep the others as they are, and stay in edit mode with the rail where it was. Returns false when the answer cannot be applied, and the caller reloads. */
function patchDeck(j,focusId,page){
 if(!j||!j.slide_html||!Array.isArray(j.slides)||!Array.isArray(j.secs))return false;
 const stage=document.getElementById('stage'),have=new Map(slides.map((sl,k)=>[k?sl.dataset.sid:'cover',sl])),tpl=document.createElement('template'),next=[],fresh=[];
 for(const id of ['cover'].concat(j.slides)){
  let el;
  if(j.slide_html[id]!==undefined){tpl.innerHTML=String(j.slide_html[id]).trim();el=tpl.content.firstElementChild;if(!el||!el.classList.contains('slide'))return false;fresh.push(el);}
  else{el=have.get(id);if(!el)return false;}
  next.push(el);
 }
 const rls=rail.querySelector('.rls'),ry=rls?rls.scrollTop:0;
 have.forEach(el=>{if(!next.includes(el))el.remove();});
 next.forEach(el=>stage.appendChild(el));
 slides.length=0;next.forEach(el=>slides.push(el));
 for(let k=EDS.length-1;k>=0;k--)if(!EDS[k].isConnected)EDS.splice(k,1);
 fresh.forEach(el=>{try{VIZ.renderAll(el);}catch(e){}});
 next.forEach((el,k)=>{if(fresh.includes(el))initSlide(el,k);});
 Object.entries(j.edits||{}).forEach(([sid,ed])=>{Object.keys(EDITS).forEach(k=>{if(k.startsWith(sid+':'))delete EDITS[k];});Object.assign(EDITS,ed);});
 SECS.length=0;j.secs.forEach(x=>SECS.push(x));
 applyEdits();
 if(editing)EDS.forEach(el=>el.setAttribute('contenteditable','true'));
 if(window.__dkReset)window.__dkReset();
 const want=focusId&&j.slides.includes(focusId)?j.slides.indexOf(focusId)+1:(page||1)-1;
 show0(Math.max(0,Math.min(slides.length-1,want)));
 if(RAILW){railBuild();const r2=rail.querySelector('.rls');if(r2)r2.scrollTop=ry;railCur();}
 if(CTXW)ctBuild();
 if(typeof phSync==='function')phSync();
 if(VIEW_ONLY)renderPins();else loadComments();
 return true;
}
function slApply(ops,focusId,page){
 if(DIRTY.size||sending||Object.keys(PEND).length){flush().then(ok=>ok?slApply(ops,focusId,page):railMsg('Your last edit is not saved yet, so the slides were not changed.'));return;}
 railMsg('Working...');
 fetch('apply-ops',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ops})}).then(r=>r.json().then(j=>({ok:r.ok,j}))).then(({ok,j})=>{
  if(!ok){railMsg(j.error||'Could not change the slides');return;}
  let done=false;try{done=patchDeck(j,focusId,page);}catch(e){done=false;}
  if(done){railMsg('');return;}
  location.hash='#'+(focusId?j.slides.indexOf(focusId)+2:page);location.reload();})
 .catch(()=>railMsg('Changing slides needs the studio server: python3 -m studio serve <deck folder>. Or edit deck.json, or run: python3 -m studio slides <deck folder> ...'));}
rail.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('button'),it=e.target.closest('.rit');
 if(b){const a=b.dataset.a;if(a==='add'){slApply([{op:'add',after:slides[i].dataset.sid}],null,i+2);return;}
  if(!it)return;const k=+it.dataset.k,id=slides[k].dataset.sid;
  if(a==='dup')slApply([{op:'dup',id}],null,k+2);
  else if(a==='del'&&confirm('Delete page '+(k+1)+'? Its saved edits and comments stay in the files but no longer show anywhere.'))slApply([{op:'delete',id}],null,Math.min(k+1,slides.length-1));
  return;}
 if(it){show(+it.dataset.k);railCur();}});
let railDrag=null;
const railDrop=()=>{railDrag=null;rail.querySelectorAll('.rit').forEach(x=>x.classList.remove('drag','dbefore','dafter'));};
rail.addEventListener('dragstart',e=>{const it=e.target.closest('.rit');if(!it||!canStruct()){return;}railDrag=+it.dataset.k;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',String(railDrag));it.classList.add('drag');});
rail.addEventListener('dragover',e=>{if(railDrag==null)return;const it=e.target.closest('.rit');if(!it)return;e.preventDefault();rail.querySelectorAll('.rit').forEach(x=>x.classList.remove('dbefore','dafter'));
 const k=+it.dataset.k;if(k===railDrag)return;const r=it.getBoundingClientRect(),after=k===0||e.clientY>r.top+r.height/2;it.classList.add(after?'dafter':'dbefore');});
rail.addEventListener('drop',e=>{e.preventDefault();const it=e.target.closest('.rit');if(railDrag==null||!it){railDrop();return;}
 const k=+it.dataset.k,from=railDrag,r=it.getBoundingClientRect(),after=k===0||e.clientY>r.top+r.height/2;railDrop();if(k===from)return;
 const id=slides[from].dataset.sid;slApply([after?{op:'move',id,after:slides[k].dataset.sid}:{op:'move',id,before:slides[k].dataset.sid}],id);});
rail.addEventListener('dragend',railDrop);
slbtn.addEventListener('click',e=>{e.stopPropagation();const on=rail.style.display==='none';railPref=on?'1':'0';try{localStorage.setItem('deck_rail',railPref);}catch(er){}railShow(on&&mode==='edit'&&!PH());});
addEventListener('hashchange',()=>{if(window.railR)railCur();});
{let t=null;const stg=document.getElementById('stage');
 new MutationObserver(()=>{clearTimeout(t);t=setTimeout(()=>{if(RAILW&&rail.querySelector('.rt[data-k="'+i+'"]'))railThumb(i);},600);}).observe(stg,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['style','src','d','class']});}
window.railR=1;

/* ---- context: every file, link and answer this deck was built from (decks/<name>/sources.json) ---- */
const ctbtn=document.getElementById('ctbtn');
if(ctbtn){
const ctp=document.createElement('aside');ctp.className='ctp';ctp.style.display='none';ctp.setAttribute('aria-label','Context for this deck');document.body.appendChild(ctp);
let ctTab='all';
const SRC_GROUPS=SOURCES.groups||[],SRC_N=SRC_GROUPS.reduce((a,g)=>a+g.items.length,0);
ctbtn.insertAdjacentHTML('beforeend','<span class="ctn">'+SRC_N+'</span>');
const ctRow=it=>'<div class="ctr"><span class="ctg">'+slEsc(it.tag||'')+'</span><div class="ctt"><b>'+slEsc(it.name)+'</b><span>'+slEsc(it.note||'')+'</span></div>'+(it.href?'<a href="'+slEsc(it.href)+'" target="_blank" rel="noopener">View</a>':'')+'</div>';
function ctBuild(){const sid=slides[i]?slides[i].dataset.sid:'';let h='<div class="cth"><div><span class="cte">Context</span><h2>'+slEsc(SOURCES.title||'Everything this deck was built from')+'</h2><p>'+(SRC_N?SRC_N+' sources in '+SRC_GROUPS.length+' groups. Nothing outside this list was used.':'No sources recorded.')+'</p></div><button data-a="close" title="Close" aria-label="Close context">&times;</button></div>';
 h+='<div class="ctab"><button data-t="all" class="'+(ctTab==='all'?'on':'')+'">All sources</button><button data-t="this" class="'+(ctTab==='this'?'on':'')+'">This slide</button></div><div class="ctl">';
 if(ctTab==='all'){SRC_GROUPS.forEach(g=>{h+='<section><div class="cgh"><b>'+slEsc(g.name)+'</b><span>'+g.items.length+'</span></div>'+g.items.map(ctRow).join('')+'</section>';});}
 else{const m=[];SRC_GROUPS.forEach(g=>g.items.forEach(it=>{if((it.slides||[]).includes(sid))m.push(it);}));h+=m.length?'<section>'+m.map(ctRow).join('')+'</section>':'<div class="ctempty">No sources are linked to this slide yet. Add a <code>slides</code> list to a source in sources.json to link it here.</div>';}
 ctp.innerHTML=h+'</div><div class="ctf"><button data-a="copy">Copy as a list</button></div>';}
function ctOpen(){ctBuild();ctp.style.display='flex';ctbtn.classList.add('on');CTXW=440;fit();try{sessionStorage.setItem('deck_ctp','1');}catch(e){}}
function ctClose(){ctp.style.display='none';ctbtn.classList.remove('on');CTXW=0;fit();try{sessionStorage.removeItem('deck_ctp');}catch(e){}}
ctp.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('button');if(!b)return;
 if(b.dataset.a==='close')ctClose();
 else if(b.dataset.t){ctTab=b.dataset.t;ctBuild();}
 else if(b.dataset.a==='copy'){const t=SRC_GROUPS.map(g=>g.name+'\n'+g.items.map(it=>'- '+it.name+(it.note?': '+it.note:'')).join('\n')).join('\n\n');try{navigator.clipboard.writeText(t);b.textContent='Copied';setTimeout(()=>{b.textContent='Copy as a list';},1500);}catch(x){}}});
ctbtn.addEventListener('click',e=>{e.stopPropagation();ctp.style.display==='none'?ctOpen():ctClose();});
addEventListener('hashchange',()=>{if(ctp.style.display!=='none'&&ctTab==='this')ctBuild();});
addEventListener('keydown',e=>{if(e.key==='Escape'&&ctp.style.display!=='none')ctClose();});
window.ctClose=()=>{if(ctp.style.display!=='none')ctClose();};
try{if(sessionStorage.getItem('deck_ctp')&&mode==='edit')ctOpen();}catch(e){}
}
window.RLV=4;/* what this person may do here: 1 view, 2 comment, 3 edit. Local use and exported files are unrestricted; the server enforces it either way. */
if(BACK){fetch('/api/me?deck='+encodeURIComponent(location.pathname.split('/')[1]),{cache:'no-store'}).then(r=>r.ok?r.json():null).then(m=>{if(!m)return;window.RLV={viewer:1,commenter:2,editor:3,admin:4}[m.role]||1;
 const hide=(id)=>{const b=document.getElementById(id);if(b)b.style.display='none';};
 if(RLV<3){['edbtn','slbtn','edreset'].forEach(hide);if(editing)setEditing(false);}
 if(RLV<2){hide('cmbtn');if(commenting)setCommenting(false);const mb=pb.querySelector('[data-p="cmt"]');if(mb)mb.remove();}
 const st0=document.getElementById('edst');if(st0&&RLV<3)st0.textContent=RLV<2?'View only':'You can comment';}).catch(()=>{});}
{let m0='present';try{m0=/mode=edit/.test(location.search)?'edit':(sessionStorage.getItem('deck_mode')||'present');}catch(e){}setMode(VIEW_ONLY||PH()?'present':m0,true);}
loadEdits();
fit();show0((parseInt(location.hash.slice(1))||1)-1);
railSync();

/* ---- phone: header, caption, slide list sheet, swipe (comments reuse the desktop code, shown as a bottom sheet) ---- */
const phd=document.createElement('header');phd.className='phd';phd.innerHTML=(BACK?'<a class="phb" href="/" aria-label="Back to the studio library">'+IC.back+'</a>':'')+'<h1></h1><span class="phc">Commenting</span>';document.body.appendChild(phd);
phd.querySelector('h1').textContent=document.title;
const pcap=document.createElement('div');pcap.className='pcap';pcap.innerHTML='<span class="pct"></span><div class="pcn"></div><div class="pch"></div>';document.body.appendChild(pcap);
function phSync(){if(!window.phR)return;const s=slides[i];if(!s)return;const t=s.querySelector('.title'),g=s.querySelector('.tag');
 pcap.querySelector('.pct').textContent=g&&i>0?g.textContent.trim():'';pcap.querySelector('.pct').style.display=g&&i>0?'':'none';
 pcap.querySelector('.pcn').textContent=((i===0?'Cover':(t?t.textContent:''))||'').trim();
 const n=COMMENTS.filter(c=>c.status!=='done'&&c.slideId===s.dataset.sid).length;
 pcap.querySelector('.pch').textContent=commenting?(n?n+' open comment'+(n>1?'s':'')+' on this page. Tap a number to read it, or tap anywhere on the slide to add one.':'Tap anywhere on the slide to add a comment.'):'Swipe left or right to change slide. Pinch to zoom. Turn the phone sideways for a bigger slide.';
 fit();}
{let sx=0,sy=0,st0=0,multi=false;const stg=document.getElementById('stage');
 stg.addEventListener('touchstart',e=>{multi=e.touches.length>1;sx=e.touches[0].clientX;sy=e.touches[0].clientY;st0=Date.now();},{passive:true});
 stg.addEventListener('touchend',e=>{if(!PH()||multi||commenting||(window.visualViewport&&visualViewport.scale>1.05))return;const t=e.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy;
  if(Math.abs(dx)>50&&Math.abs(dy)<40&&Date.now()-st0<600){show(dx<0?i+1:i-1);}},{passive:true});}
window.phR=1;phSync();

/* ---- deck check: `studio check --render` opens the deck with ?check=1, measures every slide and writes JSON into the page ---- */
if(/[?&]check=1/.test(location.search)){addEventListener('load',()=>{(document.fonts?document.fonts.ready:Promise.resolve()).then(()=>setTimeout(runCheck,1500));});}
function runCheck(){
 const F=[],add=(slide,sev,rule,msg)=>F.push({slide:slide,severity:sev,rule:rule,message:msg});
 const scale=new Set(DECK_CHECK.scale||[]),exc=DECK_CHECK.exceptions||{};
 try{
  slides.forEach((sl,si)=>{
   const id=sl.dataset.sid||String(si);sl.classList.add('on');
   try{
    const k=sl.getBoundingClientRect().width/1440||1;
    const t=sl.querySelector('.title');
    if(t){const cs=getComputedStyle(t),lh=parseFloat(cs.lineHeight)||parseFloat(cs.fontSize)*1.2,lines=Math.round(t.getBoundingClientRect().height/k/lh);
     if(lines>2)add(id,'error','title-lines','Title runs to '+lines+' lines; keep it to 2');}
    const b=sl.querySelector('.body');
    if(b){const over=Math.round(b.scrollHeight-b.clientHeight);if(over>2)add(id,'error','overflow','Content is '+over+'px taller than the slide area');
     const br=b.getBoundingClientRect(),right=br.right,bottom=br.bottom+2*k;let bad=0,first='',worst=0,hard=false;
     b.querySelectorAll('*').forEach(e=>{if(e.closest('svg')&&e.tagName!=='svg')return;if(e.dataset&&e.dataset.del)return;const r=e.getBoundingClientRect();if(!r.width||!r.height)return;
      if(r.right>right+3*k||r.bottom>bottom+3*k){bad++;worst=Math.max(worst,Math.round(Math.max(r.right-right,r.bottom-bottom)/k));if(r.right>sl.getBoundingClientRect().right+1||r.bottom-bottom>12*k)hard=true;if(!first)first=(e.textContent||e.tagName).trim().slice(0,30);}});
     if(bad&&over<=2)add(id,hard?'error':'warn','overflow',bad+' element(s) run '+worst+'px past the content area'+(hard?' and off the slide':'')+', e.g. "'+first+'"');}
    const sizes={};
    sl.querySelectorAll('*').forEach(e=>{if(e.closest('.viz,svg,.tag,.pn,.footer'))return;
     if(![...e.childNodes].some(c=>c.nodeType===3&&c.textContent.trim()))return;
     const r=e.getBoundingClientRect();if(!r.width||!r.height)return;
     const fs=Math.round(parseFloat(getComputedStyle(e).fontSize)*10)/10;
     if(scale.has(fs)||(exc[id]||[]).indexOf(fs)>=0||(sl.classList.contains('cover')&&(exc.cover||[]).indexOf(fs)>=0))return;
     (sizes[fs]=sizes[fs]||[]).push((e.textContent||'').trim().slice(0,28));});
    Object.keys(sizes).forEach(fs=>add(id,'warn','type-scale',fs+'px is not in the type scale ('+Array.from(scale).join(', ')+'), e.g. "'+sizes[fs][0]+'"'+(sizes[fs].length>1?' and '+(sizes[fs].length-1)+' more':'')));
    sl.querySelectorAll('img').forEach(i=>{if(i.complete&&!i.naturalWidth)add(id,'error','broken-image','Image did not load: '+(i.getAttribute('src')||''));});
   }catch(e){add(id,'error','check-failed',String(e));}
   sl.classList.remove('on');
  });
  Object.keys(EDITS).forEach(k=>{const sid=k.split(':')[0];if(EDITS[k].add){if(!byKey(k))add(sid,'warn','stale-edit','Added box '+k+' belongs to a slide that no longer exists');return;}
   if(isMed(k)){const t=byKey(k);if(!t)add(sid,'warn','stale-edit','Saved edit '+k+' points at an image or chart that no longer exists');else if(EDITS[k].o!==ORIGM[k])add(sid,'warn','stale-edit','Saved edit '+k+' no longer matches its image or chart, so it is not applied');return;}
   const el=document.querySelector('[data-ed="'+k+'"]');
   if(!el)add(sid,'warn','stale-edit','Saved edit '+k+' points at a text box that no longer exists');
   else if(EDITS[k].o!==ORIG[k])add(sid,'warn','stale-edit','Saved edit '+k+' was made on text that has since changed, so it is not applied ("'+String(ORIG[k]).replace(/<[^>]+>/g,'').slice(0,40)+'")');});
 }catch(e){add('*','error','check-failed',String(e));}
 const pre=document.createElement('pre');pre.id='deckcheck-result';pre.style.display='none';
 pre.textContent=JSON.stringify(F);document.body.appendChild(pre);
}
