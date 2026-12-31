/* Pure research calculations. Chart windows may overlap; trade windows never do. */
(function(root){
  'use strict';
  const STOCKS = [{code:'000810',name:'삼성화재'},{code:'138040',name:'메리츠금융지주'},{code:'039490',name:'키움증권'}];
  const PRE = 20, BUY_DAYS = 5;
  const tick = (price,date) => {
    const old = date < '2023-01-25';
    const bands = old ? [[1000,1],[5000,5],[10000,10],[50000,50],[100000,100],[500000,500]] : [[2000,1],[5000,5],[20000,10],[50000,50],[200000,100],[500000,500]];
    return bands.find(([limit])=>price<limit)?.[1] || 1000;
  };
  const ceilTick = (raw,date) => { const t = tick(raw,date); return Math.ceil((raw-1e-7)/t)*t; };
  const pct = (value,base) => base>0 ? (value/base-1)*100 : null;
  const findLastBefore = (arr,date) => { let end=-1; for(let i=0;i<arr.length && arr[i][0]<date;i++)end=i; return end; };
  function cyclesFor(db,code){
    const arr=db.prices[code]||[];
    const ids=new Map(arr.map((r,i)=>[r[0],i]));
    const byDate=new Map();
    for(const d of db.dividends.filter(d=>d.code===code&&d.exDivDate)){
      if(!byDate.has(d.exDivDate))byDate.set(d.exDivDate,[]);
      byDate.get(d.exDivDate).push(d);
    }
    const dates=[...byDate.keys()].sort();
    return dates.map((date,n)=>{
      const start=ids.get(date), nextDate=dates[n+1]||null, next=ids.get(nextDate);
      const events=byDate.get(date);
      const complete=next!==undefined && start!==undefined && next>start;
      const end=nextDate ? findLastBefore(arr,nextDate) : arr.length-1;
      const chartEnd=complete?next:end;
      const base={code,date,nextDate,events,start,complete,valid:start!==undefined,arr,chartStart:start===undefined?null:Math.max(0,start-PRE),chartEnd,tradeEnd:end};
      if(start===undefined || end<start)return {...base,points:[],entry:null,cycleHighestClose:null,peakDay:null,peakDate:null,exit:null,high:null,highestClose:null,highReturn:null,closeReturn:null,outcome:null};
      const points=arr.slice(base.chartStart,chartEnd+1).map((r,i)=>({day:base.chartStart+i-start,date:r[0],close:r[4],ret:pct(r[4],arr[start][4])}));
      // Equal cash allocation at D0 through D+4 closes; theoretical fractional shares.
      // Cost per share = total cash invested / shares acquired (harmonic mean).
      const buyRows=arr.slice(start,Math.min(end+1,start+BUY_DAYS));
      const count=buyRows.length;
      const prices=buyRows.map(r=>r[4]);
      const ok=count>0&&prices.every(p=>Number.isFinite(p)&&p>0);
      const entry=ok?{date,i:start,endDate:buyRows[count-1][0],endIndex:start+count-1,count,complete:count===BUY_DAYS,price:count/prices.reduce((sum,p)=>sum+1/p,0),buys:buyRows.map(r=>({date:r[0],price:r[4],allocation:1/BUY_DAYS}))}:null;
      // Full-cycle closing-price peak: D0 inclusive, next ex-day exclusive.
      let cycleHighestClose=arr[start][4], peakIndex=start;
      // Strictly greater preserves the first occurrence of a tied peak.
      for(let i=start+1;i<=end;i++)if(arr[i][4]>cycleHighestClose){cycleHighestClose=arr[i][4];peakIndex=i;}
      const peakDay=peakIndex-start, peakDate=arr[peakIndex][0];
      // Do not sell or report strategy returns before all five purchases are complete.
      if(!entry?.complete)return {...base,points,cycleHighestClose,peakDay,peakDate,entry,exit:null,high:null,highestClose:null,highReturn:null,closeReturn:null,outcome:null};
      let exit=null, high=null, highestClose=arr[entry.endIndex][4];
      // D+4 closing purchase completes allocation; D+5 is the first eligible sale day.
      for(let i=entry.endIndex+1;i<=end;i++){
        const r=arr[i];
        high=high===null?r[2]:Math.max(high,r[2]);
        highestClose=Math.max(highestClose,r[4]);
        const sell=ceilTick(entry.price*1.3,r[0]);
        if(!exit && r[2]>=sell)exit={date:r[0],price:Math.max(r[1],sell),day:i-start};
      }
      const outcome=pct(exit?exit.price:arr[end][4],entry.price);
      return {...base,points,cycleHighestClose,peakDay,peakDate,entry,exit,high,highestClose,highReturn:high===null?null:pct(high,entry.price),closeReturn:pct(highestClose,entry.price),outcome};
    });
  }
  const mean = xs=>xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null;
  function summarize(cycles){
    const done=cycles.filter(c=>c.complete&&c.valid), entries=done.filter(c=>c.entry?.complete), hits=entries.filter(c=>c.exit);
    return {completed:done.length,entries:entries.length,hits:hits.length,hitRate:entries.length?hits.length/entries.length*100:null,avgReturn:mean(entries.map(c=>c.outcome)),avgHigh:mean(entries.map(c=>c.highReturn).filter(Number.isFinite)),avgClose:mean(entries.map(c=>c.closeReturn).filter(Number.isFinite)),avgHitDay:mean(hits.map(c=>c.exit.day).filter(Number.isFinite)),avgPeakDay:mean(done.map(c=>c.peakDay).filter(Number.isFinite)),peakCount:done.filter(c=>Number.isFinite(c.peakDay)).length};
  }
  const api={STOCKS,PRE,BUY_DAYS,cyclesFor,summarize,ceilTick};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  if(root)root.CycleResearch=api;
})(typeof window!=='undefined'?window:null);
