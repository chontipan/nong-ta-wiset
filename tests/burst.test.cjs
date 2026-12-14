const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const burst = require('../burst.js');
const frames = Array.from({length: 5}, (_, source) => ({source}));
const plastic = {label:'plastic', score:.93, margin:.82};
const yellow = {bin:'recyclable', score:.86, margin:.76};
const blue = {...yellow, bin:'general'};
const run = (a={}, b={}, current=()=>true) => burst.decide(frames,
    {predict: async i => a[i] ?? plastic}, {ready:true, predict:async i => b[i] ?? yellow}, .65, current);

test('one disagreement is tolerated, source matches the winning bin', async () => {
    const v = await run({}, {0:blue});
    assert.equal(v.votes,4);
    assert.equal(v.source,1);
    assert.equal(v.key,'recyclable');
});
test('two disagreements or low margins require manual confirmation', async () => {
    assert.ok((await run({}, {0:blue,1:blue})).uncertain);
    assert.ok((await run({0:{...plastic,margin:.1}}, {1:{...yellow, score:.6}})).uncertain);
});
test('do not claim a material on a split recycling vote', async () => {
    const glass = {...plastic,label:'glass'};
    const v = await run({0:glass,1:glass});
    assert.equal(v.votes,5);
    assert.equal(v.label,undefined);
});
test('battery or hazardous flag even on the final frame vetoes four votes', async () => {
    assert.equal((await run({4:{batteryWarning:true}})).batteryWarning,true);
    assert.equal((await run({}, {4:{...yellow,bin:'hazardous'}})).hazardReview,true);
});
test('foam helper can agree with general bin', async () => {
    const v = await burst.decide(frames,{predict:async()=>({...plastic,foamScore:.96})},
        {ready:true,predict:async()=>blue},.65,()=>true);
    assert.equal(v.key,'general');
});
test('missing frames, model unavailable or cancelled scan never recommend a bin', async () => {
    assert.ok((await burst.decide(frames.slice(0,4))).retry);
    assert.ok((await burst.decide(frames,{}, {ready:false})).retry);
    assert.equal(await run({}, {}, ()=>false),null);
});
const pixels = (brightness, contrast) => Uint8ClampedArray.from({length:96*96*4},(_,i) =>
    brightness + (Math.floor(i/4)%2 ? contrast : -contrast));
test('quality rejects dark, overexposed and flat inputs', () => {
    for(const [y,c] of [[10,8],[245,9],[110,0]]) assert.ok(!burst.quality(pixels(y,c),96).usable);
    assert.ok(burst.quality(pixels(120,30),96).usable);
});
test('capture selects sharpest five distinct non-empty frames out of seven', async () => {
    let index=0;
    const video={videoWidth:640,videoHeight:480,readyState:4,requestVideoFrameCallback(fn){
        queueMicrotask(()=>fn(0,{mediaTime:++index}));return index;
    }};
    const document={createElement:()=>({index,getContext:()=>({drawImage(){},getImageData:()=>({data:pixels(120,index*3)})})})};
    const module={};
    vm.runInNewContext(fs.readFileSync(require.resolve('../burst.js'),'utf8'), {module,document,setTimeout,clearTimeout});
    const capture=()=>module.exports.capture(video,()=>true,src=>src.index===6,.72);
    assert.deepEqual(Array.from(await capture(),x=>x.source.index),[7,5,4,3,2]);
    video.requestVideoFrameCallback=fn=>queueMicrotask(()=>fn(0,{mediaTime:1}));
    assert.equal((await capture()).length,1);
});
test('real bundled ONNX models run end-to-end on synthetic RGB input', async () => {
    const ort=require('../vendor/ort/ort.wasm.min.js');
    ort.env.wasm.numThreads=1;
    ort.env.wasm.wasmPaths=pathToFileURL(path.resolve(__dirname,'../vendor/ort')+'/').href;
    const window={};
    const rgba=Uint8ClampedArray.from({length:224*224*4},(_,i)=>(i*13)%251);
    const document={createElement:()=>({getContext:()=>({drawImage(){},getImageData:()=>({data:rgba})})})};
    vm.runInNewContext(fs.readFileSync(require.resolve('../ai-vision.js'),'utf8'),{window,document,ort,Float32Array});
    const rn=new window.RecycleNet(), w3=new window.Waste3BinModel();
    const load=name=>ort.InferenceSession.create(fs.readFileSync(path.resolve(__dirname,'../models/'+name+'.onnx')));
    rn.session=await load('recyclenet-small');
    w3.session=await load('waste-3bin');
    w3.ready=true;
    try {
        const sample={width:224,height:224};
        const a=await rn.predict(sample,true), b=await w3.predict(sample,true);
        assert.ok(Number.isFinite(a.score) && Number.isFinite(b.score));
        const decision=await burst.decide(frames.map(()=>({source:sample})),rn,w3,.65,()=>true);
        assert.ok(decision.key || decision.batteryWarning || decision.hazardReview || decision.uncertain);
    } finally {
        await rn.session.release();
        await w3.session.release();
    }
});
