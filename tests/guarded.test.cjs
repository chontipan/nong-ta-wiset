const {test}=require('node:test');
const assert=require('node:assert/strict');
const {decide}=require('../guarded.js');
const yellow={key:'recyclable'},blue={key:'general'};
const view=(candidate,bin,score=.8)=>({candidate,second:{bin,score,margin:.6}});
const yes=view(yellow,'recyclable'),no=view(yellow,'general'),unknown=view(null,'general');
async function check(views,fallback=null){
 const calls=[];
 const result=await decide(async ratio=>{calls.push(ratio);return views.shift()},async()=>{calls.push('burst');return fallback});
 assert.deepEqual(calls,[1,.85,.72,'burst'].slice(0,{full:1,vote:3,burst:4}[result.stage]));
 return result.candidate;
}
test('confident agreement short circuits extra views',async()=>{
 assert.equal(await check([yes]),yellow);
 assert.equal(await check([view(blue,'general')]),blue);
});
test('two votes with at least one confirmed recycling view pass',async()=>{
 assert.equal(await check([no,yes,unknown]),yellow);
});
test('low confidence or dissenting second model blocks recycle',async()=>{
 assert.ok((await check([no,view(yellow,'recyclable',.64),no])).guardedReview);
 assert.ok((await check([unknown,unknown,unknown],yellow)).guardedReview);
});
test('battery and hazard recommendations override normal votes',async()=>{
 assert.ok((await check([no,yes,view({batteryWarning:true})])).batteryWarning);
 assert.equal((await check([no,view({key:'hazardous'}),yes])).key,'hazardous');
});
test('burst fallback preserves quality failure, alerts and cancellation',async()=>{
 for(const result of [null,{retry:'retry'},{hazardReview:true},{batteryWarning:true},blue]){
  assert.equal(await check([unknown,unknown,unknown],result),result);
 }
});
