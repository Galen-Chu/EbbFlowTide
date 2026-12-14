'use strict';
// 字型：HTML 只先 preload；這支程式在頁尾執行時才改成樣式表，屬於程式插入的樣式表，不擋首次繪製。
// （CSP 不允許 inline onload，所以不用 onload="this.rel='stylesheet'" 的寫法）
{const l=document.getElementById('fontcss');if(l)l.rel='stylesheet'}
{
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=v=>v==null?'<10':(v<0?'−':'')+Math.abs(Math.round(v)).toLocaleString('zh-TW');
const probe=document.createElement('i');probe.style.display='none';document.body.append(probe);
const css=n=>{probe.style.color=`var(${n})`;return getComputedStyle(probe).color};
const S={mode:'migration',view:'mig',year:0,yearOf:{},sel:null,tide:'night',week:'work',timer:null,town:null,townSel:null,townFeats:null,ready:false};
// 日夜潮汐的平日／假日取值
const WK=()=>S.week==='weekend',wkName=()=>WK()?'假日':'平日';
const nightOf=t=>t&&(WK()?t.night_weekend:t.night),dayOf=t=>t&&(WK()?t.day_weekend:t.day),tripsOf=t=>t&&(WK()?t.trips_weekend:t.trips);
const hasWeekend=()=>D&&D.tide&&Object.values(D.tide.counties).some(t=>t.night_weekend!=null);
let D,feats,cent={},names={},pops={},svg,gLand,gArc,gBub,gLbl,gTown,W=0,H=0,townTopo=null,TD=null;

const sum=o=>Object.values(o||{}).reduce((a,v)=>a+(v||0),0);
const M=()=>D.migration,I=()=>D.immigration;
const LAYER={migration:M,immigration:I,tide:()=>D.tide};
const yearsOf=m=>LAYER[m]?LAYER[m]().years:D.years;
function flowsOf(y){return{od:M().od[y],ins:M().ins[y],outs:M().outs[y]}}
// 人口增減組成：自然增加（出生－死亡）＋社會增加（所有遷入－所有遷出）
const CH=y=>(M().change||{})[y];
const natOn=()=>S.mode==='migration'&&S.view==='nat'&&!!CH(S.year);
const signed=v=>(v>0?'+':'')+fmt(v);
function comp(b,d,so,P,town=false){if(b==null||d==null)return`<p class="note">出生或死亡數小於 10，不公開人口增減組成。</p>`;
  const n=b-d,cIn=css('--in'),cOut=css('--out'),pm=v=>P?`（每千人 ${permil(v/P*1000)}）`:'';
  return rows('人口增減組成',[['自然增加',n],['社會增加',so],['合計',n+so]],v=>v>=0?cIn:cOut,signed)+
    `<p class="note">自然增加＝出生 ${fmt(b)}－死亡 ${fmt(d)}${pm(n)}；社會增加＝遷入－遷出${pm(so)}。${town?'社會增加含縣市內跨鄉鎮、國外遷入遷出與初設戶籍。':'社會增加含國外遷入遷出與初設戶籍，範圍比跨縣市遷徙大。'}</p>`}
function sourceHtml(){
  const L=LAYER[S.mode]&&LAYER[S.mode]();
  if(L&&D.meta.layers[S.mode]==='real'){const ds=L.datasets||[L.dataset];const ag=[...new Set(ds.map(d=>d.agency))].join('、');
    return{cls:'real',html:`真實資料｜${esc(ag)}：${ds.map(d=>`<a href="${esc(d.url)}">${esc(d.name)}</a>`).join('、')}（${L.first===L.last?esc(L.first):`${esc(L.first)} 至 ${esc(L.last)}`}）`}}
  return{cls:'demo',html:'示意資料｜由重力模型產生，用來驗證介面，非官方統計'}}
function spark(y,cIn,ms=M().monthly,title='每月跨縣市遷徙人次',unit='人次'){
  if(!ms||!ms.length)return'';
  const w=320,h=64,mx=d3.max(ms,d=>d[1]),bw=w/ms.length,peak=ms.reduce((a,b)=>b[1]>a[1]?b:a),mute=css('--rule');
  const bars=ms.map(([p,v],i)=>`<rect data-y="${esc(p.slice(0,4))}" x="${(i*bw+.5).toFixed(1)}" y="${(h-v/mx*h).toFixed(1)}" width="${Math.max(1,bw-1).toFixed(1)}" height="${(v/mx*h).toFixed(1)}" fill="${p.startsWith(y+'-')?cIn:mute}"><title>${esc(p)}：${fmt(v)} ${unit}</title></rect>`).join('');
  return`<div><p class="k">${esc(title)}</p><svg class="spark" id="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="${esc(title)}長條圖">${bars}</svg><div class="sparkaxis"><span>${esc(ms[0][0])}</span><span>最高 ${fmt(peak[1])}（${esc(peak[0])}）</span><span>${esc(ms[ms.length-1][0])}</span></div></div>`}
function syncYears(){
  const ys=yearsOf(S.mode);if(!ys)return;
  if(!S.yearOf[S.mode])S.yearOf[S.mode]=ys[ys.length-1];
  S.year=S.yearOf[S.mode];const sl=$('slider');sl.min=ys[0];sl.max=ys[ys.length-1];sl.value=S.year}

// 離島小框只對準主要島群：丟掉離最大島 60 公里以外的部分（例如金門縣的烏坵），否則主島會縮成一點
function insetCore(f){
  if(f.geometry.type!=='MultiPolygon')return f;
  const parts=f.geometry.coordinates.map(c=>({type:'Feature',geometry:{type:'Polygon',coordinates:c}}));
  const big=parts.reduce((a,b)=>d3.geoArea(b)>d3.geoArea(a)?b:a),c0=d3.geoCentroid(big);
  const near=parts.filter(q=>d3.geoDistance(c0,d3.geoCentroid(q))*6371<60);
  return{type:'Feature',geometry:{type:'MultiPolygon',coordinates:near.map(q=>q.geometry.coordinates)}}}

function layout(){
  const fig=$('fig');W=fig.clientWidth;H=fig.clientHeight;
  svg.attr('viewBox',`0 0 ${W} ${H}`);
  const main=feats.filter(f=>!'WZ'.includes(f.id));
  const pad=Math.max(16,W*.03);
  const proj=d3.geoMercator().fitExtent([[pad+W*.12,pad],[W-pad,H-pad]],{type:'FeatureCollection',features:main});
  const bw=Math.min(110,W*.2),bh=bw*.8;
  const boxes={Z:[pad,pad],W:[pad,pad+bh+28]};
  const paths={};
  for(const f of feats){
    let p=proj;
    if(boxes[f.id]){const[x,y]=boxes[f.id];p=d3.geoMercator().fitExtent([[x+8,y+8],[x+bw-8,y+bh-8]],insetCore(f))}
    paths[f.id]=d3.geoPath(p);
    const c=boxes[f.id]?[boxes[f.id][0]+bw/2,boxes[f.id][1]+bh/2]:proj(d3.geoCentroid(f));
    if(f.id==='F')c[1]+=14; // 新北中心移出台北
    cent[f.id]=c}
  gLand.selectAll('rect.inset').data(Object.entries(boxes)).join('rect').attr('class','inset')
    .attr('x',d=>d[1][0]).attr('y',d=>d[1][1]).attr('width',bw).attr('height',bh).attr('rx',6);
  const pick=id=>{S.sel=S.sel===id?null:id;S.town=null;draw()};
  const hideTip=hideTipUnlessTouch;
  // Tab 順序：本島由北到南，離島放最後
  const order=f=>(boxes[f.id]?1e4:0)+cent[f.id][1];
  gLand.selectAll('path.county').data(feats,f=>f.id).join('path').attr('class','county').attr('d',f=>paths[f.id](f))
    .attr('tabindex',0).attr('role','button').attr('aria-label',f=>names[f.id])
    .sort((a,b)=>order(a)-order(b))
    .on('click',(e,f)=>{pick(f.id);touchTip(e,()=>tip(e,f.id))})
    .on('keydown',(e,f)=>{
      if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(f.id)}
      else if(e.key==='Escape'&&S.sel){e.preventDefault();S.sel=null;draw()}})
    .on('focus',(e,f)=>{const r=e.currentTarget.getBoundingClientRect();
      tip({clientX:r.left+r.width/2,clientY:r.top+r.height/2},f.id)})
    .on('blur',hideTip)
    .on('mousemove',(e,f)=>tip(e,f.id)).on('mouseleave',hideTip);
  // 標籤：六都優先，與已放的標籤重疊就不畫（窄螢幕北部縣市很擠）
  const lblPos=f=>[cent[f.id][0],'WZ'.includes(f.id)?cent[f.id][1]+bh/2+16:cent[f.id][1]+4+({I:-9,Q:9,O:-6,A:-8}[f.id]||0)];
  const placed=[],show={},prio=f=>('AFHBDE'.includes(f.id)?0:1);
  for(const f of[...feats].sort((a,b)=>prio(a)-prio(b))){
    const[x,y]=lblPos(f),w=names[f.id].length*12+4,box=[x-w/2,y-12,x+w/2,y+2];
    const hit=placed.some(b=>box[0]<b[2]&&box[2]>b[0]&&box[1]<b[3]&&box[3]>b[1]);
    const narrowSkip=W<520&&!'AEBHDF'.includes(f.id);  // 窄螢幕只標六都
    show[f.id]=!hit&&!narrowSkip;if(show[f.id])placed.push(box)}
  gLbl.selectAll('text').data(feats,f=>f.id).join('text').attr('class','lbl').attr('text-anchor','middle')
    .attr('x',f=>lblPos(f)[0]).attr('y',f=>lblPos(f)[1]).text(f=>show[f.id]?names[f.id]:'');
  draw()}

// 觸控沒有滑過，點選後在點的位置短暫顯示提示框
// 點擊後瀏覽器常會補送 mouseleave，觸控後 2.5 秒內不因此隱藏
let touchTimer=null,touchAt=0;
function touchTip(e,show){if(e.pointerType!=='touch')return;touchAt=Date.now();show();clearTimeout(touchTimer);
  touchTimer=setTimeout(()=>$('tip').style.opacity=0,2500)}
const hideTipUnlessTouch=()=>{if(Date.now()-touchAt>2500)$('tip').style.opacity=0};

function arcPath(a,b){const[x1,y1]=a,[x2,y2]=b,mx=(x1+x2)/2,my=(y1+y2)/2,dx=x2-x1,dy=y2-y1;
  return`M${x1},${y1}Q${mx-dy*.25},${my+dx*.25} ${x2},${y2}`}

// ---- 鄉鎮下鑽：縣市選取後可進入該縣市的鄉鎮市區（日夜潮汐、國內遷徙） ----
const pctFmt=v=>(v>=0?'+':'−')+Math.abs(v*100).toFixed(1)+'%';
const permil=v=>(v>=0?'+':'−')+Math.abs(v).toFixed(1)+'‰';
const tName=c=>(S.townNames&&S.townNames[c])||c;
// 鄉鎮資料（towns-data.json）與邊界（towns.json）只在第一次下鑽時載入
function townSpec(){
  if(!TD)return null;
  if(S.mode==='tide'&&TD.tide&&Object.keys(TD.tide).length){const TT=TD.tide;return{
    val:c=>{const t=TT[c],d=dayOf(t),n=nightOf(t);return d!=null&&n?d/n-1:null},fv:pctFmt,
    hi:'日間人口增幅最大',lo:'日間人口減少最多',what:`顏色為${wkName()}日間相對夜間的增減`,
    tip:c=>{const t=TT[c];return t?`${wkName()}夜間 ${fmt(nightOf(t))}<br>${wkName()}日間 ${fmt(dayOf(t))}`:''},
    note:(c,v)=>{const t=TT[c];return`${wkName()}夜間 ${fmt(nightOf(t))}・日間 ${fmt(dayOf(t))}（${pctFmt(v)}）`},
    detail:(c,cOut)=>rows(`${wkName()}旅次・依時段`,['早晨','中午','午後','晚上'].map((n,i)=>[n,(tripsOf(TT[c])||[])[i]]),cOut)}}
  const MT=S.mode==='migration'&&TD.migration&&TD.migration[S.year];
  const hasNat=MT&&Object.values(MT).some(t=>t.length>3);
  const tcomp=(c,cOut)=>{const t=MT[c];return t&&t.length>3?comp(t[3],t[4],t[0]!=null&&t[1]!=null?t[0]-t[1]:null,t[2],true):''};
  if(MT&&S.view==='nat'&&hasNat){return{
    val:c=>{const t=MT[c];return t&&t[3]!=null&&t[4]!=null&&t[2]?(t[3]-t[4])/t[2]*1000:null},fv:permil,
    hi:'自然增加率最高',hiNeg:'自然減少最少',lo:'自然減少最多',what:`顏色為 ${S.year} 年每千人自然增加（出生－死亡）`,
    tip:c=>{const t=MT[c];return t?`出生 ${fmt(t[3])}<br>死亡 ${fmt(t[4])}<br>人口 ${fmt(t[2])}`:''},
    note:(c,v)=>{const t=MT[c];return`${S.year} 年　出生 ${fmt(t[3])}・死亡 ${fmt(t[4])}・每千人 ${v==null?'—':permil(v)}`},
    detail:tcomp}}
  if(MT){return{
    val:c=>{const t=MT[c];return t&&t[0]!=null&&t[1]!=null&&t[2]?(t[0]-t[1])/t[2]*1000:null},fv:permil,
    hi:'淨遷入率最高',lo:'淨遷出率最高',what:`顏色為 ${S.year} 年每千人淨遷入（含跨縣市、縣市內跨鄉鎮、國外與初設戶籍）`,
    tip:c=>{const t=MT[c];return t?`遷入 ${fmt(t[0])}<br>遷出 ${fmt(t[1])}<br>人口 ${fmt(t[2])}`:''},
    note:(c,v)=>{const t=MT[c];return`${S.year} 年　遷入 ${fmt(t[0])}・遷出 ${fmt(t[1])}・每千人 ${v==null?'—':permil(v)}`},
    detail:hasNat?tcomp:()=>''}}
  return null}
const hasTowns=()=>S.mode==='tide'?!!D.tide.hasTowns:S.mode==='migration'&&(M().townYears||[]).includes(S.year);
async function enterTowns(cid){
  if(!townTopo||!TD){const btn=$('townBtn');if(btn){btn.disabled=true;btn.textContent='載入鄉鎮資料…'}
    [townTopo,TD]=await Promise.all([fetch('data/towns.json').then(r=>r.json()),fetch('data/towns-data.json').then(r=>r.json())])}
  S.townFeats=topojson.feature(townTopo,townTopo.objects.towns).features
    .filter(f=>f.properties.COUNTYID===cid).map(f=>(f.id=f.properties.TOWNCODE,f))
    .sort((a,b)=>d3.geoCentroid(b)[1]-d3.geoCentroid(a)[1]);  // Tab 順序：由北到南（只排一次，重畫時不移動節點以免失去焦點）
  S.townNames=Object.fromEntries(S.townFeats.map(f=>[f.id,f.properties.TOWNNAME]));
  S.town=cid;S.townSel=null;$('tip').style.opacity=0;draw();$('townBack')&&$('townBack').focus()}
function exitTowns(){const c=S.town;S.town=null;S.townSel=null;S.townFeats=null;$('tip').style.opacity=0;draw();
  const p=[...document.querySelectorAll('path.county')].find(n=>n.__data__&&n.__data__.id===c);p&&p.focus()}
function townTip(e,code){const sp=townSpec();if(!sp)return;
  const el=$('tip');el.innerHTML=`<b>${esc(tName(code))}</b><br>`+sp.tip(code);const b=$('fig').getBoundingClientRect();
  el.style.left=Math.min(e.clientX-b.left+14,b.width-200)+'px';el.style.top=(e.clientY-b.top+14)+'px';el.style.opacity=1}
function drawTowns(sp,cIn,cOut,land){
  const fs=S.townFeats,pad=Math.max(20,W*.04);
  const gp=d3.geoPath(d3.geoMercator().fitExtent([[pad,pad],[W-pad,H-pad]],{type:'FeatureCollection',features:fs}));
  const mx=d3.max(fs,f=>Math.abs(sp.val(f.id)||0))||1;
  const fillT=c=>{const v=sp.val(c);return v==null?land:d3.interpolateRgb(land,v>=0?cIn:cOut)(Math.min(1,Math.sqrt(Math.abs(v)/mx))*.85)};
  const pickT=c=>{S.townSel=S.townSel===c?null:c;draw()};
  const hide=hideTipUnlessTouch;
  gTown.selectAll('path.town').data(fs,f=>f.id).join('path').attr('class','town').attr('d',gp)
    .attr('tabindex',0).attr('role','button').attr('aria-label',f=>tName(f.id))
    .attr('aria-pressed',f=>String(f.id===S.townSel)).classed('sel',f=>f.id===S.townSel)
    .attr('fill',f=>fillT(f.id)).style('fill',f=>fillT(f.id))
    .on('click',(e,f)=>{pickT(f.id);touchTip(e,()=>townTip(e,f.id))})
    .on('keydown',(e,f)=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pickT(f.id)}
      else if(e.key==='Escape'){e.preventDefault();if(S.townSel){S.townSel=null;draw()}else exitTowns()}})
    .on('focus',(e,f)=>{const r=e.currentTarget.getBoundingClientRect();townTip({clientX:r.left+r.width/2,clientY:r.top+r.height/2},f.id)})
    .on('blur',hide).on('mousemove',(e,f)=>townTip(e,f.id)).on('mouseleave',hide);
  const ranked=fs.map(f=>[tName(f.id),sp.val(f.id)]).filter(d=>d[1]!=null).sort((a,b)=>b[1]-a[1]);
  let side=`<button class="btn wide" id="townBack">← 返回縣市（Esc）</button>`;
  if(S.townSel){$('selName').textContent=`${names[S.town]} ${tName(S.townSel)}`;
    $('selNote').textContent=sp.note(S.townSel,sp.val(S.townSel));side+=sp.detail(S.townSel,cOut)}
  else{$('selName').textContent=`${names[S.town]}・鄉鎮市區`;
    $('selNote').textContent=`${fs.length} 個鄉鎮市區；${sp.what}`;
    const sc=v=>v>=0?cIn:cOut,hi=sp.hiNeg&&ranked.length&&ranked[0][1]<0?sp.hiNeg:sp.hi;
    side+=rows(hi,ranked.slice(0,5),sc,sp.fv)+rows(sp.lo,ranked.slice(-5).reverse(),sc,sp.fv)}
  return side}

function draw(){
  const y=S.year,cIn=css('--in'),cOut=css('--out'),land=css('--land');
  const tsp=S.town&&S.townFeats?townSpec():null,inTowns=!!tsp;
  if(S.town&&!tsp){S.town=null;S.townSel=null;S.townFeats=null}  // 換到沒有鄉鎮資料的年份或模式
  for(const g of[gLand,gArc,gBub,gLbl])g.style('display',inTowns?'none':null);
  gTown.style('display',inTowns?null:'none');if(!inTowns)gTown.selectAll('*').remove();
  for(const el of[$('seg-k'),$('k-k')])el.style.display=inTowns?'none':'';
  $('weekBox').hidden=!hasWeekend();
  d3.selectAll('.county').classed('sel',f=>f.id===S.sel).attr('aria-pressed',f=>String(f.id===S.sel));
  $('selName').textContent=S.sel?names[S.sel]:'全台';
  let arcs=[],fill=()=>land,side='',legend='',bubbles=[];
  if(S.mode==='migration'){
    const{od,ins,outs}=flowsOf(y);const net=id=>(ins[id]||0)-(outs[id]||0);
    const P=M().pop&&M().pop[y],per=id=>P?net(id)/P[id]*1000:net(id);
    const C=CH(y),nat=natOn(),townBtn=()=>hasTowns()?`<button class="btn wide" id="townBtn">看${esc(names[S.sel])}的鄉鎮市區</button>`:'';
    const natv=id=>{const c=C&&C[id];return c&&c[0]!=null&&c[1]!=null?c[0]-c[1]:null};
    const natPer=id=>{const v=natv(id);return v==null||!P?null:v/P[id]*1000};
    const val=nat?natPer:per;
    const mx=d3.max(Object.keys(names),id=>Math.abs(val(id)||0))||1;
    fill=id=>{const v=val(id);if(v==null)return land;const r=v/mx;return d3.interpolateRgb(land,r>0?cIn:cOut)(Math.min(1,Math.sqrt(Math.abs(r)))*.75)};
    const ccomp=id=>C?comp(C[id][0],C[id][1],C[id][2],P&&P[id]):'';
    for(const o in od)for(const d in od[o]){const v=od[o][d];if(v==null)continue;
      if(S.sel&&o!==S.sel&&d!==S.sel)continue;arcs.push({o,d,v})}
    arcs.sort((a,b)=>b.v-a.v);arcs=arcs.slice(0,S.sel?24:D.meta.maxArcs);
    if(nat){arcs=[];
      legend=`<span><i style="background:${cIn}"></i>出生多於死亡</span><span><i style="background:${cOut}"></i>死亡多於出生</span><span>縣市顏色：每千人自然增加</span>`;
      const T=k=>sum(Object.fromEntries(Object.keys(names).map(id=>[id,C[id][k]])));
      if(S.sel){const id=S.sel,c=C[id],v=natv(id);
        $('selNote').textContent=`${y} 年　出生 ${fmt(c[0])}・死亡 ${fmt(c[1])}・自然增加 ${v==null?'—':signed(v)}${natPer(id)!=null?`（每千人 ${permil(natPer(id))}）`:''}`;
        side=townBtn()+ccomp(id)}
      else{const b=T(0),d=T(1),so=T(2);
        $('selNote').textContent=`${y} 年全國出生 ${fmt(b)}、死亡 ${fmt(d)}，自然增加 ${signed(b-d)}，社會增加 ${signed(so)}`;
        const ranked=Object.keys(names).map(id=>[names[id],natPer(id)]).filter(d=>d[1]!=null).sort((a,b)=>b[1]-a[1]);
        const both=Object.keys(names).filter(id=>natv(id)>0&&C[id][2]>0).map(id=>names[id]);
        const sc=v=>v>=0?cIn:cOut,allNeg=ranked.length&&ranked[0][1]<0;
        side=rows(allNeg?'自然減少最少':'自然增加率最高',ranked.slice(0,5),sc,permil)+rows('自然減少最多',ranked.slice(-5).reverse(),sc,permil)+
          `<p class="note">${allNeg?`${y} 年每個縣市都是死亡多於出生。`:''}${both.length?`自然增加與社會增加都是正的：${esc(both.join('、'))}。`:`${y} 年沒有縣市的自然增加與社會增加同時為正。`}</p>`+
          spark(y,cIn,M().births,'每月全國出生數','人')}}
    else{
    legend=`<span><i style="background:${cIn}"></i>流入／淨流入</span><span><i style="background:${cOut}"></i>流出／淨流出</span><span>縣市顏色：${P?'每千人淨遷徙':'淨遷徙人數'}</span>`;
    if(S.sel){const id=S.sel;$('selNote').textContent=`${y} 年　遷入 ${fmt(ins[id])}・遷出 ${fmt(outs[id])}・淨 ${net(id)>0?'+':''}${fmt(net(id))}${P?`（每千人 ${per(id)>0?'+':''}${per(id).toFixed(1).replace('-','−')}）`:''}`;
      const top=Object.entries(od).map(([o,r])=>[o,r[id]]).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]).slice(0,6);
      const dest=Object.entries(od[id]||{}).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]).slice(0,6);
      side=townBtn()+rows('主要來源縣市',top.map(([o,v])=>[names[o],v]),cIn)+rows('主要去向縣市',dest.map(([d,v])=>[names[d],v]),cOut)+ccomp(id)}
    else{$('selNote').textContent=`${y} 年跨縣市遷徙 ${fmt(sum(ins))} 人次`;
      const ranked=Object.keys(names).map(id=>[names[id],net(id)]).sort((a,b)=>b[1]-a[1]);
      side=rows('淨流入最多',ranked.slice(0,5),cIn)+rows('淨流出最多',ranked.slice(-5).reverse().map(([n,v])=>[n,-v]),cOut)+spark(y,cIn)}}
    $('rule').textContent='規則：按年加總後小於 10 的格子不公開；任一縣市只藏一格時再多藏一格；一次最多 '+D.meta.maxArcs+' 條流線。';
    if(inTowns){side=drawTowns(tsp,cIn,cOut,land);arcs=[]}
  }else if(S.mode==='immigration'){
    const F=I().counties[y],N=I().national[y],P=I().pop[y];const rate=id=>(F[id].total||0)/P[id]*1000;
    const mx=d3.max(Object.keys(names),rate);
    fill=id=>d3.interpolateRgb(land,cIn)(Math.sqrt(rate(id)/mx)*.85);
    const asOf=I().months[y]<12?`${y} 年 ${I().months[y]} 月底`:`${y} 年底`;
    legend=`<span><i style="background:${cIn}"></i>每千名戶籍人口的外來居留人數（越深越多）</span>`;
    const NT=(I().nationality||{})[y];
    const natRows=rows('全國・依身分別（不細分到縣市）',Object.entries(N.parts),cOut)+
      (NT?rows(`全國・外國人依國籍（${NT.year} 年底）`,NT.top,cOut)+
        `<p class="note">${NT.year} 年底外僑居留 ${fmt(NT.total)} 人，其中移工 ${fmt(NT.migrant_workers)} 人。國籍只提供全國數字。</p>`:'');
    if(S.sel){const r=F[S.sel];$('selNote').textContent=`${asOf}　居留 ${fmt(r.total)} 人・每千人 ${rate(S.sel).toFixed(1)}`;
      side=natRows}
    else{$('selNote').textContent=`${asOf}外來人口居留 ${fmt(N.total)} 人`;
      side=rows('每千人最多',Object.keys(names).map(id=>[names[id],rate(id)]).sort((a,b)=>b[1]-a[1]).slice(0,5),cIn,v=>v.toFixed(1))+
        natRows+spark(y,cIn,I().monthly,'每月底外來人口居留人數','人')}
    $('rule').textContent='規則：移民資料最細到縣市，縣市只公開總數；身分別與國籍只給全國總量；逾期居留不上地圖。';
  }else{
    const T=D.tide.counties,k=S.tide,pct=(a,b)=>((a/b-1)*100).toFixed(1).replace('-','−');
    const when=D.tide.period?`${D.tide.period.slice(0,4)} 年 ${+D.tide.period.slice(5)} 月`:'';
    $('tideNote').textContent=when?`資料時點：${when}，${wkName()}一個月內行動裝置最常出現的位置。夜間為 19 時至隔日 7 時，日間為 7 時至 19 時。`:'';// 圓的比例尺取平日、假日的最大值，切換時大小可直接比較
    const r=d3.scaleSqrt().domain([0,d3.max(Object.values(T),t=>Math.max(t.day||0,t.night||0,t.day_weekend||0,t.night_weekend||0))]).range([0,Math.min(W,H)*.075]);
    const kv=t=>k==='day'?dayOf(t):nightOf(t);
    bubbles=Object.keys(T).map(id=>({id,r:r(kv(T[id])||0),g:(dayOf(T[id])||0)/(nightOf(T[id])||1)}));
    legend=`<span><i style="background:${cIn}"></i>白天人變多</span><span><i style="background:${cOut}"></i>白天人變少</span>`;
    if(S.sel){const t=T[S.sel],n=nightOf(t),d=dayOf(t),wn=wkName();$('selNote').textContent=`${wn}夜間 ${fmt(n)}・日間 ${fmt(d)}（${d>=n?'+':''}${pct(d,n)}%）`+
        (t.registered?`；戶籍 ${fmt(t.registered)}，${wn}夜間比戶籍${n>=t.registered?'多':'少'} ${fmt(Math.abs(n-t.registered))}`:'');
      side=(hasTowns()?`<button class="btn wide" id="townBtn">看${esc(names[S.sel])}的鄉鎮市區</button>`:'')+
        rows(`${wkName()}旅次・依時段`,['早晨','中午','午後','晚上'].map((n,i)=>[n,(tripsOf(t)||[])[i]]),cOut)}
    else{$('selNote').textContent=k==='day'?'白天：人往都市核心集中':'夜間：人回到住的地方';
      const g=Object.keys(T).map(id=>[names[id],(dayOf(T[id])/nightOf(T[id])-1)*100]).sort((a,b)=>b[1]-a[1]);
      side=rows('日間人口增幅最大',g.slice(0,4),cIn,v=>'+'+v.toFixed(1)+'%')+rows('日間人口減少最多',g.slice(-4).reverse().map(([n,v])=>[n,-v]),cOut,v=>'−'+v.toFixed(1)+'%')}
    $('rule').textContent='資料型態：電信信令人口統計，以基地台訊號推估，不含個人資料；可下鑽到鄉鎮市區，不定期發布。';
    if(inTowns){side=drawTowns(tsp,cIn,cOut,land);bubbles=[]}
  }
  d3.selectAll('.county').attr('fill',f=>fill(f.id)).style('fill',f=>fill(f.id));
  const w=d3.scaleSqrt().domain([0,d3.max(arcs,a=>a.v)||1]).range([.6,S.sel?7:9]);
  gArc.selectAll('path').data(arcs,a=>a.o+a.d).join('path').attr('class','arc')
    .attr('d',a=>arcPath(cent[a.o],cent[a.d])).attr('stroke-width',a=>w(a.v))
    .attr('stroke',a=>S.sel?(a.d===S.sel?cIn:cOut):cIn);
  gBub.selectAll('circle').data(bubbles,b=>b.id).join(en=>en.append('circle').attr('class','bubble').attr('r',0))
    .attr('cx',b=>cent[b.id][0]).attr('cy',b=>cent[b.id][1]).attr('r',b=>b.r)
    .attr('fill',b=>d3.interpolateRgb(b.g>=1?cIn:cOut,css('--bg'))(.25)).attr('fill-opacity',.8);
  $('legend').innerHTML=legend;$('side').innerHTML=side;
  if($('townBtn'))$('townBtn').onclick=()=>enterTowns(S.sel);
  if($('townBack'))$('townBack').onclick=exitTowns;
  $('yr').textContent=y;$('yearBox').hidden=S.mode==='tide';
  $('viewBox').hidden=!(S.mode==='migration'&&CH(y));for(const v of['mig','nat'])$('v-'+v).setAttribute('aria-pressed',S.view===v);$('tideBox').hidden=S.mode!=='tide';
  const src=sourceHtml();$('src').className='src '+src.cls;$('src').innerHTML=src.html;
  let note=null;if(S.mode==='migration'){const parts=[];
    if(M().scope&&M().scope[y]==='municipal')parts.push('這一年的流線只顯示與六都相關的流向（遷入遷出統計只拆到六都；完整縣市流向自 2024 年起）。');
    if(M().months[y]<12)parts.push(`只有 ${M().months[y]} 個月的資料。`);
    const gap=(M().changeGaps||{})[y];if(gap)parts.push(`${gap.map(p=>`${+p.slice(5)} 月`).join('、')}的出生、死亡資料官方查無，這一年不拆自然增加與社會增加。`);
    if(M().notes[y])parts.push(M().notes[y]);note=parts.join(' ')||null}
  else if(S.mode==='immigration')note=I().notes[y]||null;
  $('yrNote').hidden=!note;$('yrNote').textContent=note||'';
  const sp=$('spark');if(sp)sp.onclick=e=>{const t=e.target.closest('rect');if(t&&yearsOf(S.mode).includes(+t.dataset.y)){S.yearOf[S.mode]=S.year=+t.dataset.y;$('slider').value=S.year;draw()}};
  for(const m of['migration','immigration','tide'])$('t-'+m).setAttribute('aria-selected',S.mode===m);
  writeHash()}

function rows(title,data,color,f=fmt){const mx=d3.max(data,d=>Math.abs(d[1]||0))||1,col=v=>typeof color==='function'?color(v):color;
  return`<div><p class="k">${esc(title)}</p><div class="rows">${data.map(([n,v])=>`<div class="row"><span>${esc(n)}</span><span class="bar" style="width:${v==null?2:Math.max(2,Math.abs(v)/mx*100)}%;background:${col(v)}"></span><span class="v">${esc(v==null?'<10':f(v))}</span></div>`).join('')}</div></div>`}

function tip(e,id){const t=$('tip'),y=S.year;let h=`<b>${esc(names[id])}</b><br>`;
  if(natOn()){const c=CH(y)[id],P=M().pop&&M().pop[y],v=c[0]!=null&&c[1]!=null?c[0]-c[1]:null;
    h+=`出生 ${fmt(c[0])}<br>死亡 ${fmt(c[1])}<br>自然增加 ${v==null?'—':signed(v)}${v!=null&&P?`（每千人 ${permil(v/P[id]*1000)}）`:''}`}
  else if(S.mode==='migration'){const{ins,outs}=flowsOf(y),n=(ins[id]||0)-(outs[id]||0),P=M().pop&&M().pop[y];h+=`遷入 ${fmt(ins[id])}<br>遷出 ${fmt(outs[id])}<br>淨 ${n>0?'+':''}${fmt(n)}${P?`（每千人 ${(n/P[id]*1000).toFixed(1).replace('-','−')}）`:''}`}
  else if(S.mode==='immigration'){const v=I().counties[y][id].total;h+=`外來人口居留 ${fmt(v)}<br>每千人 ${v==null?'—':(v/I().pop[y][id]*1000).toFixed(1)}`}
  else{const t=D.tide.counties[id];h+=`${wkName()}夜間 ${fmt(nightOf(t))}<br>${wkName()}日間 ${fmt(dayOf(t))}`+(t.registered?`<br>戶籍 ${fmt(t.registered)}`:'')}
  t.innerHTML=h;const b=$('fig').getBoundingClientRect();
  t.style.left=Math.min(e.clientX-b.left+14,b.width-200)+'px';t.style.top=(e.clientY-b.top+14)+'px';t.style.opacity=1}

function setMode(m){stop();S.mode=m;S.sel=null;S.town=null;S.townSel=null;syncYears();draw()}

// ---- 網址記錄畫面狀態，可直接分享：#mode=tide&c=A&town=1&t=63000010&k=day&w=weekend ----
const MODES=['migration','immigration','tide'];
function stateHash(){const p=new URLSearchParams();p.set('mode',S.mode);
  if(S.mode!=='tide')p.set('y',S.year);if(S.mode==='migration'&&S.view!=='mig')p.set('v',S.view);
  else{if(S.tide!=='night')p.set('k',S.tide);if(S.week!=='work')p.set('w',S.week)}
  if(S.sel)p.set('c',S.sel);if(S.town)p.set('town','1');if(S.townSel)p.set('t',S.townSel);
  return'#'+p.toString()}
function writeHash(){if(!S.ready)return;const h=stateHash();if(location.hash!==h)history.replaceState(null,'',h)}
function readHash(){const h=decodeURIComponent(location.hash.slice(1));if(!h)return{};
  if(MODES.includes(h))return{mode:h};  // 舊網址 #tide
  return Object.fromEntries(new URLSearchParams(h))}
function syncTideButtons(){for(const k of['night','day'])$(k).setAttribute('aria-pressed',S.tide===k);
  for(const w of['work','weekend'])$(w).setAttribute('aria-pressed',S.week===w)}
function applyState(q){
  stop();if(MODES.includes(q.mode))S.mode=q.mode;syncYears();
  const ys=yearsOf(S.mode)||[];if(q.y&&ys.includes(+q.y)){S.year=S.yearOf[S.mode]=+q.y;$('slider').value=S.year}
  S.view=q.v==='nat'?'nat':'mig';if(['night','day'].includes(q.k))S.tide=q.k;if(['work','weekend'].includes(q.w))S.week=q.w;syncTideButtons();
  S.sel=names[q.c]?q.c:null;S.town=null;S.townSel=null;S.townFeats=null}
async function applyTowns(q){
  if(S.sel&&(q.town||q.t)&&hasTowns()){await enterTowns(S.sel);
    if(q.t&&S.townNames[q.t]){S.townSel=q.t;draw()}}}
window.addEventListener('hashchange',async()=>{if(location.hash===stateHash())return;
  const q=readHash();applyState(q);draw();await applyTowns(q);writeHash()});
$('share').onclick=async()=>{writeHash();
  try{await navigator.clipboard.writeText(location.href);$('shareNote').textContent='已複製連結'}
  catch(e){$('shareNote').textContent='請從網址列複製：'+location.href}
  setTimeout(()=>$('shareNote').textContent='',4000)};
function stop(){if(S.timer){clearInterval(S.timer);S.timer=null;$('play').textContent='播放'}}
for(const m of['migration','immigration','tide'])$('t-'+m).onclick=()=>setMode(m);
$('slider').oninput=e=>{S.year=S.yearOf[S.mode]=+e.target.value;draw()};
$('play').onclick=()=>{if(S.timer){stop();return}
  const ys=yearsOf(S.mode),last=ys[ys.length-1];$('play').textContent='暫停';if(S.year>=last)S.year=ys[0]-1;
  S.timer=setInterval(()=>{S.year=S.yearOf[S.mode]=S.year+1;$('slider').value=S.year;draw();if(S.year>=last)stop()},1100)};
for(const k of['night','day'])$(k).onclick=()=>{S.tide=k;syncTideButtons();draw()};
for(const w of['work','weekend'])$(w).onclick=()=>{S.week=w;syncTideButtons();draw()};
for(const v of['mig','nat'])$('v-'+v).onclick=()=>{S.view=v;draw()};

Promise.all([fetch('data/flows.json').then(r=>r.json()),fetch('data/counties.json').then(r=>r.json())]).then(([data,topo])=>{
  D=data;
  for(const c of D.counties){names[c.id]=c.name;pops[c.id]=c.pop}
  feats=topojson.feature(topo,topo.objects.counties).features.map(f=>(f.id=f.properties.COUNTYID,f));
  svg=d3.select('#map');gLand=svg.append('g');gArc=svg.append('g');gBub=svg.append('g');gLbl=svg.append('g');gTown=svg.append('g');
  $('load').remove();
  const q=readHash();applyState(q);layout();
  document.querySelector('.main').classList.remove('loading');
  // 網址指定鄉鎮時先載入鄉鎮資料；之後才開始把狀態寫回網址，以免覆蓋分享來的網址
  applyTowns(q).catch(()=>{}).finally(()=>{S.ready=true;writeHash()});
  // ResizeObserver 一開始會立刻回呼一次；尺寸沒變就不重畫，避免首次載入畫兩次
  let lastSize=W+'x'+H;
  const ro=new ResizeObserver(()=>{const f=$('fig'),s=f.clientWidth+'x'+f.clientHeight;if(s!==lastSize){lastSize=s;layout()}});ro.observe($('fig'));
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change',draw);
  new MutationObserver(draw).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
}).catch(err=>{$('load').textContent='資料載入失敗：'+err.message});
}
