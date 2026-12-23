import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bits, fromBits, grid } from '../measure/grid.mjs';
import { resolveZoneTiers } from '../spawns/game.mjs';
import { travel, withPicker } from './game.mjs';

const pools = grid('ordered/roster/trip');
const edges = grid('ordered/roster/edge');
const summary = {trips:0,retained:0,empty:0,firstFallback:0,missingHighest:0,nonpositivePick:0,
  checksum:0,pairs:0,changed:0,before:[0,0],after:[0,0],examples:{}};
const lines = suffix => readFileSync('ordered/spawns/pool.'+suffix,'ascii').trimEnd().split('\n');
const pack = x => Number((x ^ (x >> 32n)) & 0xffffffffn);
const top = fromBits(bits(1)-1n);
const below = fromBits(bits(50)-1n);
const item = ([explorationTier,encounterWeight],i) => ({
  id:'mob'+(i%3), index:i+1, explorationTier, encounterWeight, payload:{original:i+1},
});

withPicker(pick=>{
  function sample(file,progress,draw,config,entries,label) {
    const mobs = entries.map(item);
    const {top,kept,total,hit,chosen,used} = travel(progress,draw,config,mobs,pick);
    const tiers = Object.entries(resolveZoneTiers(config));
    const input = [bits(progress),bits(draw),tiers.length,...tiers.flatMap(([k,t])=>[k,bits(t)]),
      mobs.length,...entries.flatMap(([k,w])=>[k,bits(w)])];
    const output = [top,kept.length,bits(total),hit,chosen,used];
    for (const m of kept) {
      const original = mobs[m.index-1];
      assert.notEqual(m,original);
      assert.equal(m.id,original.id);
      assert.equal(m.payload,original.payload);
      assert.equal(m.explorationTier,original.explorationTier);
      assert.equal(original.encounterWeight,entries[m.index-1][1]);
      output.push(m.index,bits(m.encounterWeight));
    }
    const id = file.write(input,output);
    if (label) summary.examples[label] = {id,progress,draw,top,hit,chosen,used,
      positions:kept.map(m=>m.index),weightBits:kept.map(m=>String(bits(m.encounterWeight)))};
    if (file===pools) {
      summary.trips = id;
      summary.retained += kept.length;
      summary.empty += +(kept.length===0);
      summary.firstFallback += +(chosen!==0 && !used);
      summary.missingHighest += +(kept.length>0 && !kept.some(m=>m.explorationTier===top));
      summary.nonpositivePick += +(hit!==0 && kept[hit-1].encounterWeight<=0);
      for (const value of output) summary.checksum += typeof value==='bigint' ? pack(value) : value;
    }
    return output;
  }

  // Preserve every original table, progress and mob row. Travel uses the first
  // available draw for picking, with no preliminary displacement.
  const expected = lines('expected');
  for (const [index,line] of lines('in').entries()) {
    const fields = line.split('\t');
    const id = Number(fields[0]), n = Number(fields[4]), config = {};
    let pos = 5;
    for (let i=0;i<n;i++) config[fields[pos++]] = fromBits(BigInt(fields[pos++]));
    const count = Number(fields[pos++]);
    const members = Array.from({length:count},()=>[Number(fields[pos++]),fromBits(BigInt(fields[pos++]))]);
    assert.equal(pos,fields.length);
    assert.equal(id,index+1);
    const out = sample(pools,fromBits(BigInt(fields[1])),fromBits(BigInt(fields[2])),config,members);
    const old = expected[index].split('\t');
    assert.equal(Number(old[0]),id);
    assert.equal(Number(old[1]),out[0]);
    assert.deepEqual(old.slice(4,-8),[out[1],...out.slice(6)].map(String));
  }
  assert.equal(summary.trips,expected.length);
  assert.equal(pools.close(),50000);
  assert.ok(Number.isSafeInteger(summary.checksum));

  const two = [[1,1],[2,1]];
  for (let i=0;i<65536;i++) {
    const d = (i+0.5)/65536;
    const a = sample(edges,below,d,null,two);
    const b = sample(edges,50,d,null,two);
    summary.pairs++;
    summary.before[a[4]-1]++;
    summary.after[b[4]-1]++;
    summary.changed += +(a[4]!==b[4]);
  }
  sample(edges,below,0.4,null,two,'before');
  sample(edges,50,0.4,null,two,'after');
  sample(edges,50,0.4,null,[[4,10],[2,-3],[1,0]],'fallback');
  sample(edges,25,0,null,[[1,-0],[2,1]],'zeroDraw');
  sample(edges,25,0.5,null,[[1,-0],[2,-0]],'negativeZero');
  sample(edges,0,0.5,{},two,'empty');
  sample(edges,0,0.5,null,[[1,1],[1,0],[1,1],[1,1]],'duplicateId');
  for (const d of [0,-0,Number.MIN_VALUE,1/3,0.5,top]) {
    for (const p of [-100,-0,0,below,50,200]) {
      sample(edges,p,d,{1:50,2:0,4:-100,1000000:200},
        [[1,-0],[2,Number.MIN_VALUE],[3,5],[4,0],[1000000,1000000],[4,-1000000]]);
    }
  }
  const tiers = Object.fromEntries(Array.from({length:64},(_,i)=>[i+1,i]));
  const large = Array.from({length:4096},(_,i)=>[1+i%64,i===4095?1:0]);
  for (const p of [63,0,-1]) sample(edges,p,top,tiers,large);
});
summary.edges = edges.close();
console.log(JSON.stringify(summary,null,2));
