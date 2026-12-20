'use strict';
// 字型：HTML 只先 preload；這支程式在頁尾執行時才改成樣式表，屬於程式插入的樣式表，不擋首次繪製。
// （CSP 不允許 inline onload，所以不用 onload="this.rel='stylesheet'" 的寫法）
{const l=document.getElementById('fontcss');if(l)l.rel='stylesheet'}
{
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const probe=document.createElement('i');probe.style.display='none';document.body.append(probe);
const css=n=>{probe.style.color=`var(${n})`;return getComputedStyle(probe).color};
const S={mode:'migration',view:'mig',lang:'zh',hill:false,sea:false,seaMon:0,seaTimer:null,year:0,yearOf:{},sel:null,tide:'night',week:'work',timer:null,town:null,townSel:null,townFeats:null,ready:false};
const isEn=()=>S.lang==='en';
const fmt=v=>v==null?'<10':(v<0?'−':'')+Math.abs(Math.round(v)).toLocaleString(isEn()?'en-US':'zh-TW');
// ---- 雙語文字（只翻譯介面文字，不動資料檔） ----
const MON_EN=['','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const AGENCY_EN={'內政部戶政司':'Dept. of Household Registration, MOI','內政部移民署':'National Immigration Agency, MOI','內政部統計處':'Dept. of Statistics, MOI'};
const DS_EN={
  '現住人口遷入、遷出登記統計':'In- & Out-Migration Registration',
  '各直轄市、縣(市)間遷徙人口數按性別分':'Inter-County Migration by Sex',
  '村里戶數、單一年齡人口':'Village Households & Population by Age',
  '各村(里)戶籍人口統計月報表':'Monthly Village Vital Statistics',
  '各村(里)人口統計月報表(含同婚)':'Monthly Village Vital Statistics (incl. Same-Sex Marriage)',
  '外來人口在臺居留人數─按區域別、性別分':'Foreign Residents in Taiwan by County & Sex',
  '外僑居留人數─按國籍別職業別分':'Foreign Residents by Nationality & Occupation',
  '全國各縣市電信信令人口統計資料（夜間停留、日間活動、特定區域旅次）':'Telecom Signaling Population (Nighttime, Daytime & Regional Trips)'};
const STATUS_EN={
  '外國人':'Foreign nationals',
  '中國大陸地區人民':'People from Mainland China',
  '香港澳門居民':'Hong Kong & Macao residents',
  '無戶籍國民':'Nationals without HHR',
  '未詳':'Unspecified'};
const NAT_EN={
  '印尼':'Indonesia','越南':'Vietnam','菲律賓':'Philippines','泰國':'Thailand','馬來西亞':'Malaysia',
  '日本':'Japan','美國':'United States','韓國':'South Korea','印度':'India','緬甸':'Myanmar',
  '新加坡':'Singapore','英國':'United Kingdom','加拿大':'Canada','澳洲':'Australia','其他':'Other'};
const MIG_NOTES_EN={
  2024:'Domestic moves of all types were elevated from Sep to Nov 2024, and surged further in Feb, Mar, and May 2025—around the rollout of Taiwan\'s House Tax 2.0 differential rates.',
  2025:'Migration spiked unusually in Feb, Mar, and May 2025, mainly from Taipei City to New Taipei and Taoyuan. This likely reflects House Tax 2.0: owner-occupied preferential rates required household registration by Mar 24 (later extended to Jun 2). Household registration moves do not always reflect physical relocation.',
  2026:'Full-year volume was notably lower, with inter-county, intra-county, and same-township moves all down 20–30%, while arrivals from abroad and initial registrations stayed normal. The 2024–2026 average matches 2018–2023, suggesting some registrations were pulled forward into late 2024–H1 2025 ahead of House Tax 2.0, alongside a 9-year low in housing transactions since 2025. Both are hypotheses pending official explanation.'};
const STATIC_HTML={zh:{},en:{
  subTitle:'A Tidal Island Atlas — Where Taiwan Moves',
  lede:'An interactive atlas of Taiwan\'s population flows. All three modes use official Ministry of the Interior statistics: domestic migration and foreign residency since 2018, and telecom signaling daytime/nighttime population (Nov 2020). Each mode cites its source. Click a county to inspect flows, or drag the timeline to watch changes over time.',
  't-migration':'Migration','t-immigration':'Residency','t-tide':'Day/Night',
  'k-year':'Year','k-view':'County shading','v-mig':'Net migration','v-nat':'Natural change',
  'k-k':'Time of day',night:'Nighttime',day:'Daytime','k-week':'Weekday / Weekend',work:'Weekday',weekend:'Weekend',
  'k-hill':'Terrain basemap',hillBtn:'20m Hillshade',
  'k-sea':'Ocean currents (long-term mean)',seaBtn:'Surface currents','k-seaMon':'Month',
  share:'Copy link to this view',csvBtn:'Download data (CSV)',
  'col-how':'<h2>How the data is built</h2><p>GitHub Actions periodically downloads official open data from the Ministry of the Interior (Department of Household Registration, National Immigration Agency, and Department of Statistics), validates schemas, aggregates counts, applies privacy rules, and generates static files for this site. Pure static site: no backend, no login, no location tracking.</p><p class="note">v1.0.0 · Code <a href="https://github.com/Galen-Chu/EbbFlowTide/blob/main/LICENSE">MIT License</a> · <a href="https://github.com/Galen-Chu/EbbFlowTide">Source</a></p>',
  'col-privacy':'<h2>Privacy rules enforced in code</h2><ul><li>Cells under 10 after annual aggregation are suppressed and shown as "&lt;10"</li><li>Secondary suppression hides a second cell whenever only one cell in a county row or column is suppressed, preventing subtraction recovery</li><li>Foreign residency is published at county level as totals only; status and nationality breakdowns are national totals only</li><li>Overstay data is excluded; at most 40 flow arcs are drawn at once</li></ul>',
  'col-sources':'<h2>Data sources</h2><p>Domestic migration (official): MOI Dept. of Household Registration in/out migration registration (since 2018), inter-county migration by sex (since Aug 2023), village households &amp; population by age, and village births &amp; deaths (natural change = births − deaths; net migration = in − out), under Taiwan Open Government Data License v1. Foreign residency (official): MOI National Immigration Agency foreign residents by county &amp; sex (month-end valid ARC/APRC holders via MOI Statistics Query); per-1,000 rates use same-month household-registered population; status breakdowns are national only. By nationality (official, national only): NIA foreign residents by nationality &amp; occupation (year-end, foreign passport holders). Day/Night tide (official): MOI Dept. of Statistics telecom signaling population (Nov 2020; using the edition matching the MOI press release and reconciled with township totals), compared against same-month registered population. Map boundaries: taiwan-atlas (NLSC/MOI). Hillshade basemap: MOI 20m DTM Hillshade (MOI_HILLSHADE, NLSC, static basemap). Ocean currents: Central Weather Administration Northwest Pacific 0.25° climatological surface currents (C-A0090-001; annual and monthly long-term means, not conditions in any given year).</p>'}};
const STATIC_ATTRS={zh:{},en:{
  map:{'aria-label':'Interactive map of Taiwan population flows: press Tab to move north to south across counties, Enter or Space to select, Esc to clear'},
  ctrlPanel:{'aria-label':'Controls'},detailPanel:{'aria-label':'Selection details'},
  slider:{'aria-label':'Year'}}};
function snapshotZh(){
  for(const id of Object.keys(STATIC_HTML.en)){const el=$(id);if(el)STATIC_HTML.zh[id]=el.innerHTML}
  for(const[id,as]of Object.entries(STATIC_ATTRS.en)){const el=$(id);if(!el)continue;STATIC_ATTRS.zh[id]={};
    for(const a of Object.keys(as))STATIC_ATTRS.zh[id][a]=el.getAttribute(a)||''}}
function applyLang(){
  const L=S.lang;document.documentElement.lang=isEn()?'en':'zh-Hant-TW';
  for(const[id,html]of Object.entries(STATIC_HTML[L])){const el=$(id);if(el)el.innerHTML=html}
  for(const[id,as]of Object.entries(STATIC_ATTRS[L])){const el=$(id);if(!el)continue;
    for(const[a,v]of Object.entries(as))el.setAttribute(a,v)}
  const pl=$('play');if(pl){const txt=S.timer?(isEn()?'Pause':'暫停'):(isEn()?'Play':'播放');pl.textContent=txt;pl.setAttribute('aria-label',txt)}
  seaControls();
  const lb=$('langBtn');if(lb){lb.textContent=isEn()?'中文':'EN';lb.setAttribute('aria-label',isEn()?'中文（切換為繁體中文）':'EN (Switch to English)');lb.lang=isEn()?'zh-Hant-TW':'en'}}
function trStatus(k){return isEn()?STATUS_EN[k]||k:k}
function trNat(k){return isEn()?NAT_EN[k]||k:k}
function trImmNote(y,s){
  if(!isEn())return s;
  const m=/^(\d{4}) 年為 (\d+) 月底的人數（最新一期）。$/.exec(s||'');
  return m?`Data for ${m[1]} reflects the end of ${MON_EN[+m[2]]} (latest release).`:s}
// 日夜潮汐的平日／假日取值
const WK=()=>S.week==='weekend',wkName=()=>isEn()?(WK()?'Weekend':'Weekday'):(WK()?'假日':'平日');
const nightOf=t=>t&&(WK()?t.night_weekend:t.night),dayOf=t=>t&&(WK()?t.day_weekend:t.day),tripsOf=t=>t&&(WK()?t.trips_weekend:t.trips);
const hasWeekend=()=>D&&D.tide&&Object.values(D.tide.counties).some(t=>t.night_weekend!=null);
let D,feats,cent={},names={},namesEn={},pops={},svg,gDefs,gLand,gHill,gArc,gBub,gLbl,gTown,gTownHill,W=0,H=0,townTopo=null,TD=null,hillMeta=null,hillReq=null,mainProj=null;
const cName=id=>isEn()?(namesEn[id]||names[id]||id):(names[id]||id);
const cShort=id=>{if(!isEn())return names[id]||id;
  if(id==='J')return'Hsinchu Co.';if(id==='Q')return'Chiayi Co.';
  return(namesEn[id]||names[id]||id).replace(/ (City|County)$/,'')};

const sum=o=>Object.values(o||{}).reduce((a,v)=>a+(v||0),0);
const M=()=>D.migration,I=()=>D.immigration;
const LAYER={migration:M,immigration:I,tide:()=>D.tide};
const yearsOf=m=>LAYER[m]?LAYER[m]().years:D.years;
function flowsOf(y){return{od:M().od[y],ins:M().ins[y],outs:M().outs[y]}}
// 人口增減組成：自然增加（出生－死亡）＋社會增加（所有遷入－所有遷出）
const CH=y=>(M().change||{})[y];
const natOn=()=>S.mode==='migration'&&S.view==='nat'&&!!CH(S.year);
const signed=v=>(v>0?'+':'')+fmt(v);
function comp(b,d,so,P,town=false){
  if(b==null||d==null)return`<p class="note">${isEn()?'Birth or death count is below 10; population change breakdown is suppressed.':'出生或死亡數小於 10，不公開人口增減組成。'}</p>`;
  const n=b-d,cIn=css('--in'),cOut=css('--out');
  if(isEn()){const pm=v=>P?` (${permil(v/P*1000)} per 1,000)`:'';
    return rows('Population change breakdown',[['Natural change',n],['Net migration',so],['Total',n+so]],v=>v>=0?cIn:cOut,signed)+
      `<p class="note">Natural change = births ${fmt(b)} − deaths ${fmt(d)}${pm(n)}; net migration = in − out${pm(so)}. ${town?'Includes intra-county moves, international migration, and initial registrations.':'Includes international migration and initial registrations (broader than inter-county flows).'}</p>`}
  const pm=v=>P?`（每千人 ${permil(v/P*1000)}）`:'';
  return rows('人口增減組成',[['自然增加',n],['社會增加',so],['合計',n+so]],v=>v>=0?cIn:cOut,signed)+
    `<p class="note">自然增加＝出生 ${fmt(b)}－死亡 ${fmt(d)}${pm(n)}；社會增加＝遷入－遷出${pm(so)}。${town?'社會增加含縣市內跨鄉鎮、國外遷入遷出與初設戶籍。':'社會增加含國外遷入遷出與初設戶籍，範圍比跨縣市遷徙大。'}</p>`}
function sourceHtml(){
  const L=LAYER[S.mode]&&LAYER[S.mode]();
  if(L&&D.meta.layers[S.mode]==='real'){const ds=L.datasets||[L.dataset];
    if(isEn()){const ag=[...new Set(ds.map(d=>AGENCY_EN[d.agency]||d.agency))].join('; ');
      const range=L.first===L.last?esc(L.first):`${esc(L.first)} to ${esc(L.last)}`;
      return{cls:'real',html:`Official data | ${esc(ag)}: ${ds.map(d=>`<a href="${esc(d.url)}">${esc(DS_EN[d.name]||d.name)}</a>`).join(', ')} (${range})`}}
    const ag=[...new Set(ds.map(d=>d.agency))].join('、');
    return{cls:'real',html:`真實資料｜${esc(ag)}：${ds.map(d=>`<a href="${esc(d.url)}">${esc(d.name)}</a>`).join('、')}（${L.first===L.last?esc(L.first):`${esc(L.first)} 至 ${esc(L.last)}`}）`}}
  return{cls:'demo',html:isEn()?'Demo data | Generated by a gravity model for UI testing, not official statistics':'示意資料｜由重力模型產生，用來驗證介面，非官方統計'}}
function spark(y,cIn,ms=M().monthly,title=isEn()?'Monthly inter-county moves':'每月跨縣市遷徙人次',unit=isEn()?'moves':'人次'){
  if(!ms||!ms.length)return'';
  const w=320,h=64,mx=d3.max(ms,d=>d[1]),bw=w/ms.length,peak=ms.reduce((a,b)=>b[1]>a[1]?b:a),mute=css('--rule');
  const bars=ms.map(([p,v],i)=>`<rect data-y="${esc(p.slice(0,4))}" x="${(i*bw+.5).toFixed(1)}" y="${(h-v/mx*h).toFixed(1)}" width="${Math.max(1,bw-1).toFixed(1)}" height="${(v/mx*h).toFixed(1)}" fill="${p.startsWith(y+'-')?cIn:mute}"><title>${esc(p)}${isEn()?': ':'：'}${fmt(v)} ${esc(unit)}</title></rect>`).join('');
  const peakTxt=isEn()?`Peak ${fmt(peak[1])} (${esc(peak[0])})`:`最高 ${fmt(peak[1])}（${esc(peak[0])}）`;
  const aria=isEn()?`${title} bar chart`:`${title}長條圖`;
  return`<div><p class="k">${esc(title)}</p><svg class="spark" id="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="${esc(aria)}">${bars}</svg><div class="sparkaxis"><span>${esc(ms[0][0])}</span><span>${peakTxt}</span><span>${esc(ms[ms.length-1][0])}</span></div></div>`}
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

// ---- 20 公尺 DTM 山影底圖（靜態 WebP，按下開關或網址 h=1 才載入，不影響首次載入效能） ----
async function ensureHill(){
  if(hillMeta)return hillMeta;
  if(!hillReq)hillReq=fetch('data/hillshade.json').then(r=>r.json()).then(m=>(hillMeta=m));
  return hillReq}
function placeHill(g,clipId,proj,show){
  if(!show||!hillMeta||!proj){g.selectAll('image').remove();return}
  const[w,s,e,n]=hillMeta.bounds,[x0,y0]=proj([w,n]),[x1,y1]=proj([e,s]);
  g.selectAll('image').data([0]).join('image').attr('class','hill').attr('href','data/hillshade.webp')
    .attr('x',x0).attr('y',y0).attr('width',x1-x0).attr('height',y1-y0)
    .attr('preserveAspectRatio','none').attr('clip-path',`url(#${clipId})`)}

// ---- 海流（氣象署 C-A0090-001 氣候平均表層流，tools/build_currents.py 預先裁切）----
// 按下開關或網址 sea=1 才載入；開啟時主地圖改用 SEA_VIEW（西、南、東、北）把海峽與東岸外海納入畫面。
// 流線畫在縣市底下的 canvas，陸地會蓋住；prefers-reduced-motion 時改畫靜態流線。
const SEA_VIEW=[118.6,21.3,123.6,26.5];
let SEA=null,seaReq=null;
const sea={raf:0,key:'',parts:[],spawn:[],ctx:null,proj:null,color:'',frame:0};
async function ensureSea(){
  if(SEA)return SEA;
  if(!seaReq)seaReq=fetch('data/currents.json').then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(d=>(SEA=d)).catch(e=>{seaReq=null;throw e});
  return seaReq}
const seaField=()=>SEA&&SEA.fields[String(S.seaMon)];
// 雙線性內插；四個角點至少有一半權重有資料才算，否則視為無資料（不外插到陸地或空白海域）
function seaAt(lon,lat){
  const f=seaField(),g=SEA.grid,x=(lon-g.lon0)/g.dx,y=(g.lat0-lat)/g.dy,i=Math.floor(x),j=Math.floor(y),fx=x-i,fy=y-j;
  let su=0,sv=0,sw=0;
  for(const[di,dj,w]of[[0,0,(1-fx)*(1-fy)],[1,0,fx*(1-fy)],[0,1,(1-fx)*fy],[1,1,fx*fy]]){
    const ii=i+di,jj=j+dj;if(!w||ii<0||jj<0||ii>=g.nx||jj>=g.ny)continue;
    const k=jj*g.nx+ii,u=f.u[k];if(u==null)continue;su+=u*w;sv+=f.v[k]*w;sw+=w}
  return sw>=.5?[su/sw,sv/sw]:null}
const SEA_DEG=0.00011;  // 每幀每 cm/s 前進的緯度（1 m/s 約每幀 0.011 度）
const seaStep=(p,uv,k=SEA_DEG)=>[p[0]+uv[0]*k/Math.cos(p[1]*Math.PI/180),p[1]+uv[1]*k];
const seaBucket=s=>s<20?0:s<50?1:2;
const SEA_STYLE=[[.4,1],[.7,1.4],[.95,2]];  // [不透明度, 線寬]：越快越深越粗
const seaReduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
function seaStop(){if(sea.raf)cancelAnimationFrame(sea.raf);sea.raf=0}
function seaSpawn(p){
  const c=sea.spawn[Math.floor(Math.random()*sea.spawn.length)];
  p.lon=c[0]+(Math.random()-.5)*.25;p.lat=c[1]+(Math.random()-.5)*.25;p.age=Math.floor(Math.random()*90);p.max=60+Math.floor(Math.random()*60)}
function seaFrame(){
  const ctx=sea.ctx;if(!ctx)return;
  ctx.globalCompositeOperation='destination-in';ctx.fillStyle='rgba(0,0,0,.9)';ctx.fillRect(0,0,W,H);
  ctx.globalCompositeOperation='source-over';
  const segs=[[],[],[]];
  for(const p of sea.parts){
    const uv=++p.age<p.max&&seaAt(p.lon,p.lat);
    if(!uv){seaSpawn(p);continue}
    const a=sea.proj([p.lon,p.lat]),[lon,lat]=seaStep([p.lon,p.lat],uv),b=sea.proj([lon,lat]);
    p.lon=lon;p.lat=lat;
    if(b[0]<0||b[1]<0||b[0]>W||b[1]>H){seaSpawn(p);continue}
    segs[seaBucket(Math.hypot(uv[0],uv[1]))].push(a,b)}
  ctx.strokeStyle=sea.color;ctx.lineCap='round';
  segs.forEach((s,i)=>{if(!s.length)return;ctx.globalAlpha=SEA_STYLE[i][0];ctx.lineWidth=SEA_STYLE[i][1];ctx.beginPath();
    for(let k=0;k<s.length;k+=2){ctx.moveTo(s[k][0],s[k][1]);ctx.lineTo(s[k+1][0],s[k+1][1])}ctx.stroke()});
  ctx.globalAlpha=1;sea.frame++;
  sea.raf=requestAnimationFrame(seaFrame)}
// 減少動態效果：每個有資料的格子畫一條固定長度的流線＋末端小點
function seaStatic(){
  const ctx=sea.ctx;ctx.clearRect(0,0,W,H);ctx.strokeStyle=ctx.fillStyle=sea.color;ctx.lineCap='round';
  for(const c of sea.spawn){let p=[c[0],c[1]];const uv0=seaAt(p[0],p[1]);if(!uv0)continue;
    const s=seaBucket(Math.hypot(uv0[0],uv0[1]));ctx.globalAlpha=SEA_STYLE[s][0];ctx.lineWidth=SEA_STYLE[s][1];
    ctx.beginPath();let q=sea.proj(p);ctx.moveTo(q[0],q[1]);
    for(let n=0;n<10;n++){const uv=seaAt(p[0],p[1]);if(!uv)break;p=seaStep(p,uv,SEA_DEG*2.2);q=sea.proj(p);ctx.lineTo(q[0],q[1])}
    ctx.stroke();ctx.beginPath();ctx.arc(q[0],q[1],SEA_STYLE[s][1]+.6,0,7);ctx.fill()}
  ctx.globalAlpha=1}
// 依目前狀態啟停：只有在 key（開關、月份、尺寸、投影、顏色、動態設定）改變時才重新開始，draw() 可以放心常呼叫
function seaSync(visible){
  const cv=$('sea'),on=S.sea&&!!SEA&&visible&&!!mainProj;
  $('fig').classList.toggle('sea-on',S.sea&&visible);
  if(!on){seaStop();sea.key='';cv.hidden=true;if(sea.ctx)sea.ctx.clearRect(0,0,W,H);return}
  const color=css('--out'),reduced=seaReduced(),pr=mainProj.translate().concat(mainProj.scale()).map(v=>v.toFixed(2)).join();
  const key=[S.seaMon,W,H,pr,color,reduced].join('|');
  cv.hidden=false;if(key===sea.key)return;
  sea.key=key;seaStop();sea.proj=mainProj;sea.color=color;sea.frame=0;
  const dpr=Math.min(2,window.devicePixelRatio||1);cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr);
  sea.ctx=cv.getContext('2d');sea.ctx.setTransform(dpr,0,0,dpr,0,0);
  const f=seaField(),g=SEA.grid;sea.spawn=[];
  for(let j=0;j<g.ny;j++)for(let i=0;i<g.nx;i++){const k=j*g.nx+i;if(f.u[k]==null)continue;
    const c=[g.lon0+i*g.dx,g.lat0-j*g.dy],q=mainProj(c);if(q[0]>=0&&q[1]>=0&&q[0]<=W&&q[1]<=H)sea.spawn.push(c)}
  cv.dataset.anim=reduced?'static':'live';cv.dataset.month=S.seaMon;
  if(!sea.spawn.length)return;
  if(reduced){seaStatic();return}
  const n=Math.max(300,Math.min(2200,Math.round(W*H/450)));
  sea.parts=Array.from({length:n},()=>{const p={};seaSpawn(p);return p});
  sea.raf=requestAnimationFrame(seaFrame)}
const COMPASS_ZH=['北','東北','東','東南','南','西南','西','西北'],COMPASS_EN=['north','northeast','east','southeast','south','southwest','west','northwest'];
// 說明文字：SEA_VIEW 範圍內最快的格子（文字描述，顏色不是唯一的資訊）
function seaNote(){
  if(!SEA)return isEn()?'Loading ocean currents…':'載入海流資料…';
  const f=seaField(),g=SEA.grid,[w,s,e,n]=SEA_VIEW;let best=null;
  for(let j=0;j<g.ny;j++)for(let i=0;i<g.nx;i++){const k=j*g.nx+i,u=f.u[k];if(u==null)continue;
    const lon=g.lon0+i*g.dx,lat=g.lat0-j*g.dy;if(lon<w||lon>e||lat<s||lat>n)continue;
    const sp=Math.hypot(u,f.v[k]);if(!best||sp>best.sp)best={sp,lon,lat,u,v:f.v[k]}}
  const per=S.seaMon?(isEn()?`${MON_EN[S.seaMon]} mean`:`${S.seaMon} 月平均`):(isEn()?'Annual mean':'全年平均');
  if(!best)return per;
  const dir=Math.round(((Math.atan2(best.u,best.v)*180/Math.PI+360)%360)/45)%8,kn=(best.sp/51.44).toFixed(1);
  return isEn()?`${per}. Fastest on this map: ${Math.round(best.sp)} cm/s (about ${kn} knots) flowing ${COMPASS_EN[dir]}, at ${best.lon.toFixed(1)}°E ${best.lat.toFixed(1)}°N. The strong northward current east of Taiwan is the Kuroshio. Long, dark lines mean faster flow; blank sea has no data. This is a long-term climatological mean of surface currents, not conditions in any given year. Source: Central Weather Administration (C-A0090-001).`
    :`${per}。畫面中最快 ${Math.round(best.sp)} 公分/秒（約 ${kn} 節），往${COMPASS_ZH[dir]}流，位於東經 ${best.lon.toFixed(1)} 度、北緯 ${best.lat.toFixed(1)} 度。臺灣東方往北的強流是黑潮。線條越長、越深代表流速越快；空白海域沒有資料。這是表層海流的長期氣候平均，不是哪一年的實況。來源：交通部中央氣象署（C-A0090-001）。`}
function seaControls(){
  const sel=$('seaMon');
  sel.innerHTML=[0,...Array.from({length:12},(_,i)=>i+1)].map(m=>`<option value="${m}">${m?(isEn()?MON_EN[m]:`${m} 月`):(isEn()?'Annual':'全年')}</option>`).join('');
  sel.value=String(S.seaMon);
  const t=S.seaTimer?(isEn()?'Pause':'暫停'):(isEn()?'Play months':'逐月播放');$('seaPlay').textContent=t;$('seaPlay').setAttribute('aria-pressed',String(!!S.seaTimer))}
function seaPlayStop(){if(S.seaTimer){clearInterval(S.seaTimer);S.seaTimer=null}}

function layout(){
  const fig=$('fig');W=fig.clientWidth;H=fig.clientHeight;
  svg.attr('viewBox',`0 0 ${W} ${H}`);
  const main=feats.filter(f=>!'WZ'.includes(f.id));
  const pad=Math.max(16,W*.03);
  // 開啟海流時改以 SEA_VIEW 定範圍（同一張地圖往外擴，納入臺灣海峽與東岸外海）
  const fitTo=S.sea?{type:'MultiPoint',coordinates:[[SEA_VIEW[0],SEA_VIEW[1]],[SEA_VIEW[2],SEA_VIEW[3]]]}:{type:'FeatureCollection',features:main};
  const proj=d3.geoMercator().fitExtent([[pad+W*.12,pad],[W-pad,H-pad]],fitTo);
  mainProj=proj;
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
  gDefs.selectAll('clipPath#clipLand').data([0]).join('clipPath').attr('id','clipLand')
    .selectAll('path').data(feats.filter(f=>!'WZX'.includes(f.id)),f=>f.id).join('path').attr('d',f=>paths[f.id](f));
  gLand.selectAll('rect.inset').data(Object.entries(boxes)).join('rect').attr('class','inset')
    .attr('x',d=>d[1][0]).attr('y',d=>d[1][1]).attr('width',bw).attr('height',bh).attr('rx',6);
  const pick=id=>{S.sel=S.sel===id?null:id;S.town=null;draw()};
  const hideTip=hideTipUnlessTouch;
  // Tab 順序：本島由北到南，離島放最後
  const order=f=>(boxes[f.id]?1e4:0)+cent[f.id][1];
  gLand.selectAll('path.county').data(feats,f=>f.id).join('path').attr('class','county').attr('d',f=>paths[f.id](f))
    .attr('tabindex',0).attr('role','button').attr('aria-label',f=>cName(f.id))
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
    const[x,y]=lblPos(f),txt=cShort(f.id),w=isEn()?txt.length*7.2+6:txt.length*12+4,box=[x-w/2,y-12,x+w/2,y+2];
    const hit=placed.some(b=>box[0]<b[2]&&box[2]>b[0]&&box[1]<b[3]&&box[3]>b[1]);
    const narrowSkip=W<520&&!'AEBHDF'.includes(f.id);  // 窄螢幕只標六都
    show[f.id]=!hit&&!narrowSkip;if(show[f.id])placed.push(box)}
  gLbl.selectAll('text').data(feats,f=>f.id).join('text').attr('class','lbl').attr('text-anchor','middle')
    .attr('x',f=>lblPos(f)[0]).attr('y',f=>lblPos(f)[1]).text(f=>show[f.id]?cShort(f.id):'');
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
const tName=c=>isEn()?((S.townNamesEn&&S.townNamesEn[c])||(S.townNames&&S.townNames[c])||c):((S.townNames&&S.townNames[c])||c);
// 鄉鎮資料（towns-data.json）與邊界（towns.json）只在第一次下鑽時載入
function townSpec(){
  if(!TD)return null;
  if(S.mode==='tide'&&TD.tide&&Object.keys(TD.tide).length){const TT=TD.tide;return{
    val:c=>{const t=TT[c],d=dayOf(t),n=nightOf(t);return d!=null&&n?d/n-1:null},fv:pctFmt,
    hi:isEn()?'Largest daytime gain':'日間人口增幅最大',lo:isEn()?'Largest daytime drop':'日間人口減少最多',
    what:isEn()?`Shading: ${wkName().toLowerCase()} daytime vs. nighttime change`:`顏色為${wkName()}日間相對夜間的增減`,
    tip:c=>{const t=TT[c];return t?(isEn()?`${wkName()} night ${fmt(nightOf(t))}<br>${wkName()} day ${fmt(dayOf(t))}`:`${wkName()}夜間 ${fmt(nightOf(t))}<br>${wkName()}日間 ${fmt(dayOf(t))}`):''},
    note:(c,v)=>{const t=TT[c];return isEn()?`${wkName()} night ${fmt(nightOf(t))} · day ${fmt(dayOf(t))} (${pctFmt(v)})`:`${wkName()}夜間 ${fmt(nightOf(t))}・日間 ${fmt(dayOf(t))}（${pctFmt(v)}）`},
    detail:(c,cOut)=>rows(isEn()?`${wkName()} trips · by time of day`:`${wkName()}旅次・依時段`,(isEn()?['Morning','Midday','Afternoon','Evening']:['早晨','中午','午後','晚上']).map((n,i)=>[n,(tripsOf(TT[c])||[])[i]]),cOut)}}
  const MT=S.mode==='migration'&&TD.migration&&TD.migration[S.year];
  const hasNat=MT&&Object.values(MT).some(t=>t.length>3);
  const tcomp=(c,cOut)=>{const t=MT[c];return t&&t.length>3?comp(t[3],t[4],t[0]!=null&&t[1]!=null?t[0]-t[1]:null,t[2],true):''};
  if(MT&&S.view==='nat'&&hasNat){return{
    val:c=>{const t=MT[c];return t&&t[3]!=null&&t[4]!=null&&t[2]?(t[3]-t[4])/t[2]*1000:null},fv:permil,
    hi:isEn()?'Highest natural increase':'自然增加率最高',hiNeg:isEn()?'Smallest natural decline':'自然減少最少',lo:isEn()?'Largest natural decline':'自然減少最多',
    what:isEn()?`Shading: ${S.year} natural change per 1,000 (births − deaths)`:`顏色為 ${S.year} 年每千人自然增加（出生－死亡）`,
    tip:c=>{const t=MT[c];return t?(isEn()?`Births ${fmt(t[3])}<br>Deaths ${fmt(t[4])}<br>Pop. ${fmt(t[2])}`:`出生 ${fmt(t[3])}<br>死亡 ${fmt(t[4])}<br>人口 ${fmt(t[2])}`):''},
    note:(c,v)=>{const t=MT[c];return isEn()?`${S.year} · Births ${fmt(t[3])} · Deaths ${fmt(t[4])} · ${v==null?'—':permil(v)} per 1,000`:`${S.year} 年　出生 ${fmt(t[3])}・死亡 ${fmt(t[4])}・每千人 ${v==null?'—':permil(v)}`},
    detail:tcomp}}
  if(MT){return{
    val:c=>{const t=MT[c];return t&&t[0]!=null&&t[1]!=null&&t[2]?(t[0]-t[1])/t[2]*1000:null},fv:permil,
    hi:isEn()?'Highest net in-migration':'淨遷入率最高',lo:isEn()?'Highest net out-migration':'淨遷出率最高',
    what:isEn()?`Shading: ${S.year} net migration per 1,000 (incl. intra-county, international & initial reg.)`:`顏色為 ${S.year} 年每千人淨遷入（含跨縣市、縣市內跨鄉鎮、國外與初設戶籍）`,
    tip:c=>{const t=MT[c];return t?(isEn()?`In ${fmt(t[0])}<br>Out ${fmt(t[1])}<br>Pop. ${fmt(t[2])}`:`遷入 ${fmt(t[0])}<br>遷出 ${fmt(t[1])}<br>人口 ${fmt(t[2])}`):''},
    note:(c,v)=>{const t=MT[c];return isEn()?`${S.year} · In ${fmt(t[0])} · Out ${fmt(t[1])} · ${v==null?'—':permil(v)} per 1,000`:`${S.year} 年　遷入 ${fmt(t[0])}・遷出 ${fmt(t[1])}・每千人 ${v==null?'—':permil(v)}`},
    detail:hasNat?tcomp:()=>''}}
  return null}
const hasTowns=()=>S.mode==='tide'?!!D.tide.hasTowns:S.mode==='migration'&&(M().townYears||[]).includes(S.year);
async function enterTowns(cid){
  if(!townTopo||!TD){const btn=$('townBtn');if(btn){btn.disabled=true;btn.textContent=isEn()?'Loading townships…':'載入鄉鎮資料…'}
    [townTopo,TD]=await Promise.all([fetch('data/towns.json').then(r=>r.json()),fetch('data/towns-data.json').then(r=>r.json())])}
  S.townFeats=topojson.feature(townTopo,townTopo.objects.towns).features
    .filter(f=>f.properties.COUNTYID===cid).map(f=>(f.id=f.properties.TOWNCODE,f))
    .sort((a,b)=>d3.geoCentroid(b)[1]-d3.geoCentroid(a)[1]);  // Tab 順序：由北到南（只排一次，重畫時不移動節點以免失去焦點）
  S.townNames=Object.fromEntries(S.townFeats.map(f=>[f.id,f.properties.TOWNNAME]));
  S.townNamesEn=Object.fromEntries(S.townFeats.map(f=>[f.id,f.properties.TOWNENG||f.properties.TOWNNAME]));
  S.town=cid;S.townSel=null;$('tip').style.opacity=0;draw();$('townBack')&&$('townBack').focus()}
function exitTowns(){const c=S.town;S.town=null;S.townSel=null;S.townFeats=null;$('tip').style.opacity=0;draw();
  const p=[...document.querySelectorAll('path.county')].find(n=>n.__data__&&n.__data__.id===c);p&&p.focus()}
function townTip(e,code){const sp=townSpec();if(!sp)return;
  const el=$('tip');el.innerHTML=`<b>${esc(tName(code))}</b><br>`+sp.tip(code);const b=$('fig').getBoundingClientRect();
  el.style.left=Math.min(e.clientX-b.left+14,b.width-200)+'px';el.style.top=(e.clientY-b.top+14)+'px';el.style.opacity=1}
function drawTowns(sp,cIn,cOut,land){
  const fs=S.townFeats,pad=Math.max(20,W*.04);
  const tProj=d3.geoMercator().fitExtent([[pad,pad],[W-pad,H-pad]],{type:'FeatureCollection',features:fs}),gp=d3.geoPath(tProj);
  gDefs.selectAll('clipPath#clipTown').data([0]).join('clipPath').attr('id','clipTown')
    .selectAll('path').data(fs,f=>f.id).join('path').attr('d',gp);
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
  placeHill(gTownHill,'clipTown',tProj,S.hill&&!'WZX'.includes(S.town));
  const ranked=fs.map(f=>[tName(f.id),sp.val(f.id)]).filter(d=>d[1]!=null).sort((a,b)=>b[1]-a[1]);
  let side=`<button class="btn wide" id="townBack">${isEn()?'← Back to counties (Esc)':'← 返回縣市（Esc）'}</button>`;
  if(S.townSel){$('selName').textContent=`${cName(S.town)} ${tName(S.townSel)}`;
    $('selNote').textContent=sp.note(S.townSel,sp.val(S.townSel));side+=sp.detail(S.townSel,cOut)}
  else{$('selName').textContent=isEn()?`${cName(S.town)} · Townships`:`${cName(S.town)}・鄉鎮市區`;
    $('selNote').textContent=isEn()?`${fs.length} townships; ${sp.what}`:`${fs.length} 個鄉鎮市區；${sp.what}`;
    const sc=v=>v>=0?cIn:cOut,hi=sp.hiNeg&&ranked.length&&ranked[0][1]<0?sp.hiNeg:sp.hi;
    side+=rows(hi,ranked.slice(0,5),sc,sp.fv)+rows(sp.lo,ranked.slice(-5).reverse(),sc,sp.fv)}
  return side}

function draw(){
  const y=S.year,cIn=css('--in'),cOut=css('--out'),land=css('--land');
  const tsp=S.town&&S.townFeats?townSpec():null,inTowns=!!tsp;
  if(S.town&&!tsp){S.town=null;S.townSel=null;S.townFeats=null}  // 換到沒有鄉鎮資料的年份或模式
  for(const g of[gLand,gHill,gArc,gBub,gLbl])g.style('display',inTowns?'none':null);
  gTown.style('display',inTowns?null:'none');gTownHill.style('display',inTowns?null:'none');
  if(!inTowns){gTown.selectAll('*').remove();gTownHill.selectAll('*').remove()}
  placeHill(gHill,'clipLand',mainProj,S.hill&&!inTowns);
  $('hillBtn').setAttribute('aria-pressed',String(S.hill));
  $('seaBtn').setAttribute('aria-pressed',String(S.sea));$('seaBox').hidden=!S.sea;
  if(S.sea){$('seaMon').value=String(S.seaMon);$('seaNote').textContent=inTowns?(isEn()?'Ocean currents are hidden in the township view.':'鄉鎮市區畫面不顯示海流。'):seaNote()}
  seaSync(!inTowns);
  for(const el of[$('seg-k'),$('k-k')])el.style.display=inTowns?'none':'';
  $('weekBox').hidden=!hasWeekend();
  d3.selectAll('.county').classed('sel',f=>f.id===S.sel).attr('aria-pressed',f=>String(f.id===S.sel));
  $('selName').textContent=S.sel?cName(S.sel):(isEn()?'All Taiwan':'全台');
  let arcs=[],fill=()=>land,side='',legend='',bubbles=[];
  if(S.mode==='migration'){
    const{od,ins,outs}=flowsOf(y);const net=id=>(ins[id]||0)-(outs[id]||0);
    const P=M().pop&&M().pop[y],per=id=>P?net(id)/P[id]*1000:net(id);
    const C=CH(y),nat=natOn(),townBtn=()=>hasTowns()?`<button class="btn wide" id="townBtn">${isEn()?`Explore ${esc(cName(S.sel))} townships`:`看${esc(cName(S.sel))}的鄉鎮市區`}</button>`:'';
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
      legend=isEn()?`<span><i style="background:${cIn}"></i>Births exceed deaths</span><span><i style="background:${cOut}"></i>Deaths exceed births</span><span>Shading: natural change per 1,000</span>`:`<span><i style="background:${cIn}"></i>出生多於死亡</span><span><i style="background:${cOut}"></i>死亡多於出生</span><span>縣市顏色：每千人自然增加</span>`;
      const T=k=>sum(Object.fromEntries(Object.keys(names).map(id=>[id,C[id][k]])));
      if(S.sel){const id=S.sel,c=C[id],v=natv(id);
        $('selNote').textContent=isEn()?`${y} · Births ${fmt(c[0])} · Deaths ${fmt(c[1])} · Natural change ${v==null?'—':signed(v)}${natPer(id)!=null?` (${permil(natPer(id))} per 1,000)`:''}`:`${y} 年　出生 ${fmt(c[0])}・死亡 ${fmt(c[1])}・自然增加 ${v==null?'—':signed(v)}${natPer(id)!=null?`（每千人 ${permil(natPer(id))}）`:''}`;
        side=townBtn()+ccomp(id)}
      else{const b=T(0),d=T(1),so=T(2);
        $('selNote').textContent=isEn()?`${y} national births ${fmt(b)}, deaths ${fmt(d)} · natural change ${signed(b-d)}, net migration ${signed(so)}`:`${y} 年全國出生 ${fmt(b)}、死亡 ${fmt(d)}，自然增加 ${signed(b-d)}，社會增加 ${signed(so)}`;
        const ranked=Object.keys(names).map(id=>[cName(id),natPer(id)]).filter(d=>d[1]!=null).sort((a,b)=>b[1]-a[1]);
        const both=Object.keys(names).filter(id=>natv(id)>0&&C[id][2]>0).map(id=>cName(id));
        const sc=v=>v>=0?cIn:cOut,allNeg=ranked.length&&ranked[0][1]<0;
        const summary=isEn()?`${allNeg?`Deaths exceeded births in every county in ${y}. `:''}${both.length?`Positive in both natural change and net migration: ${esc(both.join(', '))}.`:`No county had both positive natural change and net migration in ${y}.`}`:`${allNeg?`${y} 年每個縣市都是死亡多於出生。`:''}${both.length?`自然增加與社會增加都是正的：${esc(both.join('、'))}。`:`${y} 年沒有縣市的自然增加與社會增加同時為正。`}`;
        side=rows(isEn()?(allNeg?'Smallest natural decline':'Highest natural increase'):(allNeg?'自然減少最少':'自然增加率最高'),ranked.slice(0,5),sc,permil)+
          rows(isEn()?'Largest natural decline':'自然減少最多',ranked.slice(-5).reverse(),sc,permil)+
          `<p class="note">${summary}</p>`+
          spark(y,cIn,M().births,isEn()?'Monthly national births':'每月全國出生數',isEn()?'births':'人')}}
    else{
    legend=isEn()?`<span><i style="background:${cIn}"></i>Inflow / Net gain</span><span><i style="background:${cOut}"></i>Outflow / Net loss</span><span>Shading: ${P?'net migration per 1,000':'net migrants'}</span>`:`<span><i style="background:${cIn}"></i>流入／淨流入</span><span><i style="background:${cOut}"></i>流出／淨流出</span><span>縣市顏色：${P?'每千人淨遷徙':'淨遷徙人數'}</span>`;
    if(S.sel){const id=S.sel;
      $('selNote').textContent=isEn()?`${y} · In ${fmt(ins[id])} · Out ${fmt(outs[id])} · Net ${net(id)>0?'+':''}${fmt(net(id))}${P?` (${per(id)>0?'+':''}${per(id).toFixed(1).replace('-','−')} per 1,000)`:''}`:`${y} 年　遷入 ${fmt(ins[id])}・遷出 ${fmt(outs[id])}・淨 ${net(id)>0?'+':''}${fmt(net(id))}${P?`（每千人 ${per(id)>0?'+':''}${per(id).toFixed(1).replace('-','−')}）`:''}`;
      const top=Object.entries(od).map(([o,r])=>[o,r[id]]).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]).slice(0,6);
      const dest=Object.entries(od[id]||{}).filter(x=>x[1]!=null).sort((a,b)=>b[1]-a[1]).slice(0,6);
      side=townBtn()+rows(isEn()?'Top origins':'主要來源縣市',top.map(([o,v])=>[cName(o),v]),cIn)+rows(isEn()?'Top destinations':'主要去向縣市',dest.map(([d,v])=>[cName(d),v]),cOut)+ccomp(id)}
    else{$('selNote').textContent=isEn()?`${y} inter-county moves: ${fmt(sum(ins))}`:`${y} 年跨縣市遷徙 ${fmt(sum(ins))} 人次`;
      const ranked=Object.keys(names).map(id=>[cName(id),net(id)]).sort((a,b)=>b[1]-a[1]);
      side=rows(isEn()?'Top net inflow':'淨流入最多',ranked.slice(0,5),cIn)+rows(isEn()?'Top net outflow':'淨流出最多',ranked.slice(-5).reverse().map(([n,v])=>[n,-v]),cOut)+spark(y,cIn)}}
    $('rule').textContent=isEn()?`Rules: cells under 10 after annual aggregation are suppressed; secondary suppression hides a second cell when only one is hidden in a county; max ${D.meta.maxArcs} flow arcs shown.`:'規則：按年加總後小於 10 的格子不公開；任一縣市只藏一格時再多藏一格；一次最多 '+D.meta.maxArcs+' 條流線。';
    if(inTowns){side=drawTowns(tsp,cIn,cOut,land);arcs=[]}
  }else if(S.mode==='immigration'){
    const F=I().counties[y],N=I().national[y],P=I().pop[y];const rate=id=>(F[id].total||0)/P[id]*1000;
    const mx=d3.max(Object.keys(names),rate);
    fill=id=>d3.interpolateRgb(land,cIn)(Math.sqrt(rate(id)/mx)*.85);
    const asOf=isEn()?(I().months[y]<12?`End of ${MON_EN[I().months[y]]} ${y}`:`End of ${y}`):(I().months[y]<12?`${y} 年 ${I().months[y]} 月底`:`${y} 年底`);
    legend=isEn()?`<span><i style="background:${cIn}"></i>Foreign residents per 1,000 registered pop. (darker = higher)</span>`:`<span><i style="background:${cIn}"></i>每千名戶籍人口的外來居留人數（越深越多）</span>`;
    const NT=(I().nationality||{})[y];
    const natRows=rows(isEn()?'National · by status (county breakdown withheld)':'全國・依身分別（不細分到縣市）',Object.entries(N.parts).map(([k,v])=>[trStatus(k),v]),cOut)+
      (NT?rows(isEn()?`National · foreign nationals by nationality (end of ${NT.year})`:`全國・外國人依國籍（${NT.year} 年底）`,NT.top.map(([k,v])=>[trNat(k),v]),cOut)+
        `<p class="note">${isEn()?`End of ${NT.year}: ${fmt(NT.total)} foreign nationals, including ${fmt(NT.migrant_workers)} migrant workers. Nationality is national-level only.`:`${NT.year} 年底外僑居留 ${fmt(NT.total)} 人，其中移工 ${fmt(NT.migrant_workers)} 人。國籍只提供全國數字。`}</p>`:'');
    if(S.sel){const r=F[S.sel];$('selNote').textContent=isEn()?`${asOf} · ${fmt(r.total)} residents · ${rate(S.sel).toFixed(1)} per 1,000`:`${asOf}　居留 ${fmt(r.total)} 人・每千人 ${rate(S.sel).toFixed(1)}`;
      side=natRows}
    else{$('selNote').textContent=isEn()?`${asOf}: ${fmt(N.total)} foreign residents`:`${asOf}外來人口居留 ${fmt(N.total)} 人`;
      side=rows(isEn()?'Highest per 1,000':'每千人最多',Object.keys(names).map(id=>[cName(id),rate(id)]).sort((a,b)=>b[1]-a[1]).slice(0,5),cIn,v=>v.toFixed(1))+
        natRows+spark(y,cIn,I().monthly,isEn()?'Month-end foreign residents':'每月底外來人口居留人數',isEn()?'residents':'人')}
    $('rule').textContent=isEn()?'Rules: county data shows totals only; status and nationality breakdowns are national totals only; overstay records are excluded.':'規則：移民資料最細到縣市，縣市只公開總數；身分別與國籍只給全國總量；逾期居留不上地圖。';
  }else{
    const T=D.tide.counties,k=S.tide,pct=(a,b)=>((a/b-1)*100).toFixed(1).replace('-','−');
    const when=D.tide.period?(isEn()?`${MON_EN[+D.tide.period.slice(5)]} ${D.tide.period.slice(0,4)}`:`${D.tide.period.slice(0,4)} 年 ${+D.tide.period.slice(5)} 月`):'';
    $('tideNote').textContent=when?(isEn()?`Period: ${when}, most frequent mobile-device locations on ${wkName().toLowerCase()}s. Nighttime: 19:00–07:00; daytime: 07:00–19:00.`:`資料時點：${when}，${wkName()}一個月內行動裝置最常出現的位置。夜間為 19 時至隔日 7 時，日間為 7 時至 19 時。`):'';// 圓的比例尺取平日、假日的最大值，切換時大小可直接比較
    const r=d3.scaleSqrt().domain([0,d3.max(Object.values(T),t=>Math.max(t.day||0,t.night||0,t.day_weekend||0,t.night_weekend||0))]).range([0,Math.min(W,H)*.075]);
    const kv=t=>k==='day'?dayOf(t):nightOf(t);
    bubbles=Object.keys(T).map(id=>({id,r:r(kv(T[id])||0),g:(dayOf(T[id])||0)/(nightOf(T[id])||1)}));
    legend=isEn()?`<span><i style="background:${cIn}"></i>More people by day</span><span><i style="background:${cOut}"></i>Fewer people by day</span>`:`<span><i style="background:${cIn}"></i>白天人變多</span><span><i style="background:${cOut}"></i>白天人變少</span>`;
    if(S.sel){const t=T[S.sel],n=nightOf(t),d=dayOf(t),wn=wkName();
      $('selNote').textContent=isEn()?`${wn} night ${fmt(n)} · day ${fmt(d)} (${d>=n?'+':''}${pct(d,n)}%)`+(t.registered?`; registered ${fmt(t.registered)} (${wn.toLowerCase()} night ${fmt(Math.abs(n-t.registered))} ${n>=t.registered?'above':'below'})`:''):`${wn}夜間 ${fmt(n)}・日間 ${fmt(d)}（${d>=n?'+':''}${pct(d,n)}%）`+(t.registered?`；戶籍 ${fmt(t.registered)}，${wn}夜間比戶籍${n>=t.registered?'多':'少'} ${fmt(Math.abs(n-t.registered))}`:'');
      side=(hasTowns()?`<button class="btn wide" id="townBtn">${isEn()?`Explore ${esc(cName(S.sel))} townships`:`看${esc(cName(S.sel))}的鄉鎮市區`}</button>`:'')+
        rows(isEn()?`${wkName()} trips · by time of day`:`${wkName()}旅次・依時段`,(isEn()?['Morning','Midday','Afternoon','Evening']:['早晨','中午','午後','晚上']).map((n,i)=>[n,(tripsOf(t)||[])[i]]),cOut)}
    else{$('selNote').textContent=isEn()?(k==='day'?'Daytime: population concentrates in urban cores':'Nighttime: population returns to residential areas'):(k==='day'?'白天：人往都市核心集中':'夜間：人回到住的地方');
      const g=Object.keys(T).map(id=>[cName(id),(dayOf(T[id])/nightOf(T[id])-1)*100]).sort((a,b)=>b[1]-a[1]);
      side=rows(isEn()?'Largest daytime gain':'日間人口增幅最大',g.slice(0,4),cIn,v=>'+'+v.toFixed(1)+'%')+rows(isEn()?'Largest daytime drop':'日間人口減少最多',g.slice(-4).reverse().map(([n,v])=>[n,-v]),cOut,v=>'−'+v.toFixed(1)+'%')}
    $('rule').textContent=isEn()?'Data type: telecom signaling population estimated from base stations, containing no personal data; supports township drill-down; released irregularly.':'資料型態：電信信令人口統計，以基地台訊號推估，不含個人資料；可下鑽到鄉鎮市區，不定期發布。';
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
    if(M().scope&&M().scope[y]==='municipal')parts.push(isEn()?'Flow arcs this year show only flows involving the six special municipalities (in/out registration only breaks down the six municipalities; full inter-county OD starts in 2024).':'這一年的流線只顯示與六都相關的流向（遷入遷出統計只拆到六都；完整縣市流向自 2024 年起）。');
    if(M().months[y]<12)parts.push(isEn()?`Partial year: ${M().months[y]} months of data only.`:`只有 ${M().months[y]} 個月的資料。`);
    const gap=(M().changeGaps||{})[y];if(gap)parts.push(isEn()?`Official birth/death data for ${gap.map(p=>MON_EN[+p.slice(5)]).join(', ')} is unavailable; natural vs. migration breakdown is omitted for this year.`:`${gap.map(p=>`${+p.slice(5)} 月`).join('、')}的出生、死亡資料官方查無，這一年不拆自然增加與社會增加。`);
    if(M().notes[y])parts.push(isEn()?(MIG_NOTES_EN[y]||M().notes[y]):M().notes[y]);note=parts.join(' ')||null}
  else if(S.mode==='immigration')note=trImmNote(y,I().notes[y])||null;
  $('yrNote').hidden=!note;$('yrNote').textContent=note||'';
  const sp=$('spark');if(sp)sp.onclick=e=>{const t=e.target.closest('rect');if(t&&yearsOf(S.mode).includes(+t.dataset.y)){S.yearOf[S.mode]=S.year=+t.dataset.y;$('slider').value=S.year;draw()}};
  for(const m of['migration','immigration','tide'])$('t-'+m).setAttribute('aria-selected',S.mode===m);
  writeHash()}

function rows(title,data,color,f=fmt){const mx=d3.max(data,d=>Math.abs(d[1]||0))||1,col=v=>typeof color==='function'?color(v):color;
  return`<div><p class="k">${esc(title)}</p><div class="rows">${data.map(([n,v])=>`<div class="row"><span>${esc(n)}</span><span class="bar" style="width:${v==null?2:Math.max(2,Math.abs(v)/mx*100)}%;background:${col(v)}"></span><span class="v">${esc(v==null?'<10':f(v))}</span></div>`).join('')}</div></div>`}

function tip(e,id){const t=$('tip'),y=S.year;let h=`<b>${esc(cName(id))}</b><br>`;
  if(natOn()){const c=CH(y)[id],P=M().pop&&M().pop[y],v=c[0]!=null&&c[1]!=null?c[0]-c[1]:null;
    h+=isEn()?`Births ${fmt(c[0])}<br>Deaths ${fmt(c[1])}<br>Natural change ${v==null?'—':signed(v)}${v!=null&&P?` (${permil(v/P[id]*1000)} per 1,000)`:''}`:`出生 ${fmt(c[0])}<br>死亡 ${fmt(c[1])}<br>自然增加 ${v==null?'—':signed(v)}${v!=null&&P?`（每千人 ${permil(v/P[id]*1000)}）`:''}`}
  else if(S.mode==='migration'){const{ins,outs}=flowsOf(y),n=(ins[id]||0)-(outs[id]||0),P=M().pop&&M().pop[y];
    h+=isEn()?`In ${fmt(ins[id])}<br>Out ${fmt(outs[id])}<br>Net ${n>0?'+':''}${fmt(n)}${P?` (${(n/P[id]*1000).toFixed(1).replace('-','−')} per 1,000)`:''}`:`遷入 ${fmt(ins[id])}<br>遷出 ${fmt(outs[id])}<br>淨 ${n>0?'+':''}${fmt(n)}${P?`（每千人 ${(n/P[id]*1000).toFixed(1).replace('-','−')}）`:''}`}
  else if(S.mode==='immigration'){const v=I().counties[y][id].total;
    h+=isEn()?`Foreign residents ${fmt(v)}<br>${v==null?'—':(v/I().pop[y][id]*1000).toFixed(1)} per 1,000`:`外來人口居留 ${fmt(v)}<br>每千人 ${v==null?'—':(v/I().pop[y][id]*1000).toFixed(1)}`}
  else{const x=D.tide.counties[id];
    h+=isEn()?`${wkName()} night ${fmt(nightOf(x))}<br>${wkName()} day ${fmt(dayOf(x))}`+(x.registered?`<br>Registered ${fmt(x.registered)}`:''):`${wkName()}夜間 ${fmt(nightOf(x))}<br>${wkName()}日間 ${fmt(dayOf(x))}`+(x.registered?`<br>戶籍 ${fmt(x.registered)}`:'')}
  t.innerHTML=h;const b=$('fig').getBoundingClientRect();
  t.style.left=Math.min(e.clientX-b.left+14,b.width-200)+'px';t.style.top=(e.clientY-b.top+14)+'px';t.style.opacity=1}

function setMode(m){stop();S.mode=m;S.sel=null;S.town=null;S.townSel=null;syncYears();draw()}

// ---- 網址記錄畫面狀態，可直接分享：#mode=tide&c=A&town=1&t=63000010&k=day&w=weekend&h=1&lang=en ----
const MODES=['migration','immigration','tide'];
function stateHash(){const p=new URLSearchParams();p.set('mode',S.mode);
  if(S.mode!=='tide')p.set('y',S.year);if(S.mode==='migration'&&S.view!=='mig')p.set('v',S.view);
  else if(S.mode==='tide'){if(S.tide!=='night')p.set('k',S.tide);if(S.week!=='work')p.set('w',S.week)}
  if(S.sel)p.set('c',S.sel);if(S.town)p.set('town','1');if(S.townSel)p.set('t',S.townSel);
  if(S.hill)p.set('h','1');if(S.sea){p.set('sea','1');if(S.seaMon)p.set('sm',S.seaMon)}if(isEn())p.set('lang','en');
  return'#'+p.toString()}
function writeHash(){if(!S.ready)return;const h=stateHash();if(location.hash!==h)history.replaceState(null,'',h)}
function readHash(){const h=decodeURIComponent(location.hash.slice(1));if(!h)return{};
  if(MODES.includes(h))return{mode:h};  // 舊網址 #tide
  return Object.fromEntries(new URLSearchParams(h))}
function syncTideButtons(){for(const k of['night','day'])$(k).setAttribute('aria-pressed',S.tide===k);
  for(const w of['work','weekend'])$(w).setAttribute('aria-pressed',S.week===w)}
function applyState(q){
  stop();seaPlayStop();S.lang=q.lang==='en'?'en':'zh';S.hill=q.h==='1';if(MODES.includes(q.mode))S.mode=q.mode;syncYears();
  S.sea=q.sea==='1';S.seaMon=/^([1-9]|1[0-2])$/.test(q.sm||'')?+q.sm:0;
  const ys=yearsOf(S.mode)||[];if(q.y&&ys.includes(+q.y)){S.year=S.yearOf[S.mode]=+q.y;$('slider').value=S.year}
  S.view=q.v==='nat'?'nat':'mig';if(['night','day'].includes(q.k))S.tide=q.k;if(['work','weekend'].includes(q.w))S.week=q.w;syncTideButtons();
  S.sel=names[q.c]?q.c:null;S.town=null;S.townSel=null;S.townFeats=null}
async function applyTowns(q){
  if(S.sel&&(q.town||q.t)&&hasTowns()){await enterTowns(S.sel);
    if(q.t&&S.townNames[q.t]){S.townSel=q.t;draw()}}}
window.addEventListener('hashchange',async()=>{if(location.hash===stateHash())return;
  const q=readHash();applyState(q);applyLang();if(S.hill)await ensureHill().catch(()=>{S.hill=false});
  if(S.sea)await ensureSea().catch(()=>{S.sea=false});
  layout();await applyTowns(q);writeHash()});
$('langBtn').onclick=()=>{S.lang=isEn()?'zh':'en';applyLang();layout()};
$('hillBtn').onclick=()=>{S.hill=!S.hill;if(S.hill)ensureHill().then(draw).catch(()=>{S.hill=false;draw()});else draw()};
// 海流開關會改變地圖範圍，所以要重新 layout；資料載入失敗時關閉並說明
const seaFail=()=>{S.sea=false;seaPlayStop();seaControls();layout();$('shareNote').textContent=isEn()?'Could not load ocean currents.':'海流資料載入失敗。'};
$('seaBtn').onclick=()=>{S.sea=!S.sea;if(!S.sea)seaPlayStop();seaControls();layout();
  if(S.sea)ensureSea().then(draw).catch(seaFail)};
$('seaMon').onchange=e=>{seaPlayStop();S.seaMon=+e.target.value;seaControls();draw()};
$('seaPlay').onclick=()=>{
  if(S.seaTimer){seaPlayStop();seaControls();return}
  S.seaTimer=setInterval(()=>{S.seaMon=S.seaMon%12+1;draw()},1800);
  S.seaMon=S.seaMon%12+1;seaControls();draw()};
// ---- 處理後資料 CSV 下載（直接由已套用隱私抑制的前端資料產生，不放寬任何粒度或門檻） ----
const csvCell=v=>{if(v==null)return'';const s=String(v);return/[",\r\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s};
const sup=v=>v==null?'<10':v;
const toCsv=(hdr,rs)=>'\uFEFF'+[hdr,...rs].map(r=>r.map(csvCell).join(',')).join('\r\n')+'\r\n';
function buildCsv(){
  const y=S.year,ids=D.counties.map(c=>c.id);
  if(S.mode==='migration'){
    if(S.town&&TD&&TD.migration&&TD.migration[y]){
      const MT=TD.migration[y],rs=[];
      for(const f of S.townFeats||[]){const t=MT[f.id];if(!t)continue;
        const[iv,ov,pv]=t,nv=iv!=null&&ov!=null?iv-ov:null;
        const npm=nv!=null&&pv?(nv/pv*1000).toFixed(2):(nv==null?'<10':'');
        const hasV=t.length>3,bv=hasV?t[3]:undefined,dv=hasV?t[4]:undefined;
        const natV=hasV?(bv!=null&&dv!=null?bv-dv:null):undefined;
        const natPm=hasV?(natV!=null&&pv?(natV/pv*1000).toFixed(2):(natV==null?'<10':'')):'';
        rs.push([y,S.town,names[S.town],f.id,S.townNames[f.id],S.townNamesEn[f.id]||'',sup(iv),sup(ov),sup(nv),pv,npm,hasV?sup(bv):'',hasV?sup(dv):'',hasV?sup(natV):'',natPm])}
      return{name:`ebbflow-migration-${y}-${S.town}-towns.csv`,csv:toCsv(['year','county_id','county_name','town_code','town_name','town_name_en','in_total','out_total','net_total','population','net_per_1000','births','deaths','natural_change','natural_per_1000'],rs)}}
    const{od,ins,outs}=flowsOf(y),scope=(M().scope||{})[y]||'',months=(M().months||{})[y]||'';
    if(S.sel){
      const rs=[];
      for(const o of Object.keys(od).sort())for(const d of Object.keys(od[o]).sort()){
        if(o!==S.sel&&d!==S.sel)continue;
        rs.push([y,o,names[o]||o,namesEn[o]||'',d,names[d]||d,namesEn[d]||'',sup(od[o][d]),scope,months])}
      return{name:`ebbflow-migration-${y}-${S.sel}-od.csv`,csv:toCsv(['year','origin_id','origin_name','origin_name_en','dest_id','dest_name','dest_name_en','count','scope','months'],rs)}}
    const P=M().pop&&M().pop[y],C=CH(y),rs=[];
    for(const id of ids){const iv=ins[id]||0,ov=outs[id]||0,nv=iv-ov,pv=P?P[id]:'';
      const npm=P?(nv/P[id]*1000).toFixed(2):'';
      const c=C&&C[id],bv=c?c[0]:undefined,dv=c?c[1]:undefined,sv=c?c[2]:undefined;
      const natV=c?(bv!=null&&dv!=null?bv-dv:null):undefined;
      const totV=c?(natV!=null&&sv!=null?natV+sv:null):undefined;
      rs.push([y,id,names[id],namesEn[id]||'',iv,ov,nv,pv,npm,c?sup(bv):'',c?sup(dv):'',c?sup(natV):'',c?sup(sv):'',c?sup(totV):'',scope,months])}
    return{name:`ebbflow-migration-${y}-counties.csv`,csv:toCsv(['year','county_id','county_name','county_name_en','in_migration','out_migration','net_migration','population','net_per_1000','births','deaths','natural_change','social_change','total_change','scope','months'],rs)}}
  if(S.mode==='immigration'){
    const F=I().counties[y],N=I().national[y],P=I().pop[y],mo=I().months[y],NT=(I().nationality||{})[y],rs=[];
    // 縣市層級嚴格只輸出總數；身分別與國籍只輸出全國總量（level=nation）
    for(const id of ids){const v=F[id].total,pv=P[id];
      rs.push([y,mo,'county',id,names[id],namesEn[id]||'', 'total',sup(v),pv,v!=null?(v/pv*1000).toFixed(2):'<10'])}
    const natPop=sum(P);
    rs.push([y,mo,'nation','TW','全國','Taiwan (National)','total',sup(N.total),natPop,N.total!=null&&natPop?(N.total/natPop*1000).toFixed(2):'']);
    for(const[k,v]of Object.entries(N.parts))rs.push([y,mo,'nation','TW','全國','Taiwan (National)','status:'+k,sup(v),'','']);
    if(NT){
      for(const[k,v]of NT.top)rs.push([y,mo,'nation','TW','全國','Taiwan (National)',`nationality(${NT.year}):${k}`,sup(v),'','']);
      rs.push([y,mo,'nation','TW','全國','Taiwan (National)',`migrant_workers(${NT.year})`,sup(NT.migrant_workers),'',''])}
    return{name:`ebbflow-immigration-${y}.csv`,csv:toCsv(['year','as_of_month','level','id','name','name_en','category','value','registered_population','per_1000'],rs)}}
  const period=D.tide.period||'demo',dt=S.week;
  if(S.town&&TD&&TD.tide){
    const rs=[];
    for(const f of S.townFeats||[]){const t=TD.tide[f.id];if(!t)continue;
      const n=nightOf(t),d=dayOf(t),pct=d!=null&&n?((d/n-1)*100).toFixed(2):(d==null||n==null?'<10':''),tr=tripsOf(t)||[];
      rs.push([period,dt,S.town,names[S.town],f.id,S.townNames[f.id],S.townNamesEn[f.id]||'',sup(n),sup(d),pct,sup(tr[0]),sup(tr[1]),sup(tr[2]),sup(tr[3])])}
    return{name:`ebbflow-tide-${period}-${dt}-${S.town}-towns.csv`,csv:toCsv(['period','day_type','county_id','county_name','town_code','town_name','town_name_en','night_stay','day_activity','day_vs_night_pct','trips_morning','trips_midday','trips_afternoon','trips_evening'],rs)}}
  const T=D.tide.counties,rs=[];
  for(const id of ids){const t=T[id];if(!t)continue;
    const n=nightOf(t),d=dayOf(t),pct=d!=null&&n?((d/n-1)*100).toFixed(2):(d==null||n==null?'<10':''),tr=tripsOf(t)||[];
    rs.push([period,dt,id,names[id],namesEn[id]||'',sup(n),sup(d),pct,t.registered!=null?t.registered:'',sup(tr[0]),sup(tr[1]),sup(tr[2]),sup(tr[3])])}
  return{name:`ebbflow-tide-${period}-${dt}-counties.csv`,csv:toCsv(['period','day_type','county_id','county_name','county_name_en','night_stay','day_activity','day_vs_night_pct','registered_population','trips_morning','trips_midday','trips_afternoon','trips_evening'],rs)}}

$('share').onclick=async()=>{writeHash();
  try{await navigator.clipboard.writeText(location.href);$('shareNote').textContent=isEn()?'Link copied':'已複製連結'}
  catch(e){$('shareNote').textContent=(isEn()?'Copy from address bar: ':'請從網址列複製：')+location.href}
  setTimeout(()=>$('shareNote').textContent='',4000)};
$('csvBtn').onclick=()=>{if(!D)return;const{name,csv}=buildCsv();
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  $('shareNote').textContent=isEn()?`Downloaded ${name}`:`已下載 ${name}`;
  setTimeout(()=>$('shareNote').textContent='',4000)};
function stop(){if(S.timer){clearInterval(S.timer);S.timer=null;const t=isEn()?'Play':'播放';$('play').textContent=t;$('play').setAttribute('aria-label',t)}}
for(const m of['migration','immigration','tide'])$('t-'+m).onclick=()=>setMode(m);
$('slider').oninput=e=>{S.year=S.yearOf[S.mode]=+e.target.value;draw()};
$('play').onclick=()=>{if(S.timer){stop();return}
  const ys=yearsOf(S.mode),last=ys[ys.length-1],t=isEn()?'Pause':'暫停';$('play').textContent=t;$('play').setAttribute('aria-label',t);if(S.year>=last)S.year=ys[0]-1;
  S.timer=setInterval(()=>{S.year=S.yearOf[S.mode]=S.year+1;$('slider').value=S.year;draw();if(S.year>=last)stop()},1100)};
for(const k of['night','day'])$(k).onclick=()=>{S.tide=k;syncTideButtons();draw()};
for(const w of['work','weekend'])$(w).onclick=()=>{S.week=w;syncTideButtons();draw()};
for(const v of['mig','nat'])$('v-'+v).onclick=()=>{S.view=v;draw()};

snapshotZh();
Promise.all([fetch('data/flows.json').then(r=>r.json()),fetch('data/counties.json').then(r=>r.json())]).then(([data,topo])=>{
  D=data;
  for(const c of D.counties){names[c.id]=c.name;pops[c.id]=c.pop}
  feats=topojson.feature(topo,topo.objects.counties).features.map(f=>{f.id=f.properties.COUNTYID;if(f.properties.COUNTYENG)namesEn[f.id]=f.properties.COUNTYENG;return f});
  svg=d3.select('#map');gDefs=svg.append('defs');gLand=svg.append('g');gHill=svg.append('g');gArc=svg.append('g');gBub=svg.append('g');gLbl=svg.append('g');gTown=svg.append('g');gTownHill=svg.append('g');
  $('load').remove();
  const q=readHash();applyState(q);applyLang();layout();
  document.querySelector('.main').classList.remove('loading');
  // 網址指定鄉鎮或山影底圖時先載入對應檔案；之後才寫回網址，以免覆蓋分享來的網址
  Promise.all([S.hill?ensureHill().then(draw).catch(()=>{S.hill=false;draw()}):null,
    S.sea?ensureSea().then(draw).catch(seaFail):null,applyTowns(q).catch(()=>{})])
    .finally(()=>{S.ready=true;writeHash()});
  // ResizeObserver 一開始會立刻回呼一次；尺寸沒變就不重畫，避免首次載入畫兩次
  let lastSize=W+'x'+H;
  const ro=new ResizeObserver(()=>{const f=$('fig'),s=f.clientWidth+'x'+f.clientHeight;if(s!==lastSize){lastSize=s;layout()}});ro.observe($('fig'));
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change',draw);
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change',draw);
  new MutationObserver(draw).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
}).catch(err=>{$('load').textContent=(isEn()?'Failed to load data: ':'資料載入失敗：')+err.message});
}
