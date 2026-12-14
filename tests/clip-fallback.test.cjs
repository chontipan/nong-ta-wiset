const {test}=require('node:test');
const assert=require('node:assert/strict');
const clip=require('../clip-fallback.js');
const open={guardedReview:true}, good={bin:'recyclable',score:.8,margin:.55};
test('CLIP bypasses existing predictions, warnings and unusable frames',async()=>{
 let loads=0;
 const runner=clip.create(()=>{loads++;});
 for(const c of [null,{key:'recyclable'},{key:'hazardous'},{batteryWarning:true},{hazardReview:true},{retry:'dark'}]){
  assert.equal(await runner.ask(c,{},()=>true),c);
 }
 assert.equal(loads,0);
});
test('reject low scores, weak margins and background; never preselect a CLIP hazard',()=>{
 for(const p of [null,{...good,score:.79},{...good,margin:.14},{...good,bin:'none'},{...good,score:NaN}]){
  assert.equal(clip.resolve(open,p),open);
 }
 assert.equal(clip.resolve(open,good,.85),open);
 assert.equal(clip.resolve(open,good).key,'recyclable');
 assert.equal(clip.resolve({uncertain:true},{...good,bin:'general'}).key,'general');
 assert.deepEqual(clip.resolve(open,{bin:'hazardous',score:.4}),{hazardReview:true,fromClip:true});
});
test('offline, stalled or cancelled scans retain manual selection',async()=>{
 for(const load of [async()=>{throw Error('offline')},()=>new Promise(()=>{})]){
  assert.equal(await clip.create(()=>({load}),10).ask(open,{},()=>true),open);
 }
 let active=true;
 const runner=clip.create(()=>({ready:true,predict:async()=>{active=false;return good}}));
 assert.equal(await runner.ask(open,{},()=>active),open);
});
test('reuse one model, predict on the full original',async()=>{
 let loads=0;
 const src={};
 const runner=clip.create(()=>({async load(){loads++;this.ready=true},async predict(image,crop){
  assert.equal(image,src);assert.equal(crop,false);return good;
 }}));
 for(let i=0;i<2;i++)assert.equal((await runner.ask(open,src,()=>true)).key,'recyclable');
 assert.equal(loads,1);
});
