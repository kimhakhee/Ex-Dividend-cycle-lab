/* Computed from current daily prices and dividend dates; do not confuse with executed trades. */
(function () {
  'use strict';
  function recomputeResearch(db) {
  if (!db || !db.prices || !db.dividends) return;
  const codes=["000810","016360","029780","024110"];
  const median=xs=>{const s=xs.filter(Number.isFinite).sort((a,b)=>a-b);return s.length?(s.length%2?s[(s.length-1)/2]:(s[s.length/2-1]+s[s.length/2])/2):0};
  const mean=xs=>xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:0;
  const round=(x,n=2)=>Number(x.toFixed(n));
  const cycles=[], names={};
  for (const code of codes) {
    const arr=db.prices[code]||[];
    if (!arr.length)continue;
    const dateIndex=new Map(arr.map((r,i)=>[r[0],i]));
    const dividends=db.dividends.filter(d=>d.code===code&&d.exDivDate).sort((a,b)=>a.exDivDate.localeCompare(b.exDivDate));
    const exdates=[...new Set(dividends.map(d=>d.exDivDate))].sort();
    names[code]=dividends[0]?.name||db.statusRows.find(s=>s.code===code)?.name||code;
    for(let n=0;n<exdates.length;n++){
      const start=dateIndex.get(exdates[n]), next=n+1<exdates.length?dateIndex.get(exdates[n+1]):undefined;
      if(start===undefined)continue; // Do not silently substitute a different ex-dividend trading day.
      const complete=next!==undefined&&next>start;
      const end=complete?next-1:arr.length-1;
      const first60=Math.min(end,start+59);
      let low=Infinity,closeLow=Infinity;
      const observations=[];
      for(let i=start;i<=first60;i++){
        low=Math.min(low,Number(arr[i][3]));
        closeLow=Math.min(closeLow,Number(arr[i][4]));
        observations.push({i,day:i-start+1,low,closeLow,close:Number(arr[i][4])});
      }
      cycles.push({code,start,end,arr,exDivDate:exdates[n],complete,has60:end-start+1>=60,observations});
    }
  }
  const signal=(cy,basis,pct)=>{
    const k=basis==="일중 저가"?"low":"closeLow";
    const p=cy.observations.find(v=>v.close>=v[k]*(1+pct/100));
    return p||null;
  };
  const simulate=(cy,basis,pct)=>{
    const s=signal(cy,basis,pct);
    if(!s||s.i+1>cy.end)return {entry:false,ret:0,hit:false,signalDay:null,hold:0,drawdown:0,afterLow:false};
    const idx=s.i+1, price=Number(cy.arr[idx][1]);
    if(!(price>0))return {entry:false,ret:0,hit:false,signalDay:null,hold:0,drawdown:0,afterLow:false};
    let exit=cy.end,hit=false;
    for(let i=idx;i<=cy.end;i++){if(Number(cy.arr[i][2])>=price*1.3){hit=true;exit=i;break;}}
    let lowest=Infinity;
    for(let i=idx;i<=exit;i++)lowest=Math.min(lowest,Number(cy.arr[i][3]));
    const ret=hit?30:(Number(cy.arr[cy.end][4])/price-1)*100;
    // Intraday ordering on a target-hit day is unknown; drawdown is an observational bound.
    return {entry:true,ret,hit,signalDay:s.day,hold:exit-idx+1,
      drawdown:(lowest/price-1)*100,afterLow:lowest<s.low};
  };
  const bases=["일중 저가","최저 종가"];
  const patterns=[];
  for(const code of codes){
    const group=cycles.filter(c=>c.code===code);
    const ready=group.filter(c=>c.has60), done=group.filter(c=>c.complete);
    const sigLow=ready.map(c=>signal(c,bases[0],3)?.day).filter(Number.isFinite);
    const sigClose=ready.map(c=>signal(c,bases[1],3)?.day).filter(Number.isFinite);
    const simL=done.map(c=>simulate(c,bases[0],3));
    const simC=done.map(c=>simulate(c,bases[1],3));
    const highHit=(c,s,basis,field)=>{
      if(!s)return false;
      const entry=s.i+1;
      if(entry>c.end)return false;
      const price=Number(c.arr[entry][1]);
      const col=field==="high"?2:4;
      return c.arr.slice(entry,c.end+1).some(r=>Number(r[col])>=price*1.3);
    };
    patterns.push({name:names[code]||code,cases60:ready.length,
      medianIntradayDay:round(median(sigLow),1),medianCloseDay:round(median(sigClose),1),
      completedCases:done.length,beforeLowCount:done.filter((c,i)=>simL[i].afterLow).length,
      intraday30High:simL.filter(s=>s.hit).length,
      intraday30Close:done.filter(c=>highHit(c,signal(c,bases[0],3),bases[0],"close")).length,
      close30High:simC.filter(s=>s.hit).length
    });
  }
  patterns.push({
    name:"합계",cases60:patterns.reduce((s,x)=>s+x.cases60,0),
    medianIntradayDay:round(median(cycles.filter(c=>c.has60).map(c=>signal(c,bases[0],3)?.day).filter(Number.isFinite)),1),
    medianCloseDay:round(median(cycles.filter(c=>c.has60).map(c=>signal(c,bases[1],3)?.day).filter(Number.isFinite)),1),
    completedCases:patterns.reduce((s,x)=>s+x.completedCases,0),
    beforeLowCount:patterns.reduce((s,x)=>s+x.beforeLowCount,0),
    intraday30High:patterns.reduce((s,x)=>s+x.intraday30High,0),
    intraday30Close:patterns.reduce((s,x)=>s+x.intraday30Close,0),
    close30High:patterns.reduce((s,x)=>s+x.close30High,0)
  });
  const abcdSummary=[],abcdByStock=[];
  const stats=(subset,basis,strategy,pct,withName)=>{
    const entries=subset.map(c=>simulate(c,basis,pct)), active=entries.filter(e=>e.entry);
    const hits=entries.filter(e=>e.hit).length;
    const st={lowBasis:basis,strategy,reboundPct:pct,cycles:subset.length,entries:active.length,hit30:hits,
      hitRate:subset.length?round(hits/subset.length*100,1):0,
      positiveCount:entries.filter(e=>e.entry&&e.ret>0).length,
      avgReturnAll:round(mean(entries.map(e=>e.ret))),
      avgReturnEntered:round(mean(active.map(e=>e.ret))),
      medianSignalDay:round(median(active.map(e=>e.signalDay)),1),
      avgHoldDays:round(mean(active.map(e=>e.hold)),1),
      avgDrawdown:round(mean(active.map(e=>e.drawdown))),
      worstDrawdown:round(active.length?Math.min(...active.map(e=>e.drawdown)):0),
      lossCount:active.filter(e=>e.ret<0).length,
      newLowAfterSignal:active.filter(e=>e.afterLow).length,
      minExitReturn:round(active.length?Math.min(...active.map(e=>e.ret)):0)
    };
    if(withName)st.name=withName;
    return st;
  };
  for(const basis of bases){
    for(const [strategy,pct] of [["A",3],["B",5],["C",7],["D",10]]){
      const done=cycles.filter(c=>c.complete);
      abcdSummary.push(stats(done,basis,strategy,pct));
      for(const code of codes)abcdByStock.push(stats(done.filter(c=>c.code===code),basis,strategy,pct,names[code]||code));
    }
  }
  const done=cycles.filter(c=>c.complete);
  const years=done.map(c=>c.exDivDate.slice(0,4)).sort();
  db.patternSummary=patterns;
  db.abcdSummary=abcdSummary;
  db.abcdByStock=abcdByStock;
  db.meta.analysisRange=years.length?`${years[0]}~${years[years.length-1]}`:"미완결";
  db.meta.completedCycles=done.length;
  db.meta.analysisMethod="배당락 후 누적 저점 대비 종가 반등 +3·5·7·10%, 다음 거래일 시가 진입, +30% 고가 도달 가정 또는 다음 배당락 전일 종가 청산. 수수료·세금·배당 제외한 잠정 가정 분석이며 실제 체결 결과가 아닙니다.";
}
  if (window.DB_DATA) recomputeResearch(window.DB_DATA);
})();
