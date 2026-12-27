/* Pure research calculations. Chart windows may overlap; trade windows never do. */
(function(root){
  'use strict';
  const STOCKS = [{code:'016360',name:'삼성증권'},{code:'029780',name:'삼성카드'},{code:'000810',name:'삼성화재'}];
  const PRE = 20;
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
      if(start===undefined || end<start)return {...base,points:[],entry:null,low:null,trigger:null,exit:null,high:null,highestClose:null,highReturn:null,closeReturn:null,outcome:null};
      const points=arr.slice(base.chartStart,chartEnd+1).map((r,i)=>({day:base.chartStart+i-start,date:r[0],close:r[4],ret:pct(r[4],arr[start][4])}));
      let low=arr[start][4], entry=null, exit=null, high=null, highestClose=null;
      // D0 close establishes first known low. Each subsequent session uses the previous close's cumulative minimum.
      for(let i=start+1;i<=end;i++){
        const r=arr[i], target=ceilTick(low*1.03,r[0]);
        if(!entry && r[2]>=target)entry={date:r[0],i,price:Math.max(r[1],target),trigger:target};
        if(entry){
          high=Math.max(high??0,r[2]); highestClose=Math.max(highestClose??0,r[4]);
          const sell=ceilTick(entry.price*1.3,r[0]);
          if(!exit && r[2]>=sell)exit={date:r[0],price:Math.max(r[1],sell)};
        }
        low=Math.min(low,r[4]);
      }
      const trigger=ceilTick(low*1.03,arr[end][0]);
      const outcome=entry ? pct(exit?exit.price:arr[end][4],entry.price) : null;
      return {...base,points,low,trigger,entry,exit,high,highestClose,highReturn:entry?pct(high,entry.price):null,closeReturn:entry?pct(highestClose,entry.price):null,outcome};
    });
  }
  const mean = xs=>xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null;
  function summarize(cycles){
    const done=cycles.filter(c=>c.complete&&c.valid), entries=done.filter(c=>c.entry), hits=entries.filter(c=>c.exit);
    return {completed:done.length,entries:entries.length,hits:hits.length,hitRate:entries.length?hits.length/entries.length*100:null,avgReturn:mean(entries.map(c=>c.outcome)),avgHigh:mean(entries.map(c=>c.highReturn)),avgClose:mean(entries.map(c=>c.closeReturn))};
  }
  const api={STOCKS,PRE,cyclesFor,summarize,ceilTick};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  if(root)root.CycleResearch=api;
})(typeof window!=='undefined'?window:null);
