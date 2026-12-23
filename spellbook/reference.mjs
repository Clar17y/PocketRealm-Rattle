import assert from 'node:assert/strict';
import { bits, generator, grid } from '../measure/grid.mjs';
import { definitions, applyMobPrefix } from '../prefixes/game.mjs';
import { prepare, apply, keys } from './game.mjs';
import { probe } from './probe.mjs';

const next = generator(20270111);
const records = grid('ordered/spellbook/list');
const summary = {rows:0,input:0,output:0,rawZero:0,duplicates:0,wins:0,generated:0,preserved:0,
  changes:0,checksum:0,longest:0,byPrefix:Array(11).fill(0),examples:{},combats:probe()};
const baseStats = [85,40,10,4,1,5,13,25,0,3];
const valid = n => Number.isFinite(n) && n>0 ? n : 0;

function sample(k,stats,base,label) {
  const a = prepare(stats,base), copy = structuredClone(a.mob);
  const out = [];
  const result = apply(k,a,out);
  assert.deepEqual(a.mob,copy);
  assert.equal(result.mobPrefix,keys[k]);
  const name = k ? definitions[k-1].displayName+' '+a.mob.name : a.mob.name;
  assert.equal(result.name,name);
  assert.equal(result.mobDisplayName,name);
  if (!k) {
    assert.equal(result.spellPattern,a.mob.spellPattern);
    summary.preserved += base.length;
  }
  const present = new Map();
  for (const [i,[r]] of base.entries()) {
    const round=valid(r);
    if (k && !round) summary.rawZero++;
    if (k && round && present.has(round)) summary.duplicates++;
    if (!present.has(round)) present.set(round,i+1);
  }
  let last=0;
  for (const spell of result.spellPattern) {
    if (!k) continue;
    assert.ok(spell.round>last && Number.isInteger(spell.round));
    last=spell.round;
    const index = a.origins.get(spell);
    if (index) {
      assert.equal(index,present.get(spell.round));
    } else {
      assert.equal(spell.name,definitions[k-1].spellTemplate.actionName);
      summary.generated++;
      summary.wins += +present.has(spell.round);
    }
  }
  summary.byPrefix[k]++;
  summary.input += base.length;
  summary.output += result.spellPattern.length;
  summary.longest = Math.max(summary.longest,result.spellPattern.length);
  summary.changes += +(result.spellPattern.length!==base.length ||
    result.spellPattern.some((s,i)=>s!==a.mob.spellPattern[i]));
  out[10]=bits(out[10]);
  for (const v of out) summary.checksum += typeof v==='bigint'?Number((v^(v>>32n))&0xffffffffn):v;
  const args = [k,...stats,base.length,...base.flatMap(([round,damage])=>[valid(round),damage])];
  summary.rows = records.write(args,out);
  if (label) summary.examples[label]={id:summary.rows,k,base,result:out.slice(13,31),count:out[11]};
}

const mixed = [[7,90],[2,13],[0,17],[2,99],[101,42],[1,30]];
sample(0,baseStats,mixed,'unchanged');
sample(1,baseStats,mixed,'weak');
sample(10,baseStats,mixed,'spectral');
const descending = Array.from({length:128},(_,i)=>[1000000-i,1+i]);
sample(10,baseStats,descending);
const absent = prepare(baseStats,mixed).mob;
for (const key of ['unknown',null,undefined]) {
  const m=applyMobPrefix(absent,key);
  assert.equal(m.spellPattern,absent.spellPattern);
  assert.equal(m.name,absent.name);
}
for (let k=0;k<=10;k++) {
  for (const stats of [baseStats,[0,0,0,0,0,1,0,1,1,0],[1000000,1000000,1000000,1000000,
    1000000,1000000,1000000,1000000,0,1000000]]) {
    for (const list of [[],mixed,mixed.slice().reverse(),descending,
      [[NaN,1],[Infinity,2],[-1,3],[0,4],[1,5],[1,7],[100,8],[101,9]],
      Array.from({length:128},(_,i)=>[2,1+i])]) sample(k,stats,list);
  }
}
while (summary.rows<20000) {
  const k=next()%11;
  const stats=[...Array.from({length:8},()=>next()%201),next()%2,next()%101];
  const n=next()%17;
  const list=Array.from({length:n},()=>[[0,1,2,3,4,7,100,101,1000000,1+next()%200][next()%10],next()%1001]);
  sample(k,stats,list);
}
assert.equal(records.close(),summary.rows);
assert.equal(summary.longest,178);
assert.equal(summary.input-summary.rawZero-summary.duplicates-summary.wins+summary.generated,summary.output);
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify(summary,null,2));
