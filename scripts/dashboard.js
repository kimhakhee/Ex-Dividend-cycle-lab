(function(){
'use strict';
const db=window.DB_DATA, R=window.CycleResearch, $=id=>document.getElementById(id);
if(!db||!R){$('main').innerHTML='<p class="error">연구 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.</p>';return;}
const stockList=R.STOCKS, all=new Map(stockList.map(s=>[s.code,R.cyclesFor(db,s.code)]));
const state={code:stockList[0].code, mode:'return', range:0, longRange:0, enabled:new Set(), cycleChart:null,longChart:null};
const fmt=v=>v==null||!Number.isFinite(v)?'—':Math.round(v).toLocaleString('ko-KR');
const money=v=>v==null||!Number.isFinite(v)?'—':fmt(v)+'원';
const signed=v=>v==null||!Number.isFinite(v)?'—':`${v>0?'+':''}${v.toFixed(1)}%`;
const esc=s=>String(s??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const color=(v)=>v>0?'up':v<0?'down':'';
const narrow=()=>typeof window.matchMedia==='function'&&window.matchMedia('(max-width:760px)').matches;
const palette=i=>`hsl(${(218+i*137.508)%360} 66% 42%)`;
const latest=()=>db.prices[state.code]?.at(-1)?.[0]||db.meta.latestTradingDate;
function cutoff(years){if(!years)return '';const d=new Date(latest()+'T00:00:00Z');d.setUTCFullYear(d.getUTCFullYear()-years);return d.toISOString().slice(0,10);}
function since(rows, years, dateOf){
 const start=cutoff(years);
 return rows.filter(row=>dateOf(row)>=start);
}
const visible=()=>since(all.get(state.code),state.range,c=>c.date);
const plotted=()=>visible().filter(c=>c.valid&&c.points.length);
function reset(){state.enabled=new Set(plotted().map(c=>c.date));}
function metric(label,value,css=''){return `<div class="metric"><div class="muted">${label}</div><b class="${css}">${value}</b></div>`;}
function stockCards(){
 $('stocks').innerHTML=stockList.map(s=>{const last=db.prices[s.code]?.at(-1);return `<button type="button" class="stock" aria-pressed="${state.code===s.code}" data-code="${s.code}"><div class="name">${s.name}</div><div class="price">${money(last?.[4])}</div><div class="muted ${color(last?.[6])}">${signed(last?.[6])}</div><div class="date">${esc(last?.[0])}</div></button>`;}).join('');
 $('stocks').querySelectorAll('button').forEach(b=>b.onclick=()=>{state.code=b.dataset.code;reset();render();});
}
function chips(){
 const items=plotted();$('chips').innerHTML=items.map((c,i)=>`<button type="button" class="chip" data-date="${c.date}" aria-pressed="${state.enabled.has(c.date)}"><span class="swatch" style="background:${palette(i)}"></span>${c.date}${c.complete?'':' · 진행'}</button>`).join('');
 $('chips').querySelectorAll('button').forEach(b=>b.onclick=()=>{const d=b.dataset.date;state.enabled.has(d)?state.enabled.delete(d):state.enabled.add(d);chips();drawCycles();});
 $('toggleCycles').textContent=items.every(c=>state.enabled.has(c.date))?'전체 해제':'전체 선택';
}
const dayLabel=v=>v===0?'D0':`D${v>0?'+':''}${v}`;
const markers={id:'exDateLine',afterDraw(chart){const x=chart.scales.x.getPixelForValue(0),a=chart.chartArea;if(!a||x<a.left||x>a.right)return;const ctx=chart.ctx;ctx.save();ctx.strokeStyle='#b91c1c';ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(x,a.top);ctx.lineTo(x,a.bottom);ctx.stroke();ctx.restore();}};
function unavailable(id){const canvas=$(id);canvas.style.display='none';canvas.nextElementSibling.style.display='block';}
function drawCycles(){
 if(!window.Chart){unavailable('cycleChart');return;} if(state.cycleChart)state.cycleChart.destroy();
 const selected=plotted().map((c,i)=>({c,i})).filter(({c})=>state.enabled.has(c.date));const yRet=state.mode==='return';
 const max=Math.max(0,...selected.map(({c})=>c.points.at(-1).day));
 state.cycleChart=new Chart($('cycleChart'),{type:'line',plugins:[markers],data:{datasets:selected.map(({c,i})=>({label:c.date,data:c.points.map(p=>({x:p.day,y:yRet?p.ret:p.close,date:p.date,close:p.close})),borderColor:palette(i),backgroundColor:palette(i),pointRadius:0,pointHoverRadius:4,borderWidth:1.8,tension:0,spanGaps:false}))},options:{animation:false,responsive:true,maintainAspectRatio:false,interaction:{mode:'nearest',axis:'x',intersect:false},plugins:{legend:{display:false},tooltip:{callbacks:{title:items=>dayLabel(items[0].parsed.x),label:item=>`${item.dataset.label}: ${yRet?signed(item.parsed.y):money(item.parsed.y)} · ${item.raw.date}`}}},scales:{x:{type:'linear',min:-20,max,grid:{display:false},ticks:{maxTicksLimit:narrow()?6:10,callback:dayLabel,maxRotation:0}},y:{ticks:{callback:v=>yRet?`${v}%`:money(v)},grid:{color:'#e8eef5'}}}}});
}
function drawLong(){if(!window.Chart){unavailable('longChart');return;}if(state.longChart)state.longChart.destroy();const rows=since(db.prices[state.code],state.longRange,r=>r[0]);
 $('longInfo').textContent=rows.length?`${rows[0][0]} ~ ${rows.at(-1)[0]} · ${fmt(rows.length)}거래일 · 일별 종가`:'자료 없음';
 state.longChart=new Chart($('longChart'),{type:'line',data:{labels:rows.map(r=>r[0]),datasets:[{data:rows.map(r=>r[4]),borderColor:'#1e40af',borderWidth:1.5,pointRadius:rows.length===1?3:0,pointHoverRadius:3,tension:0}]},options:{animation:false,responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false},plugins:{legend:{display:false},tooltip:{callbacks:{label:i=>money(i.parsed.y)}}},scales:{x:{ticks:{maxTicksLimit:narrow()?5:7,maxRotation:0},grid:{display:false}},y:{ticks:{callback:money},grid:{color:'#e8eef5'}}}}});
}
function signals(){const c=all.get(state.code).filter(c=>c.valid).at(-1);if(!c){$('signalPeriod').textContent='배당 이력·주가 자료 확인 중';$('signals').innerHTML=metric('평균 매수가 (5일)','—');return;}
 $('signalPeriod').textContent=`${c.date} ~ ${c.nextDate||latest()}${c.complete?' · 완결':c.nextDate?' · 다음 배당락일 예정/미확인':' · 최신 거래일까지'}`;
 const status=c.exit?'목표 도달':c.entry?.complete?'매수 완료':c.entry?`매수 ${c.entry.count}/5회`:'자료 대기';
 $('signals').innerHTML=metric(c.entry&&!c.entry.complete?'잠정 평균 매수가':'평균 매수가 (5일)',money(c.entry?.price))+metric('배당락 후 최고 종가',money(c.cycleHighestClose))+metric('매도 목표 (+30%)',c.entry?.complete?money(R.ceilTick(c.entry.price*1.3,latest())):'—')+metric('연구 상태',status,c.exit?'up':'');
}
function table(){
 const items=visible();const stat=R.summarize(items);
 const dayLabel=n=>Number.isFinite(n)?(n===0?'D0':`D+${n}`):'—';
 const avgDays=n=>Number.isFinite(n)?`${n.toFixed(1)}거래일`:'—';$('summaryScope').textContent=`${items[0]?.date?.slice(0,4)||'—'}년부터 · 완결 ${stat.completed}회 기준`;
 $('metrics').innerHTML=metric('완결 사이클',`${stat.completed}회`)+metric('5일 매수 완료',`${stat.entries}회`)+metric('+30% 도달',`${stat.hits}회 (${signed(stat.hitRate).replace(/^\+/,'')})`)+metric('평균 가정 수익률',signed(stat.avgReturn),color(stat.avgReturn))+metric(`+30% 평균 도달 (${stat.hits}회)`,avgDays(stat.avgHitDay))+metric(`최고 종가 평균 도달 (${stat.peakCount}회)`,avgDays(stat.avgPeakDay));
 // Both layouts use the identical result model. Mobile reveals full details on demand.
 const rows=items.slice().reverse().map(c=>({c,d:c.events[0],detail:c.events.map(e=>e.confirmStatus||'미확인').join(' / '),sumDps:c.events.every(e=>e.dps!=null)?c.events.reduce((sum,e)=>sum+e.dps,0):null,status:!c.valid||!c.entry?'원자료 대기':!c.entry.complete?(c.complete?'매수 미완료':`매수 ${c.entry.count}/5회`):c.complete?'완결':c.nextDate&&c.nextDate<=latest()?'경계 원자료 미확인':'진행'}));
 const sellTx=c=>c.exit?`${money(c.exit.price)}<br><span class="small muted">${dayLabel(c.exit.day)} · ${esc(c.exit.date)}</span>`:!c.valid||!c.entry?'—':!c.entry.complete?'매수 미완료':c.complete?'미도달':'미도달 · 진행';
 const peakTx=c=>Number.isFinite(c.peakDay)?`${money(c.cycleHighestClose)}<br><span class="small muted">${dayLabel(c.peakDay)} · ${esc(c.peakDate)}${c.complete?'':' · 잠정'}</span>`:'—';
 const buyTx=o=>o?`${money(o.price)}${o.complete?'':' · 잠정'}<br><span class="small muted">${esc(o.date)} ~ ${esc(o.endDate)} · ${o.count}/5회</span>`:'—';
 const max=(v,r)=>v==null?'—':`${money(v)} <span class="cycle-rate ${color(r)}">(${signed(r)})</span>`;
 const outcome=c=>`${signed(c.outcome)}${!c.complete&&c.outcome!=null?' · 잠정':''}`;
 const tag=(c,status)=>`<span class="tag ${c.complete?'':'live'}">${status}</span>`;
 $('cyclesTable').innerHTML=rows.map(({c,d,detail,sumDps,status})=>`<tr><td><b>${esc(c.date)}</b></td><td>${esc(c.nextDate||'미정')} ${tag(c,status)}</td><td>${money(sumDps)}</td><td>${buyTx(c.entry)}</td><td>${max(c.high,c.highReturn)}</td><td>${max(c.highestClose,c.closeReturn)}</td><td>${peakTx(c)}</td><td>${sellTx(c)}</td><td class="${color(c.outcome)}">${outcome(c)}</td><td title="${esc(d?.note)}">${esc(detail)}</td></tr>`).join('')||'<tr><td colspan="10">선택 기간에 확인된 배당 이력이 없습니다.</td></tr>';
 const field=(label,value,wide=false)=>`<div class="cycle-field${wide?' wide':''}"><dt>${label}</dt><dd>${value}</dd></div>`;
 $('mobileCycles').innerHTML=rows.map(({c,d,detail,sumDps,status},i)=>`<details class="mobile-cycle"${i===0?' open':''}><summary><div><span class="cycle-card-date">${esc(c.date)}</span><span class="cycle-card-status tag ${c.complete?'':'live'}">${status}</span></div><div class="cycle-card-result ${color(c.outcome)}">${signed(c.outcome)}<small>${!c.complete&&c.outcome!=null?'잠정 수익률':'가정 수익률'}</small></div></summary><dl class="cycle-fields">${field('다음 배당락',esc(c.nextDate||'미정'))}${field('주당 배당금',money(sumDps))}${field('평균 매수가 / 매수 기간',buyTx(c.entry),true)}${field('+30% 매도 / 도달 시점',sellTx(c))}${field('배당락 후 최고 종가 / 시점',peakTx(c))}${field('최고 고가 / 상승률',max(c.high,c.highReturn))}${field('매수 완료 후 최고 종가',max(c.highestClose,c.closeReturn))}${field('배당자료 상태',esc(detail),true)}</dl>${d?.note?`<p class="cycle-card-note">${esc(d.note)}</p>`:''}</details>`).join('')||'<p class="muted">선택 기간의 배당 이력이 없습니다.</p>';
}
function render(){stockCards();chips();drawCycles();signals();table();drawLong();const name=stockList.find(s=>s.code===state.code).name;$('cycleHeading').textContent=`${name} 배당락 사이클 비교`;$('signalHeading').textContent=`${name} 현재 사이클`;}
$('subtitle').textContent=`${db.meta.priceDateRange} · 종목별 수집 기간 상이`;$('asOf').textContent=`최신 확보 거래일 ${db.meta.latestTradingDate}`;$('sourceDates').textContent=`원자료 ${fmt(db.meta.totalPriceRows)}행 · 배당이력 ${db.dividends.length}건 · 자료 확인 ${db.meta.checkedAt}`;$('footerInfo').textContent='시세 원자료 자동 동기화';$('apiLink').href=db.meta.sourceUrl;$('sheetLink').href=db.meta.sheetUrl;
$('range').onchange=e=>{state.range=Number(e.target.value);reset();chips();drawCycles();table();};$('longRange').onchange=e=>{state.longRange=Number(e.target.value);drawLong();};$('toggleCycles').onclick=()=>{const items=plotted();if(items.every(c=>state.enabled.has(c.date)))state.enabled.clear();else reset();chips();drawCycles();};for(const [id,mode] of [['returnMode','return'],['priceMode','price']])$(id).onclick=()=>{state.mode=mode;$('returnMode').setAttribute('aria-pressed',mode==='return');$('priceMode').setAttribute('aria-pressed',mode==='price');drawCycles();};reset();render();
})();
