/* studio viz: charts and diagrams drawn from a JSON spec in <div class="viz" data-spec='{...}'>.
   One renderer for everything, so the browser can redraw a chart after its data is edited.
   Text sizes follow the type scale: 14 ticks, 18 labels and values, 32 centre labels. Colours come from theme tokens. */
const VIZ=(()=>{
const esc=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const col=i=>'var(--viz-'+((i%5)+1)+')';
const FONT='var(--font-body)',DISP='var(--font-display)';
const T=(x,y,t,o)=>{o=o||{};return '<text x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" text-anchor="'+(o.a||'middle')+'" font-size="'+(o.s||18)+'" font-weight="'+(o.w||400)+'" fill="'+(o.c||'var(--ink)')+'" font-family="'+(o.f||FONT)+'"'+(o.rot?' transform="rotate('+o.rot+' '+x.toFixed(1)+' '+y.toFixed(1)+')"':'')+'>'+esc(t)+'</text>';};
const GREY='var(--grey-text)',GRID='#e3e7ee',AXIS='#c9ced6';
function fmt(v,s){s=s||{};const d=s.decimals!=null?s.decimals:(Math.abs(v)<10&&v%1?2:(v%1?1:0));const n=Number(v).toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:0});return (s.prefix||'')+n+(s.suffix||'');}
function nice(max){if(max<=0)return 1;const p=Math.pow(10,Math.floor(Math.log10(max)));const f=max/p;return (f<=1?1:f<=2?2:f<=2.5?2.5:f<=5?5:10)*p;}
function wrap(txt,n){const w=String(txt==null?'':txt).split(/\s+/),out=[];let l='';w.forEach(x=>{if((l+' '+x).trim().length>n&&l){out.push(l);l=x;}else l=(l+' '+x).trim();});if(l)out.push(l);return out;}
function lines(x,y,txt,n,o){return wrap(txt,n).map((l,i)=>T(x,y+i*(o&&o.lh||22),l,o)).join('');}
const LC=i=>['var(--viz-1)','var(--viz-3)','var(--viz-4)','var(--viz-5)','var(--viz-2)'][i%5];
function legend(names,W,cf){cf=cf||col;let x=0;const items=names.map((n,i)=>{const w=40+n.length*9.5;const g='<rect x="'+x+'" y="2" width="16" height="16" rx="3" fill="'+cf(i)+'"/>'+T(x+24,16,n,{a:'start'});x+=w+16;return g;}).join('');return '<g transform="translate('+Math.max(0,(W-x+16)/2)+',0)">'+items+'</g>';}
function axisY(m,W,H,max,sp){let s='';for(let i=0;i<=4;i++){const v=max*i/4,y=H-m.b-(H-m.t-m.b)*i/4;s+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+y+'" y2="'+y+'" stroke="'+(i?GRID:AXIS)+'" stroke-width="'+(i?1:2)+'"/>'+T(m.l-8,y+5,fmt(v,sp),{a:'end',s:14,c:GREY});}return s;}
const sTot=(sp,i)=>sp.series.reduce((a,s)=>a+(+s.values[i]||0),0);

/* ---------------- charts ---------------- */
function bar(sp,W,H){
 const cats=sp.categories,S=sp.series,n=cats.length,stack=sp.mode==='stack',hz=sp.orientation==='h',many=S.length>1;
 const g=[];let body='';const ax=sp.axis===true;/* bars print their values, so no gridlines or value axis unless axis:true */
 const top=many?34:26;
 if(!hz){
  const m={l:ax?64:16,r:16,t:top+(many?10:0)+(sp.callout?46:0),b:44},pw=W-m.l-m.r,ph=H-m.t-m.b;
  const max=nice(Math.max.apply(null,cats.map((c,i)=>stack?sTot(sp,i):Math.max.apply(null,S.map(s=>+s.values[i]||0)))));
  body+=ax?axisY(m,W,H,max,sp):'<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+(H-m.b)+'" y2="'+(H-m.b)+'" stroke="'+AXIS+'" stroke-width="2"/>';
  const band=pw/n,bw=stack||!many?Math.min(band*.55,110):Math.min(band*.7/S.length,80);
  cats.forEach((c,i)=>{const cx=m.l+band*(i+.5);let acc=0;
   S.forEach((s,k)=>{const v=+s.values[i]||0,h=ph*v/max;
    const x=stack?cx-bw/2:cx-bw*S.length/2+k*bw,y=stack?H-m.b-ph*(acc+v)/max:H-m.b-h;
    const fill=!many&&sp.highlight?(sp.highlight.indexOf(i)>=0?col(0):col(1)):col(k);
    body+='<rect x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+Math.max(h,1).toFixed(1)+'" fill="'+fill+'"/>';
    if(!stack)body+=T(x+bw/2,y-8,fmt(v,sp),{w:700});else if(h>26)body+=T(cx,y+h/2+6,fmt(v,sp),{w:700,c:k%2?'var(--ink)':'#fff',s:18});
    acc+=v;});
   if(stack)body+=T(cx,H-m.b-ph*acc/max-8,fmt(acc,sp),{w:700});
   body+=T(cx,H-m.b+26,c,{c:GREY});});
  if(sp.callout){const a=sp.callout,topOf=i=>H-m.b-ph*Math.max.apply(null,S.map(s=>+s.values[i]||0))/max-40,xa=m.l+band*(a.from+.5),xb=m.l+band*(a.to+.5);
   /* diagonal arrow from above the first column to above the last, lifted until it clears the value labels of the columns between */
   let ya=topOf(a.from),yb=topOf(a.to),lift=0;
   for(let i=Math.min(a.from,a.to)+1;i<Math.max(a.from,a.to);i++){const x=m.l+band*(i+.5),t=(x-xa)/(xb-xa),yl=ya+(yb-ya)*t;lift=Math.max(lift,yl-topOf(i));}
   ya-=lift;yb-=lift;const dx=xb-xa,dy=yb-ya,len=Math.sqrt(dx*dx+dy*dy)||1,ux=dx/len,uy=dy/len,hx=xb-ux*14,hy=yb-uy*14;
   body+='<line x1="'+xa.toFixed(1)+'" y1="'+ya.toFixed(1)+'" x2="'+hx.toFixed(1)+'" y2="'+hy.toFixed(1)+'" stroke="var(--blue)" stroke-width="4" stroke-linecap="round"/>'
    +'<path d="M'+xb.toFixed(1)+' '+yb.toFixed(1)+'L'+(hx-uy*8).toFixed(1)+' '+(hy+ux*8).toFixed(1)+'L'+(hx+uy*8).toFixed(1)+' '+(hy-ux*8).toFixed(1)+'z" fill="var(--blue)"/>'
    +T((xa+xb)/2-18,(ya+yb)/2-18,a.text,{s:32,c:'var(--blue)',f:DISP});}
 }else{
  const m={l:Math.min(220,Math.max.apply(null,cats.map(c=>String(c).length))*9.5+20),r:70,t:top+(many?10:0),b:20},pw=W-m.l-m.r,ph=H-m.t-m.b;
  const max=nice(Math.max.apply(null,cats.map((c,i)=>stack?sTot(sp,i):Math.max.apply(null,S.map(s=>+s.values[i]||0)))));
  const band=ph/n,bh=stack||!many?Math.min(band*.6,46):Math.min(band*.75/S.length,34);
  for(let i=ax?0:0;i<=(ax?4:0);i++){const x=m.l+pw*i/4;body+='<line x1="'+x+'" x2="'+x+'" y1="'+m.t+'" y2="'+(H-m.b)+'" stroke="'+(i?GRID:AXIS)+'" stroke-width="'+(i?1:2)+'"/>';}
  cats.forEach((c,i)=>{const cy=m.t+band*(i+.5);let acc=0;
   body+=T(m.l-10,cy+6,c,{a:'end'});
   S.forEach((s,k)=>{const v=+s.values[i]||0,w=pw*v/max;const y=stack?cy-bh/2:cy-bh*S.length/2+k*bh,x=stack?m.l+pw*acc/max:m.l;
    const fill=!many&&sp.highlight?(sp.highlight.indexOf(i)>=0?col(0):col(1)):col(k);
    body+='<rect x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+Math.max(w,1).toFixed(1)+'" height="'+bh.toFixed(1)+'" fill="'+fill+'"/>';
    if(!stack)body+=T(x+w+8,y+bh/2+6,fmt(v,sp),{a:'start',w:700});acc+=v;});
   if(stack)body+=T(m.l+pw*acc/max+8,cy+6,fmt(acc,sp),{a:'start',w:700});});
 }
 return (many?legend(S.map(s=>s.name),W):'')+body;}

function line(sp,W,H){
 const cats=sp.categories,S=sp.series,n=cats.length,area=sp.area,many=S.length>1;
 const m={l:64,r:many?110:30,t:many?44:30,b:44},pw=W-m.l-m.r,ph=H-m.t-m.b;
 const max=nice(Math.max.apply(null,S.map(s=>Math.max.apply(null,s.values.map(Number)))));
 let b=axisY(m,W,H,max,sp);const X=i=>m.l+(n>1?pw*i/(n-1):pw/2),Y=v=>H-m.b-ph*v/max;
 cats.forEach((c,i)=>{b+=T(X(i),H-m.b+26,c,{c:GREY});});
 S.forEach((s,k)=>{const pts=s.values.map((v,i)=>X(i).toFixed(1)+','+Y(+v).toFixed(1));
  if(area)b+='<polygon points="'+X(0)+','+Y(0)+' '+pts.join(' ')+' '+X(n-1)+','+Y(0)+'" fill="'+LC(k)+'" fill-opacity=".14"/>';
  b+='<polyline points="'+pts.join(' ')+'" fill="none" stroke="'+LC(k)+'" stroke-width="4" stroke-linejoin="round"/>';
  s.values.forEach((v,i)=>{b+='<circle cx="'+X(i).toFixed(1)+'" cy="'+Y(+v).toFixed(1)+'" r="5" fill="#fff" stroke="'+LC(k)+'" stroke-width="3"/>';
   if(!many&&n<=9)b+=T(X(i),Y(+v)-14,fmt(v,sp),{w:700});});
  if(many)b+=T(X(n-1)+14,Y(+s.values[n-1])+6,fmt(s.values[n-1],sp),{a:'start',w:700,c:LC(k)});});
 return (many?legend(S.map(s=>s.name),W,LC):'')+b;}

function pie(sp,W,H){
 const S=sp.slices,tot=S.reduce((a,s)=>a+(+s.value||0),0)||1,cx=W/2,cy=H/2,R=Math.min(W/2-150,H/2-34),don=sp.kind==='donut',r0=don?R*.58:0;
 let a=-Math.PI/2,b='';
 S.forEach((s,i)=>{const v=+s.value||0,da=2*Math.PI*v/tot,a1=a+da,lg=da>Math.PI?1:0;
  const p=(r,t)=>[(cx+r*Math.cos(t)).toFixed(1),(cy+r*Math.sin(t)).toFixed(1)];
  const A=p(R,a),B=p(R,a1),C=p(r0,a1),D=p(r0,a);
  const d=don?'M'+A+'A'+R+' '+R+' 0 '+lg+' 1 '+B+'L'+C+'A'+r0+' '+r0+' 0 '+lg+' 0 '+D+'z':'M'+cx+' '+cy+'L'+A+'A'+R+' '+R+' 0 '+lg+' 1 '+B+'z';
  b+='<path d="'+d+'" fill="'+col(i)+'" stroke="#fff" stroke-width="3"/>';
  const mid=a+da/2,lx=cx+(R+22)*Math.cos(mid),ly=cy+(R+22)*Math.sin(mid),right=Math.cos(mid)>=0;
  b+=T(lx,ly+(Math.sin(mid)>.3?12:0),s.label,{a:right?'start':'end',w:700})+T(lx,ly+(Math.sin(mid)>.3?32:20),(sp.suffix==='%'?fmt(v,sp):fmt(v,sp)+' ('+Math.round(100*v/tot)+'%)'),{a:right?'start':'end',c:GREY,s:18});
  a=a1;});
 if(don&&sp.center){const ls=String(sp.center).split('|');ls.forEach((l,i)=>{b+=T(cx,cy+(i-(ls.length-1)/2)*38+10,l,{s:32,f:DISP,c:'var(--navy)'});});}
 return b;}

function waterfall(sp,W,H){
 const S=sp.steps,n=S.length,m={l:64,r:16,t:36,b:60},pw=W-m.l-m.r,ph=H-m.t-m.b;
 let run=0;const rows=S.map(s=>{const v=+s.value||0,st=s.total?0:run,en=s.total?v:run+v;run=en;return {s,st,en};});
 const lo=Math.min(0,Math.min.apply(null,rows.map(r=>Math.min(r.st,r.en)))),hi=nice(Math.max.apply(null,rows.map(r=>Math.max(r.st,r.en))));
 const Y=v=>H-m.b-ph*(v-lo)/(hi-lo);let b='';
 for(let i=0;i<=4;i++){const v=lo+(hi-lo)*i/4,y=Y(v);b+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+y+'" y2="'+y+'" stroke="'+GRID+'"/>'+T(m.l-8,y+5,fmt(v,sp),{a:'end',s:14,c:GREY});}
 b+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+Y(0)+'" y2="'+Y(0)+'" stroke="'+AXIS+'" stroke-width="2"/>';
 const band=pw/n,bw=Math.min(band*.6,100);
 rows.forEach((r,i)=>{const x=m.l+band*(i+.5)-bw/2,y1=Y(Math.max(r.st,r.en)),y2=Y(Math.min(r.st,r.en)),up=r.en>=r.st;
  const fill=r.s.total?'var(--viz-3)':(up?'var(--viz-pos)':'var(--viz-neg)');
  b+='<rect x="'+x.toFixed(1)+'" y="'+y1.toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+Math.max(y2-y1,2).toFixed(1)+'" fill="'+fill+'"/>';
  if(i<n-1)b+='<line x1="'+(x+bw)+'" x2="'+(x+band)+'" y1="'+Y(r.en)+'" y2="'+Y(r.en)+'" stroke="'+AXIS+'" stroke-dasharray="4 4"/>';
  b+=T(x+bw/2,up||r.s.total?y1-8:y2+22,(r.s.total||up?'':'-')+fmt(Math.abs(r.s.value),sp),{w:700});
  b+=lines(x+bw/2,H-m.b+26,r.s.label,Math.max(8,Math.round(band/9)),{c:GREY,lh:20});});
 return b;}

function funnel(sp,W,H){
 const S=sp.stages,n=S.length,mx=Math.max.apply(null,S.map(s=>+s.value||0))||1,gap=8,bh=(H-gap*(n-1)-10)/n,lw=Math.min(190,W*.3),aw=W-lw-150;let b='';
 S.forEach((s,i)=>{const w=Math.max(aw*(+s.value||0)/mx,56),x=lw+(aw-w)/2,y=5+i*(bh+gap),inside=w>=84;
  b+='<rect x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+w.toFixed(1)+'" height="'+bh.toFixed(1)+'" rx="4" fill="'+(i===0?'var(--viz-3)':'var(--viz-1)')+'" fill-opacity="'+(1-i*.12).toFixed(2)+'"/>';
  b+=T(lw-14,y+bh/2+6,s.label,{a:'end',w:700})+T(inside?lw+aw/2:x+w+10,y+bh/2+6,fmt(s.value,sp),{a:inside?'middle':'start',w:700,c:inside?'#fff':'var(--ink)'});
  if(i>0)b+=T(lw+aw+16,y+bh/2+5,Math.round(100*(+s.value)/(+S[i-1].value||1))+'% of previous',{a:'start',s:14,c:GREY});});
 return b;}

function scatter(sp,W,H){
 const S=sp.series,m={l:70,r:24,t:30,b:64},pw=W-m.l-m.r,ph=H-m.t-m.b;
 const xs=[],ys=[];S.forEach(s=>s.points.forEach(p=>{xs.push(+p.x);ys.push(+p.y);}));
 const xm=nice(Math.max.apply(null,xs)),ym=nice(Math.max.apply(null,ys));let b='';
 for(let i=0;i<=4;i++){const y=H-m.b-ph*i/4,x=m.l+pw*i/4;b+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+y+'" y2="'+y+'" stroke="'+(i?GRID:AXIS)+'" stroke-width="'+(i?1:2)+'"/><line x1="'+x+'" x2="'+x+'" y1="'+m.t+'" y2="'+(H-m.b)+'" stroke="'+(i?GRID:AXIS)+'" stroke-width="'+(i?1:2)+'"/>'+T(m.l-8,y+5,fmt(ym*i/4,sp),{a:'end',s:14,c:GREY})+T(x,H-m.b+22,fmt(xm*i/4,sp),{s:14,c:GREY});}
 if(sp.x_label)b+=T(m.l+pw/2,H-12,sp.x_label,{c:GREY});if(sp.y_label)b+=T(20,m.t+ph/2,sp.y_label,{c:GREY,rot:-90});
 S.forEach((s,k)=>s.points.forEach(p=>{const x=m.l+pw*p.x/xm,y=H-m.b-ph*p.y/ym;b+='<circle cx="'+x.toFixed(1)+'" cy="'+y.toFixed(1)+'" r="9" fill="'+col(k)+'" fill-opacity=".85"/>';if(p.label)b+=T(x+14,y+6,p.label,{a:'start'});}));
 return (S.length>1?legend(S.map(s=>s.name),W):'')+b;}

/* ---------------- diagrams ---------------- */
function process(sp,W,H){
 const S=sp.steps,n=S.length,pt=22,w=(W+pt*(n-1)*0)/n,bh=64;let b='';
 S.forEach((s,i)=>{const x=i*(W-pt)/n,cw=(W-pt)/n+pt-8,y=10,hl=sp.highlight&&sp.highlight.indexOf(i)>=0;
  b+='<polygon points="'+x+','+y+' '+(x+cw-pt)+','+y+' '+(x+cw)+','+(y+bh/2)+' '+(x+cw-pt)+','+(y+bh)+' '+x+','+(y+bh)+(i?' '+(x+pt)+','+(y+bh/2):'')+'" fill="'+(hl?'var(--blue)':'var(--navy)')+'"/>';
  b+=T(x+cw/2+(i?pt/2:0)-pt/2,y+bh/2+6,s.label,{w:700,c:'#fff'});
  if(s.sub)b+=lines(x+(cw-pt)/2+(i?pt/2:0),y+bh+34,s.sub,Math.round(cw/9.5),{c:GREY,lh:22});});
 return b;}

function timeline(sp,W,H){
 const E=sp.events,n=E.length,y=H/2,m=60;let b='<line x1="'+m+'" x2="'+(W-m)+'" y1="'+y+'" y2="'+y+'" stroke="'+AXIS+'" stroke-width="4"/>';
 E.forEach((e,i)=>{const x=n>1?m+(W-2*m)*i/(n-1):W/2,up=i%2===0;
  b+='<circle cx="'+x+'" cy="'+y+'" r="11" fill="var(--blue)" stroke="#fff" stroke-width="4"/>';
  b+=T(x,up?y-54:y+44,e.when,{w:700,c:'var(--blue)'});
  b+=T(x,up?y-30:y+68,e.label,{w:700});
  if(e.detail)b+=lines(x,up?y+36:y+94,e.detail,Math.round((W-2*m)/Math.max(n-1,1)/9),{c:GREY,lh:22});});
 return b;}

function cycle(sp,W,H){
 const N=sp.nodes,n=N.length,cx=W/2,cy=H/2,R=Math.min(W,H)*.3125,r=n>4?Math.round(R*.29):Math.round(R*.384),fs=r*.99;let b='<defs><marker id="ah" markerUnits="userSpaceOnUse" markerWidth="16" markerHeight="16" refX="8" refY="8" orient="auto"><path d="M0 0L16 8L0 16z" fill="var(--blue)"/></marker></defs>';
 const base=k=>-90+k*360/n,pad=2*Math.asin(r/(2*R))*180/Math.PI+6,P=(a,rad)=>[cx+(rad||R)*Math.cos(a*Math.PI/180),cy+(rad||R)*Math.sin(a*Math.PI/180)];
 for(let k=0;k<n;k++){const p0=P(base(k)+pad),p1=P(base(k)+360/n-pad);b+='<path d="M'+p0[0].toFixed(1)+' '+p0[1].toFixed(1)+' A'+R+' '+R+' 0 0 1 '+p1[0].toFixed(1)+' '+p1[1].toFixed(1)+'" fill="none" stroke="var(--blue)" stroke-width="5" marker-end="url(#ah)"/>';}
 N.forEach((nd,k)=>{const p=P(base(k));b+='<circle cx="'+p[0].toFixed(1)+'" cy="'+p[1].toFixed(1)+'" r="'+r+'" fill="var(--navy)"/>'+T(p[0],p[1]+fs*.315,sp.numbered===false?nd.label:String(k+1),{s:fs,f:DISP,c:'#fff'});
  if(sp.numbered===false)return;if(sp.labels){const q=P(base(k),R+r+16),right=Math.cos(base(k)*Math.PI/180)>=.2,left=Math.cos(base(k)*Math.PI/180)<=-.2;b+=T(q[0],q[1]+6,nd.label,{a:right?'start':left?'end':'middle',w:700});}});
 if(sp.center)String(sp.center).split('|').forEach((l,i,a)=>{b+=T(cx,cy-4+i*26-(a.length>2?(a.length-2)*13:0),l,{s:21,w:700,c:'var(--blue)'});});
 return b;}

function tree(sp,W,H){
 let leaves=0,maxd=0;const layout=(nd,d)=>{maxd=Math.max(maxd,d);nd._d=d;if(!nd.children||!nd.children.length){nd._x=leaves++;return;}nd.children.forEach(c=>layout(c,d+1));nd._x=(nd.children[0]._x+nd.children[nd.children.length-1]._x)/2;};
 const root=JSON.parse(JSON.stringify(sp.root));layout(root,0);
 const bw=Math.min(180,W/leaves-14),bh=46,ys=maxd?(H-bh-8)/maxd:0,X=nd=>(nd._x+.5)*W/leaves;let b='';
 const walk=(nd,f)=>{f(nd);(nd.children||[]).forEach(c=>walk(c,f));};
 walk(root,nd=>(nd.children||[]).forEach(c=>{const x1=X(nd),y1=4+nd._d*ys+bh,x2=X(c),y2=4+c._d*ys,ym=(y1+y2)/2;b+='<path d="M'+x1+' '+y1+'V'+ym+'H'+x2+'V'+y2+'" fill="none" stroke="'+AXIS+'" stroke-width="3"/>';}));
 walk(root,nd=>{const x=X(nd)-bw/2,y=4+nd._d*ys,top=nd._d===0;b+='<rect x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+bh+'" rx="8" fill="'+(top?'var(--navy)':'var(--panel-strong)')+'"/>';
  const ls=wrap(nd.label,Math.round(bw/9.5));ls.slice(0,2).forEach((l,i)=>{b+=T(X(nd),y+bh/2+6+(i-(Math.min(ls.length,2)-1)/2)*20,l,{w:700,c:top?'#fff':'var(--navy)'});});});
 return b;}

function matrix2x2(sp,W,H){
 const m={l:60,r:20,t:20,b:56},pw=W-m.l-m.r,ph=H-m.t-m.b,cx=m.l+pw/2,cy=m.t+ph/2;
 let b='<rect x="'+m.l+'" y="'+m.t+'" width="'+pw+'" height="'+ph+'" fill="none" stroke="'+AXIS+'" stroke-width="2"/><line x1="'+cx+'" x2="'+cx+'" y1="'+m.t+'" y2="'+(H-m.b)+'" stroke="'+AXIS+'" stroke-width="2"/><line x1="'+m.l+'" x2="'+(m.l+pw)+'" y1="'+cy+'" y2="'+cy+'" stroke="'+AXIS+'" stroke-width="2"/>';
 const q=sp.quadrants||[];[[m.l+14,m.t+28,'start',0],[m.l+pw-14,m.t+28,'end',1],[m.l+14,H-m.b-14,'start',2],[m.l+pw-14,H-m.b-14,'end',3]].forEach(a=>{if(q[a[3]])b+=T(a[0],a[1],q[a[3]],{a:a[2],c:GREY,w:700});});
 const xa=sp.x_axis||{},ya=sp.y_axis||{};
 b+=T(m.l,H-24,xa.low||'',{a:'start',s:14,c:GREY})+T(m.l+pw,H-24,xa.high||'',{a:'end',s:14,c:GREY})+T(cx,H-10,xa.label||'',{w:700});
 b+=T(18,m.t+ph,ya.low||'',{a:'start',s:14,c:GREY,rot:-90})+T(18,m.t,ya.high||'',{a:'end',s:14,c:GREY,rot:-90})+T(18,cy,ya.label||'',{w:700,rot:-90});
 (sp.items||[]).forEach((it,i)=>{const x=m.l+pw*Math.min(1,Math.max(0,+it.x)),y=m.t+ph*(1-Math.min(1,Math.max(0,+it.y)));b+='<circle cx="'+x.toFixed(1)+'" cy="'+y.toFixed(1)+'" r="10" fill="'+(it.accent?'var(--blue)':'var(--navy)')+'"/>'+T(x+16,y+6,it.label,{a:'start',w:700});});
 return b;}

function venn(sp,W,H){
 const S=sp.sets,n=S.length,R=Math.min(H/2-8,W/4.2),cx=W/2,cy=H/2;let b='';
 const pos=n===2?[[cx-R*.55,cy],[cx+R*.55,cy]]:[[cx-R*.55,cy-R*.35],[cx+R*.55,cy-R*.35],[cx,cy+R*.6]];
 const rr=n===2?R:R*.82;
 S.forEach((s,i)=>{b+='<circle cx="'+pos[i][0].toFixed(1)+'" cy="'+pos[i][1].toFixed(1)+'" r="'+rr.toFixed(1)+'" fill="'+col(i)+'" fill-opacity=".45" stroke="'+col(i)+'" stroke-width="3"/>';});
 S.forEach((s,i)=>{const dx=(pos[i][0]-cx),dy=(pos[i][1]-cy),k=n===2?1.0:1.0;const x=pos[i][0]+dx*.55*k,y=pos[i][1]+dy*.55*k+(n===2?0:0);
  b+=T(x,y,s.label,{w:700,c:'var(--ink)'});if(s.detail)b+=lines(x,y+24,s.detail,16,{c:GREY,lh:22});});
 if(sp.overlap)b+=T(cx,cy+(n===2?6:-2),sp.overlap,{w:700,c:'var(--navy)'});
 return b;}

function hub(sp,W,H){
 const S=sp.spokes,n=S.length,cx=W/2,cy=H/2,R=Math.min(W/2-110,H/2-40),hr=Math.min(70,R*.42);let b='';
 S.forEach((s,i)=>{const a=-Math.PI/2+2*Math.PI*i/n,x=cx+R*Math.cos(a),y=cy+R*Math.sin(a);b+='<line x1="'+cx+'" y1="'+cy+'" x2="'+x.toFixed(1)+'" y2="'+y.toFixed(1)+'" stroke="'+AXIS+'" stroke-width="3"/>';});
 S.forEach((s,i)=>{const a=-Math.PI/2+2*Math.PI*i/n,x=cx+R*Math.cos(a),y=cy+R*Math.sin(a),w=Math.max(110,String(s.label).length*10+28);
  b+='<rect x="'+(x-w/2).toFixed(1)+'" y="'+(y-22).toFixed(1)+'" width="'+w+'" height="44" rx="22" fill="var(--panel-strong)"/>'+T(x,y+6,s.label,{w:700,c:'var(--navy)'});});
 b+='<circle cx="'+cx+'" cy="'+cy+'" r="'+hr+'" fill="var(--navy)"/>';
 String(sp.hub).split('|').forEach((l,i,a)=>{b+=T(cx,cy+6+(i-(a.length-1)/2)*22,l,{w:700,c:'#fff'});});
 return b;}

function nested(sp,W,H){
 const L=sp.levels,mx=Math.max.apply(null,L.map(l=>+l.value||0))||1,R=Math.min(H/2-4,W*.36),cx=R+4,base=H-4;let b='';
 L.forEach((l,i)=>{const r=sp.equal?R*(L.length-i)/L.length:R*Math.sqrt((+l.value||0)/mx);b+='<circle cx="'+cx+'" cy="'+(base-r).toFixed(1)+'" r="'+r.toFixed(1)+'" fill="'+col(i)+'" fill-opacity="'+(i===L.length-1?.95:.5)+'" stroke="#fff" stroke-width="2"/>';});
 /* each label sits on a straight horizontal leader that points at its own ring: at the middle of the visible band of that circle */
 const rad=i=>sp.equal?R*(L.length-i)/L.length:R*Math.sqrt((+L[i].value||0)/mx),tx=2*R+44;let prevT=-99;
 L.forEach((l,i)=>{const r=rad(i),rn=i<L.length-1?rad(i+1):0,y=i<L.length-1?base-r-rn:base-r,xh=cx+Math.sqrt(Math.max(0,r*r-(y-(base-r))*(y-(base-r))))-6,ty=Math.max(y,prevT+60);prevT=ty;
  b+='<line x1="'+(tx-12)+'" y1="'+y.toFixed(1)+'" x2="'+(xh+9).toFixed(1)+'" y2="'+y.toFixed(1)+'" stroke="var(--navy)" stroke-width="2"/>'
   +'<path d="M'+xh.toFixed(1)+' '+y.toFixed(1)+'L'+(xh+11).toFixed(1)+' '+(y-6).toFixed(1)+'L'+(xh+11).toFixed(1)+' '+(y+6).toFixed(1)+'z" fill="var(--navy)"/>';
  b+=T(tx,ty-2,l.label,{a:'start',w:700})+T(tx,ty+22,fmt(l.value,sp)+(l.detail?'  '+l.detail:''),{a:'start',c:GREY});});
 return b;}

function matrix(sp,W,H){
 const C=sp.columns,R=sp.rows,lw=Math.min(260,W*.3),cw=(W-lw)/C.length,rh=Math.min(64,(H-48)/(R.length||1));let b='';
 C.forEach((c,j)=>{b+=T(lw+cw*(j+.5),28,c,{w:700,c:'var(--blue)'});});
 b+='<line x1="0" x2="'+W+'" y1="42" y2="42" stroke="var(--navy)" stroke-width="3"/>';
 R.forEach((r,i)=>{const y=48+rh*i;b+='<line x1="0" x2="'+W+'" y1="'+(y+rh)+'" y2="'+(y+rh)+'" stroke="'+GRID+'"/>'+T(8,y+rh/2+6,r.label,{a:'start',w:700,c:'var(--navy)'});
  r.cells.forEach((v,j)=>{const x=lw+cw*(j+.5),yy=y+rh/2+7;
   if(v===true||v==='yes'){const cy=y+rh/2;b+='<path d="M'+(x-10)+' '+(cy+1)+'L'+(x-3)+' '+(cy+8)+'L'+(x+10)+' '+(cy-8)+'" fill="none" stroke="var(--viz-pos)" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>';}else if(v===false||v==='no')b+=T(x,yy+2,'✕',{s:24,w:700,c:'var(--viz-neg)'});else if(v==='partial')b+=T(x,yy,'◐',{s:26,c:GREY});else b+=T(x,yy,v,{});});});
 return b;}

const R={bar:bar,column:bar,line:line,area:(s,W,H)=>{s.area=true;return line(s,W,H);},pie:pie,donut:pie,waterfall:waterfall,funnel:funnel,scatter:scatter,
 process:process,timeline:timeline,cycle:cycle,tree:tree,matrix2x2:matrix2x2,venn:venn,hub:hub,nested:nested,matrix:matrix};

function draw(el){
 const sp=JSON.parse(el.dataset.spec),W=+el.dataset.w||600,H=+el.dataset.h||300;
 const f=R[sp.kind];if(!f){el.innerHTML='<div style="color:#990000">Unknown viz kind: '+esc(sp.kind)+'</div>';return;}
 let inner;try{inner=f(sp,W,H);}catch(e){inner=T(W/2,H/2,'Could not draw: '+e.message,{c:'#990000'});}
 el.innerHTML='<svg viewBox="0 0 '+W+' '+H+'" width="100%" height="100%" role="img" aria-label="'+esc(sp.alt||sp.kind)+'">'+inner+'</svg>';
}
function renderAll(root){(root||document).querySelectorAll('.viz').forEach(draw);}

/* ---------------- data editing: every kind maps to a small table ---------------- */
const num=v=>{const n=parseFloat(String(v).replace(/,/g,''));return isNaN(n)?0:n;};
function cartesian(sp){return {head:['Category'].concat(sp.series.map(s=>s.name)),rows:sp.categories.map((c,i)=>[c].concat(sp.series.map(s=>s.values[i]==null?'':s.values[i]))),cols:'series'};}
const EDIT={
 bar:{to:cartesian,from:(sp,h,r)=>{sp.categories=r.map(x=>x[0]);sp.series=h.slice(1).map((n,k)=>Object.assign({},sp.series[k]||{},{name:n,values:r.map(x=>num(x[k+1]))}));}},
 pie:{to:sp=>({head:['Label','Value'],rows:sp.slices.map(s=>[s.label,s.value])}),from:(sp,h,r)=>{sp.slices=r.map(x=>({label:x[0],value:num(x[1])}));}},
 waterfall:{to:sp=>({head:['Step','Value','Total (1=yes)'],rows:sp.steps.map(s=>[s.label,s.value,s.total?1:0])}),from:(sp,h,r)=>{sp.steps=r.map(x=>({label:x[0],value:num(x[1]),total:num(x[2])?true:false}));}},
 funnel:{to:sp=>({head:['Stage','Value'],rows:sp.stages.map(s=>[s.label,s.value])}),from:(sp,h,r)=>{sp.stages=r.map(x=>({label:x[0],value:num(x[1])}));}},
 scatter:{to:sp=>({head:['Label','X','Y'],rows:sp.series[0].points.map(p=>[p.label||'',p.x,p.y])}),from:(sp,h,r)=>{sp.series[0].points=r.map(x=>({label:x[0],x:num(x[1]),y:num(x[2])}));}},
 process:{to:sp=>({head:['Label','Detail'],rows:sp.steps.map(s=>[s.label,s.sub||''])}),from:(sp,h,r)=>{sp.steps=r.map(x=>({label:x[0],sub:x[1]}));}},
 timeline:{to:sp=>({head:['When','Label','Detail'],rows:sp.events.map(e=>[e.when,e.label,e.detail||''])}),from:(sp,h,r)=>{sp.events=r.map(x=>({when:x[0],label:x[1],detail:x[2]}));}},
 cycle:{to:sp=>({head:['Label'],rows:sp.nodes.map(n=>[n.label])}),from:(sp,h,r)=>{sp.nodes=r.map(x=>({label:x[0]}));}},
 tree:{to:sp=>{const rows=[];(function w(n,d){rows.push([d,n.label]);(n.children||[]).forEach(c=>w(c,d+1));})(sp.root,0);return {head:['Depth','Label'],rows:rows};},
  from:(sp,h,r)=>{const st=[];let root=null;r.forEach(x=>{const d=Math.max(0,num(x[0])|0),n={label:x[1],children:[]};if(!root||d===0){if(!root){root=n;st.length=0;st.push(n);return;}}st.length=Math.min(st.length,Math.max(d,1));const p=st[st.length-1]||root;p.children.push(n);st.push(n);});sp.root=root||sp.root;}},
 matrix2x2:{to:sp=>({head:['Label','X (0-1)','Y (0-1)'],rows:sp.items.map(i=>[i.label,i.x,i.y])}),from:(sp,h,r)=>{sp.items=r.map((x,k)=>Object.assign({},sp.items[k]||{},{label:x[0],x:num(x[1]),y:num(x[2])}));}},
 venn:{to:sp=>({head:['Label','Detail'],rows:sp.sets.map(s=>[s.label,s.detail||''])}),from:(sp,h,r)=>{sp.sets=r.map(x=>({label:x[0],detail:x[1]}));}},
 hub:{to:sp=>({head:['Spoke'],rows:sp.spokes.map(s=>[s.label])}),from:(sp,h,r)=>{sp.spokes=r.map(x=>({label:x[0]}));}},
 nested:{to:sp=>({head:['Label','Value'],rows:sp.levels.map(l=>[l.label,l.value])}),from:(sp,h,r)=>{sp.levels=r.map((x,k)=>Object.assign({},sp.levels[k]||{},{label:x[0],value:num(x[1])}));}},
 matrix:{to:sp=>({head:['Row'].concat(sp.columns),rows:sp.rows.map(r=>[r.label].concat(r.cells.map(c=>c===true?'yes':c===false?'no':c))),cols:'series'}),
  from:(sp,h,r)=>{sp.columns=h.slice(1);sp.rows=r.map(x=>({label:x[0],cells:x.slice(1).map(c=>c==='yes'?true:c==='no'?false:c)}));}}};
['column'].forEach(k=>EDIT[k]=EDIT.bar);['line','area'].forEach(k=>EDIT[k]=EDIT.bar);EDIT.donut=EDIT.pie;
function table(sp){const e=EDIT[sp.kind];return e?Object.assign({editable:true},e.to(sp)):null;}
function apply(sp,head,rows){const c=JSON.parse(JSON.stringify(sp));EDIT[sp.kind].from(c,head,rows);return c;}
return {renderAll:renderAll,draw:draw,table:table,apply:apply,kinds:Object.keys(R)};
})();
