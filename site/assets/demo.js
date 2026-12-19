/* Demo mode for the read-only demo pages.
   Part 1 (runs first): gives the page an in-memory stand-in for the server, so comments work but are never saved.
   Part 2 (runs when the page is ready): adds an info button to the bar and a short first-visit tour. */
(function(){
  var mem=[],onComment=function(){};
  window.STUDIO_DEMO=true;
  window.DECK_STORE={
    load:function(n){return n==='comments.json'?Promise.resolve(mem):Promise.reject(0);},
    save:function(n,b){if(n==='comments.json'){try{mem=JSON.parse(b);}catch(e){}onComment(mem);}return Promise.resolve();}
  };
  var of=window.fetch&&window.fetch.bind(window);
  function json(o,s){return Promise.resolve(new Response(JSON.stringify(o),{status:s||200,headers:{'Content-Type':'application/json'}}));}
  window.fetch=function(u,o){
    var s=String(u),m=(o&&o.method)||'GET';
    if(/\/api\/me/.test(s))return json({role:'commenter'});
    if(/comments\.json/.test(s)){
      if(m==='PUT'){try{mem=JSON.parse(o.body);}catch(e){}onComment(mem);return json({ok:true});}
      return json(mem);
    }
    if(/(sheet-ops|apply-ops|sheet-view\.json|\/api\/)/.test(s))return json({error:'This is a demo'},403);
    return of.apply(null,arguments);
  };

  var CSS='.dm-pop,.dm-tip{position:fixed;left:50%;transform:translateX(-50%);z-index:60;background:#fff;color:#0c1b33;border-radius:16px;box-shadow:0 18px 50px rgba(0,0,0,.35);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;box-sizing:border-box}'
  +'.dm-pop{bottom:96px;width:min(380px,calc(100% - 24px));padding:18px 20px}.dm-pop b{display:block;font-size:17px;margin-bottom:6px}.dm-pop p{margin:0 0 10px;color:#4d5d73}'
  +'.dm-tip{bottom:96px;width:min(340px,calc(100% - 24px));padding:14px 40px 14px 16px;animation:dmin .35s ease-out both}.dm-tip:after{content:"";position:absolute;left:50%;bottom:-7px;width:14px;height:14px;background:#fff;transform:translateX(-50%) rotate(45deg)}'
  +'.dm-tip.up{bottom:auto;top:70px}.dm-tip.up:after{bottom:auto;top:-7px}'
  +'@keyframes dmin{from{opacity:0;transform:translate(-50%,8px)}to{opacity:1;transform:translate(-50%,0)}}'
  +'.dm-k{display:inline-block;min-width:24px;text-align:center;padding:1px 8px;border:1px solid #cbd5e3;border-bottom-width:2px;border-radius:7px;background:#f6f8fb;font:600 14px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}'
  +'.dm-x{position:absolute;right:8px;top:8px;width:28px;height:28px;border:0;background:none;border-radius:50%;cursor:pointer;color:#4d5d73;font-size:20px;line-height:1}.dm-x:hover{background:#eef2f7}'
  +'.dm-a{display:inline-block;margin-right:8px;padding:8px 16px;border-radius:999px;border:2px solid #0b1f3f;background:#0b1f3f;color:#fff;font:700 14px -apple-system,Segoe UI,Roboto,Arial,sans-serif;text-decoration:none;cursor:pointer}.dm-a.o{background:#fff;color:#0b1f3f}'
  +'.pbar button[data-p="info"].on{background:rgba(255,255,255,.2)}body.phui.deck .pbar a.bk{display:flex!important;font-size:0;gap:0;width:40px;height:40px;padding:0;justify-content:center;flex:none}body.phui.deck .pbar a.bk svg{width:20px;height:20px}body.phui.deck .pbar>i.sep:first-of-type{display:block;margin:0 2px}@media print{.dm-pop,.dm-tip{display:none!important}}';
  var INFO='<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>';
  var tip=null,pop=null,step=0,tourOff=false;
  function el(h){var d=document.createElement('div');d.innerHTML=h;return d.firstChild;}
  function untip(){if(tip){tip.remove();tip=null;}}
  function say(html,up){untip();tip=el('<div class="dm-tip'+(up?' up':'')+'" role="status">'+html+'<button class="dm-x" aria-label="Close tip">&times;</button></div>');
    tip.querySelector('.dm-x').onclick=function(){tourOff=true;untip();};document.body.appendChild(tip);}
  function k(t){return '<span class="dm-k">'+t+'</span>';}
  function mode(){return /mode-edit/.test(document.body.className)?'edit':'present';}
  function closePop(){if(pop){pop.remove();pop=null;document.querySelectorAll('[data-p="info"]').forEach(function(b){b.classList.remove('on');});}}
  function openPop(){
    if(pop){closePop();return;}untip();
    pop=el('<div class="dm-pop" role="dialog" aria-label="About this demo"><b>This is a demo</b><p>The bar here has fewer tools than the full app. You can look around and leave comments. Editing, undo, save and export need Studio itself, and comments you add here are not saved.</p><a class="dm-a" href="/install">Install Studio</a><button class="dm-a o" type="button" data-r>Replay the tour</button><button class="dm-x" aria-label="Close">&times;</button></div>');
    pop.querySelector('.dm-x').onclick=closePop;
    pop.querySelector('[data-r]').onclick=function(){closePop();tourOff=false;step=0;tour();};
    document.body.appendChild(pop);
    document.querySelectorAll('[data-p="info"]').forEach(function(b){b.classList.add('on');});
  }
  function tour(){
    if(tourOff||pop)return;
    var coarse=window.matchMedia&&matchMedia('(pointer:coarse)').matches;
    if(coarse){if(step===0){step=4;say('This is a demo. Tap the <b>i</b> in the bar to see what is included.');}return;}
    var cm=/commenting/.test(document.body.className);
    if(step===0){step=1;say('Press '+k('M')+' to switch the bar to comment mode');}
    else if(step<=1&&mode()==='edit'&&!cm){step=2;say('Now press '+k('C')+' or the <b>Comment</b> button');}
    else if(step<=2&&cm){step=3;say('Now click anything to leave a comment',true);}
    else if(step<=3&&window.__dmCommented){step=4;say('<b>Comment added.</b> It disappears when you leave this page. In Studio your agent reads it and makes the change.',true);setTimeout(function(){if(step===4)untip();},10000);}
  }
  onComment=function(c){if(c&&c.length){window.__dmCommented=true;tour();}};
  function addInfo(){
    document.querySelectorAll('.pbar,.edtb').forEach(function(b){
      if(!b.querySelector('a.bk')){b.insertAdjacentHTML('afterbegin','<a class="bk" href="/demo" title="Back to the demo"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>Studio</a><i class="sep"></i>');}
      var bk=b.querySelector('a.bk');if(bk){bk.setAttribute('href','/demo');bk.title='Back to the demo';}
      b.querySelectorAll('[data-p="ex"],#exbtn').forEach(function(x){x.remove();});
      if(!b.querySelector('[data-p="info"]')){var bt=document.createElement('button');bt.type='button';bt.className='nv';bt.setAttribute('data-p','info');bt.title='About this demo';bt.setAttribute('aria-label','About this demo');bt.innerHTML=INFO;bt.onclick=function(e){e.stopPropagation();openPop();};b.appendChild(bt);}
    });
  }
  function fixPhone(){document.querySelectorAll('a.phb').forEach(function(a){a.setAttribute('href','/demo');a.setAttribute('aria-label','Back to the demo');});}
  function ready(){
    var st=document.createElement('style');st.textContent=CSS;document.head.appendChild(st);
    var n=0,t=setInterval(function(){
      addInfo();fixPhone();n++;if(n>12)clearInterval(t);
    },250);
    new MutationObserver(function(){tour();}).observe(document.body,{attributes:true,attributeFilter:['class']});
    document.addEventListener('keydown',function(e){if(e.key==='Escape')closePop();});
    document.addEventListener('mousedown',function(e){if(pop&&!pop.contains(e.target)&&!(e.target.closest&&e.target.closest('[data-p="info"]')))closePop();});
    setTimeout(tour,1400);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){window.addEventListener('load',ready);});else if(document.readyState==='complete')ready();else window.addEventListener('load',ready);
})();
