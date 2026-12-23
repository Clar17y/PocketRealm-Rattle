import assert from 'node:assert/strict';
import { bits, generator, grid } from '../measure/grid.mjs';
import { groups, history, xp } from './game.mjs';
import { sequence, split } from './service.mjs';

const W = 43200000;
const rows = grid('ordered/windows/grants');
const next = generator(20270108);
const summary = {windows:xp.getWindowsPerDay(),rows:0,events:0,reset:0,late:0,uses:0,
  noBase:0,zeroRaw:0,zeroEfficiency:0,noExtra:0,overshoot:0,checksum:0,examples:{},split:{}};
assert.equal(summary.windows,2);
function encode(output) {
  const fields = output.slice();
  for (let i=13;i<fields.length-5;i+=10) fields[i]=bits(fields[i]);
  return fields;
}

async function sample(ca,cb,guild,shop,uses,left,right,events,label) {
  const a = {type:groups[ca][0],anchor:left[0],balance:left[1]};
  const b = {type:groups[cb][1],anchor:right[0],balance:right[1]};
  const input = {a,b,guild,shop,uses,events:events.map(([which,now,raw])=>({which,now,raw}))};
  const out = [];
  history(input,out);
  const service = await sequence(input);
  assert.deepEqual(out,service.out);
  const wire = encode(out);
  const id = rows.write([ca,cb,guild,shop,uses,...left,...right,events.length,...events.flat()],wire);
  const anchor = [left[0],right[0]];
  for (const [i,[which,now,raw]] of events.entries()) {
    const p = 4+10*i;
    summary.events++;
    if (out[p]) {
      summary.reset++;
      if (now-anchor[which]>W) summary.late++;
      anchor[which]=now;
    }
    if (out[p+7]) {
      summary.uses++;
      if (!out[p+3]) {
        summary.noBase++;
        summary.zeroRaw += +(raw===0);
        summary.zeroEfficiency += +(out[p+9]===0);
      }
      summary.noExtra += +(out[p+4]===out[p+3]);
    }
    summary.overshoot += +(out[p+3]>0 && out[p+2]>out[1+which]);
  }
  summary.rows = id;
  for (const x of wire) summary.checksum += typeof x==='bigint'?Number((x^(x>>32n))&0xffffffffn):x;
  if (label) summary.examples[label]={id,ca,cb,guild,shop,uses,left,right,log:service.log};
}

const fresh = [0,0], capped = [0,7000];
await sample(0,0,0,10,1,capped,fresh,[[0,5000,100],[1,5000,100]],'cappedFirst');
await sample(0,0,0,10,1,capped,fresh,[[1,5000,100],[0,5000,100]],'freshFirst');
await sample(0,1,0,10,2,capped,fresh,[[0,W-1,100],[0,W,100],[0,2*W-1,100],[0,2*W,100]],'boundary');
await sample(0,1,0,0,0,capped,fresh,[[0,3*W+5000,7000],[0,4*W,500],[0,4*W+5000,500]],'late');
await sample(0,0,0,10,3,[100,6999],[100,0],[[0,0,1],[1,101,0],[0,W+100,8000]],'rounded');
await sample(1,2,10,15,2,fresh,fresh,[], 'empty');
const maximum = Array.from({length:256},(_,i)=>[i%2,31536000999,1000000]);
await sample(3,0,100,100,4096,[31536000999,1000000000],[0,1000000000],maximum);
for (let ca=0;ca<4;ca++) for (let cb=0;cb<4;cb++) {
  for (const uses of [0,1,2,4]) for (const t of [W-1,W,W+1,2*W+123]) {
    for (const raw of [0,1,10,100,7001,1000000]) {
      await sample(ca,cb,15,10,uses,[0,ca?9999:6999],[1,cb?10000:7000],
        [[0,t,raw],[1,t,raw],[0,t-1,raw],[1,t+1,raw]]);
    }
  }
}
while (summary.rows<12000) {
  const a = next()%4, b = next()%4;
  const initial = k => [next()%W,[0,1,100,3500,5000,k?9999:6999,k?10000:7000,1000000][next()%8]];
  const left = initial(a), right = initial(b);
  let now = Math.max(left[0],right[0]);
  const events = Array.from({length:1+next()%12},()=>{
    now = Math.max(0,now+[0,-1,1,1000,3600000,W-1,W,W+1,2*W][next()%9]);
    return [next()%2,now,[0,1,3,10,100,250,7000,10000,next()%50000][next()%9]];
  });
  await sample(a,b,[0,5,10,15,50][next()%5],[10,15,25,50][next()%4],next()%8,left,right,events);
}
assert.equal(rows.close(),summary.rows);
assert.ok(Number.isSafeInteger(summary.checksum));

const two = {melee:1,ranged:1,magic:0};
const cappedSplit = await split(200,1,['melee'],two);
assert.deepEqual(cappedSplit,summary.examples.cappedFirst.log);
summary.split = {
  cappedSplit,
  three:await split(300,100,[],{melee:1,ranged:1,magic:1}),
  zeroFallback:await split(0,100,[],undefined),
  zeroOne:await split(0,100,[],{melee:1,ranged:0,magic:0}),
  zeroTwo:await split(0,100,[],two),
};
assert.deepEqual(summary.split.three.map(x=>[x.skill,x.credited,x.remaining]),
  [['melee',110,99],['ranged',110,98],['magic',110,97]]);
assert.deepEqual(summary.split.zeroOne,summary.split.zeroFallback);
assert.equal(summary.split.zeroOne[0].remaining,99);
assert.equal(summary.split.zeroTwo.length,0);
console.log(JSON.stringify(summary,null,2));
