const {test}=require('node:test');
const assert=require('node:assert/strict');
const guard=require('../face-guard.js');
test('a face score at or above the threshold blocks the photo',()=>{
 assert.equal(guard.hasFace([.9,.1,.3,.69]),false);
 assert.equal(guard.hasFace([.9,.1,.3,.7]),true);
 assert.equal(guard.hasFace([1,NaN]),true);
 assert.equal(guard.hasFace([]),false);
});
test('save only when the detector ran and saw no face',async()=>{
 const make=found=>guard.create(()=>({async load(){},async detect(){return found}}));
 assert.equal(await make(false).isSafe('img'),true);
 assert.equal(await make(true).isSafe('img'),false);
 assert.equal(await make(undefined).isSafe('img'),false);
});
test('fail closed when the detector cannot load, stalls or throws',async()=>{
 for(const m of [{load:async()=>{throw Error('offline')}},{load:()=>new Promise(()=>{})},
  {async load(){},detect:async()=>{throw Error('bad image')}},{async load(){},detect:()=>new Promise(()=>{})}]){
  assert.equal(await guard.create(()=>m,20).isSafe('img'),false);
 }
});
test('load once, and retry after a failed load',async()=>{
 let loads=0,fail=true;
 const g=guard.create(()=>({async load(){loads++;if(fail)throw Error('x')},async detect(){return false}}));
 assert.equal(await g.isSafe('a'),false);
 fail=false;
 assert.equal(await g.isSafe('b'),true);
 assert.equal(await g.isSafe('c'),true);
 assert.equal(loads,2);
});
