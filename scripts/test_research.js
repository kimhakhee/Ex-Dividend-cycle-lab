const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),R=require('./research.js');
const ctx={window:{}};vm.runInNewContext(fs.readFileSync('data.js','utf8'),ctx);const db=ctx.window.DB_DATA;
assert.deepEqual(Object.keys(db.prices).sort(),R.STOCKS.map(s=>s.code).sort());
assert.equal(R.BUY_DAYS,5);
const before=JSON.stringify(db.prices);let completed=0,buys=0;
const near=(a,b)=>assert(Math.abs(a-b)<1e-7, a+' != '+b);
for(const s of R.STOCKS){
  const cycles=R.cyclesFor(db,s.code);
  for(const c of cycles){
    if(!c.valid)continue;
    assert.equal(c.points[0].day,-Math.min(20,c.start));
    assert.equal(c.points.find(p=>p.day===0).date,c.date);
    if(c.complete){assert.equal(c.points.at(-1).date,c.nextDate);assert.equal(c.chartEnd,c.tradeEnd+1);completed++;}
    else if(c.nextDate){assert(c.points.at(-1).date<c.nextDate);}
    assert(c.entry);
    const cycleRows=db.prices[s.code].slice(c.start,c.tradeEnd+1);
    assert.equal(c.cycleHighestClose,Math.max(...cycleRows.map(r=>r[4])));
    assert.equal(c.peakDay,cycleRows.findIndex(r=>r[4]===c.cycleHighestClose));
    assert.equal(c.peakDate,cycleRows[c.peakDay][0]);
    const rows=db.prices[s.code].slice(c.start,Math.min(c.tradeEnd+1,c.start+5));
    assert.equal(c.entry.i,c.start);assert.equal(c.entry.date,c.date);assert.equal(c.entry.count,rows.length);
    assert.equal(c.entry.endDate,rows.at(-1)[0]);assert.equal(c.entry.complete,rows.length===5);
    near(c.entry.price,rows.length/rows.reduce((sum,r)=>sum+1/r[4],0));
    near(c.entry.buys.reduce((sum,b)=>sum+b.allocation,0),rows.length/5);
    if(c.entry.complete){buys++;assert.notEqual(c.outcome,null);}
    else {assert.equal(c.exit,null);assert.equal(c.outcome,null);}
    if(c.exit){assert(c.exit.date>c.entry.endDate);assert(c.exit.date<c.nextDate||!c.nextDate);assert.equal(c.exit.day,cycleRows.findIndex(r=>r[0]===c.exit.date));assert(c.exit.day>=5);}
  }
}
assert(completed>0);assert.equal(JSON.stringify(db.prices),before);
// Synthetic D0..D+4: different closes, a spike during allocation, then a post-allocation day.
// Next ex-day spike must not count as a prior-cycle sale.
const rows=Array.from({length:27},(_,i)=>{const d=new Date(Date.UTC(2025,0,i+1)).toISOString().slice(0,10);return [d,100,100,100,100,0,0];});
rows[20]=[rows[20][0],100,140,95,100,0,0];
rows[21]=[rows[21][0],101,102,90,90,0,0];
rows[22]=[rows[22][0],95,150,94,96,0,0];
rows[23]=[rows[23][0],100,110,99,105,0,0];
rows[24]=[rows[24][0],100,150,99,105,0,0];
rows[25]=[rows[25][0],100,110,99,105,0,0];
rows[26]=[rows[26][0],200,220,200,210,0,0];
const demo={prices:{'138040':rows},dividends:[{code:'138040',exDivDate:rows[20][0]},{code:'138040',exDivDate:rows[26][0]}]};
const [c]=R.cyclesFor(demo,'138040');
const expected=5/(1/100+1/90+1/96+1/105+1/105);
assert.equal(c.points[0].day,-20);assert.equal(c.points.at(-1).day,6);
assert.equal(c.entry.date,rows[20][0]);assert.equal(c.entry.endDate,rows[24][0]);assert.equal(c.entry.count,5);assert.equal(c.entry.complete,true);near(c.entry.price,expected);
assert.equal(c.high,110);assert.equal(c.highestClose,105);assert.equal(c.cycleHighestClose,105);assert.equal(c.peakDay,3);assert.equal(c.peakDate,rows[23][0]);assert.equal(c.exit,null);near(c.outcome,(105/expected-1)*100);assert.equal(R.summarize([c]).hits,0);
// Full-cycle closing peak includes the allocation window, not pre-D0 or the next ex-day.
const peakRows=rows.map(r=>r.slice());
peakRows[19][4]=500; peakRows[20][4]=160; peakRows[26][4]=600;
const [peak]=R.cyclesFor({prices:{'138040':peakRows},dividends:demo.dividends},'138040');
assert.equal(peak.cycleHighestClose,160);assert.equal(peak.peakDay,0);assert.equal(peak.peakDate,rows[20][0]);
assert.equal(peak.highestClose,105);
// Sell from D+5 only. The opening gap overrides the rounded target.
rows[25]=[rows[25][0],135,140,130,137,0,0];
const [hit]=R.cyclesFor(demo,'138040');assert.equal(hit.exit.date,rows[25][0]);assert.equal(hit.exit.price,135);assert.equal(hit.exit.day,5);assert.equal(hit.high,140);assert.equal(R.summarize([hit]).hits,1);assert.equal(R.summarize([hit]).avgHitDay,5);assert.equal(R.summarize([hit]).avgPeakDay,5);
// Up to four purchases: partial average shown, but no sell, high, or strategy outcome.
const partial={prices:{'138040':rows.slice(0,24)},dividends:[{code:'138040',exDivDate:rows[20][0]}]};
const [p]=R.cyclesFor(partial,'138040');assert.equal(p.cycleHighestClose,105);assert.equal(p.entry.count,4);assert.equal(p.entry.complete,false);near(p.entry.price,4/(1/100+1/90+1/96+1/105));assert.equal(p.exit,null);assert.equal(p.high,null);assert.equal(p.outcome,null);assert.equal(p.peakDay,3);assert.equal(R.summarize([p]).avgPeakDay,null);assert.equal(R.summarize([p]).avgHitDay,null);
// Exactly five sessions: no post-allocation high or sale, price-based mark available.
const five={prices:{'138040':rows.slice(0,25)},dividends:[{code:'138040',exDivDate:rows[20][0]}]};
const [f]=R.cyclesFor(five,'138040');assert(f.entry.complete);assert.equal(f.exit,null);assert.equal(f.high,null);assert.equal(f.highReturn,null);near(f.outcome,(105/expected-1)*100);
// New ex date before fifth purchase: do not cross boundary, no completed strategy entry.
const short={prices:{'138040':rows},dividends:[{code:'138040',exDivDate:rows[20][0]},{code:'138040',exDivDate:rows[23][0]}]};
const [sh]=R.cyclesFor(short,'138040');assert.equal(sh.entry.count,3);assert.equal(sh.entry.complete,false);assert.equal(sh.outcome,null);assert.equal(R.summarize([sh]).entries,0);assert.equal(R.summarize([sh]).avgReturn,null);
const mixed=R.summarize([c,hit,p]);assert.equal(mixed.avgHitDay,5);assert.equal(mixed.avgPeakDay,4);assert.equal(mixed.peakCount,2);
console.log('PASS',completed,'완결 사이클 /',buys,'5회 매수 완료 / 동일금액 평균단가 / D+5 매도 및 경계 검증');
