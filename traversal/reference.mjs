import assert from 'node:assert/strict';
import { copyFileSync } from 'node:fs';
import { bits,fromBits,generator,grid } from '../measure/grid.mjs';
import { call } from './game.mjs';

// Reuse both original streams verbatim after the earlier script checks their hashes.
for (const grid of ['tours','travel']) for (const suffix of ['in','expected']) {
  copyFileSync('ordered/exploration/'+grid+'.'+suffix,'ordered/traversal/'+grid+'.'+suffix);
}
const next = generator(20270103);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const paired = grid('ordered/traversal/split');
const summary = {rows:0,turns:0,states:[0,0,0,0],groups:{},examples:{}};

function run(group,n,cut,exit,tape,label) {
  const whole = call(n,tape,0,exit);
  const first = call(cut,tape,0,exit);
  assert.deepEqual(first.masks,whole.masks.slice(0,cut));
  const second = call(n-cut,tape,first.used,exit);
  const fresh = [...first.masks,...second.masks];
  const cursor = first.used+second.used;
  const changed = fresh.some((m,i)=>m!==whole.masks[i]);
  const duplicate = flag => fresh.filter(mask=>mask&flag).length>1;
  const c = summary.groups[group] ??= {rows:0,masks:0,cursors:0,extraDraws:0,duplicateExit:0,duplicateEvent:0};
  c.rows++;
  c.masks += +changed;
  c.cursors += +(cursor!==whole.used);
  c.extraDraws += cursor-whole.used;
  c.duplicateExit += +duplicate(16);
  c.duplicateEvent += +duplicate(32);
  summary.states[2*first.x+first.e]++;
  summary.turns += n;
  summary.rows = paired.write([n,cut,bits(exit),...tape.map(bits)],
    [first.used,first.x,first.e,whole.used,whole.x,whole.e,cursor,second.x,second.e,...whole.masks,...fresh]);
  if (label) summary.examples[label]={id:summary.rows,turns:n,cut,exit,
    prefix:[first.used,first.x,first.e],whole:{used:whole.used,events:whole.decoded},
    fresh:{used:cursor,events:[...first.decoded,...second.decoded.map(o=>({...o,turnOccurred:o.turnOccurred+cut}))]}};
}

const witness = new Array(1200).fill(0.5);
for (const i of [4,5,406,407]) witness[i] = 0;
run('directed',200,100,0.001,witness,'restart');
run('directed',0,0,0,[]);
for (const n of [1,16,2500]) {
  const cuts = n===2500 ? [0,1,1250,2499,2500] : Array.from({length:n+1},(_,i)=>i);
  for (const cut of cuts) for (let mask=0;mask<4;mask++) {
    const tape = new Array(6*n).fill(0.5);
    if (mask&1) tape[4]=0;
    if (mask&2) tape[5]=0;
    run('directed',n,cut,0.001,tape);
  }
}
const thresholds = [0.005,0.0015,0.0005,0.0002,0.001,0.0001];
for (let i=0;i<729;i++) {
  const tape = thresholds.map((x,j)=>fromBits(bits(x)+BigInt(Math.floor(i/3**j)%3-1)));
  run('directed',2,1,0.001,[...tape,...thresholds.slice().reverse()]);
}
for (const [name,rate] of [['absent',0],['ordinary',0.001],['high',0.02]]) {
  for (let i=0;i<512;i++) run(name,200,100,rate,Array.from({length:1200},unit));
}
assert.equal(paired.close(),summary.rows);
assert.ok(summary.states.every(n=>n>0));
console.log(JSON.stringify(summary,null,2));
