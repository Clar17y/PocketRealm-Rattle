// Node 24. node realm/checks/upkeep_replay.mjs [PROBE | --reference-only] [--game PATH] [--smoke]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './upkeep-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'}, smoke:{type:'boolean'},
}});
const compared = !values['reference-only'], smoke = Boolean(values.smoke);
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/upkeep/probe/probe';
const f = await fixture(values.game);
const counts = {terms:0,repair:0,wear:0,price:0};
const outcomes = {skipped:0,refilled:0,destroyed:0,unpaid:0,warnings:0,breaks:0,unsellable:0};
const input = [], expected = [];
const methods = [null,'terms','repair','wear','price'];
const rows = new Map();
async function record(op, ...args) {
  const key = [op,...args].join(' ');
  if (rows.has(key)) return rows.get(key);
  const name = methods[op];
  const result = await f[name](...args);
  assert.ok([...args,...result].every(x => x === (x >>> 0)), key);
  assert.equal(result.length, [0,3,5,3,1][op], key);
  counts[name]++;
  if (op === 2) outcomes[result[1] === 0 ? 'skipped' : result[4] ? 'destroyed' : 'refilled']++;
  if (op === 3) {
    outcomes.warnings += result[1];
    outcomes.breaks += result[2];
  }
  if (op === 4 && !result[0]) outcomes.unsellable++;
  rows.set(key, result);
  input.push(key);
  expected.push(['OK',...result].join('\t'));
  return result;
}

const rarities = [1,2,3,4,5], last = 0xffffffff;
const costs = [[50,75],[75,113],[100,150],[125,188],[150,225]];
let packs = 0, zeroPrices = 0;
for (const [i,t] of f.templates.entries()) {
  const kind = i + 1;
  const [cap,normal,broken] = await record(1,kind);
  assert.deepEqual([normal,broken], costs[t.tier-1]);
  assert.ok(cap <= 200 && t.sellPrice <= 75);
  if (!t.sellPrice) zeroPrices++;
  if (!cap) packs++;
  const full = cap * 100;
  await record(2,kind,full,cap,1,last);
  // Distinguish weapon hits from incoming hits even on mixed-stat pieces.
  await record(3,kind,full,cap,11,0,1);
  await record(3,kind,full,cap,0,11,1);
  if (cap) {
    await record(3,kind,cap*10+3,cap,1,1,0);
    await record(3,kind,1,cap,1,1,0);
    await record(3,kind,0,cap,1,1,0);
    await f.repair(kind,0,1,1,last,true);
    outcomes.unpaid++;
  }
  for (const rarity of rarities) {
    if (cap) {
      await record(2,kind,full-1,cap,rarity,0);
      await record(2,kind,0,cap,rarity,last);
      await record(2,kind,0,1,rarity,last);
    }
    const [base] = await record(4,kind,full,cap,rarity);
    assert.equal(base, t.sellPrice * 2**(rarity-1));
    if (!cap) continue;
    const half = full / 2;
    for (const current of [0,1,half-1,half,half+1,full-1]) {
      const [price] = await record(4,kind,current,cap,rarity);
      if (!base || current >= half) assert.equal(price, base);
      else if (!current) assert.equal(price, 1);
      else assert.ok(price >= 1 && price < base);
    }
  }
}
assert.deepEqual([f.templates.length,packs,zeroPrices], [162,5,51]);

// Bracket every decay bucket with consecutive advanced words. Use real
// 200-point templates for the entire range of reduced maxima.
const high = f.templates.findIndex(t => t.maxDurability === 200) + 1;
assert.ok(high > 0);
const maxima = smoke ? [1,2,3,4,5,6,90,91,199,200] : Array.from({length:200}, (_,i) => i+1);
for (const rarity of rarities) {
  const limit = 6 - rarity;
  const words = new Set([0,1,last]);
  for (let i = 1; i <= limit; i++) {
    const cut = Math.ceil(i * 2**32 / (limit + 1));
    words.add(cut-1).add(cut);
  }
  for (const maximum of maxima) {
    for (const word of words) await record(2,high,1,maximum,rarity,word);
  }
}

for (const enhanced of [0,1]) {
  const hits = smoke ? [0,1,10,11,12,499,500] : Array.from({length:501}, (_,i) => i);
  for (const n of hits) {
    const [left] = await record(3,high,20000,200,n,n,enhanced);
    const loss = 20000 - left;
    if (enhanced && n === 11) assert.equal(loss,49);
    for (const edge of [loss,2000,2000+loss]) {
      for (const current of [edge-1,edge,edge+1]) {
        if (current >= 0) await record(3,high,current,200,n,n,enhanced);
      }
    }
  }
  for (const maximum of maxima) {
    for (const extra of [0,1,3,4,5,6]) await record(3,high,10*maximum+extra,maximum,1,1,enhanced);
  }
}

// Include floors where conversion from hundredths before division matters.
for (const rarity of rarities) {
  const [base] = await record(4,30,13000,130,rarity);
  for (const cap of smoke ? [3,90,91,130] : Array.from({length:130}, (_,i) => i+1)) {
    for (const step of [2,base/4,base/2-1]) {
      const cut = Math.ceil(step * cap * 100 / base);
      for (const current of [cut-1,cut,cut+1]) await record(4,30,current,cap,rarity);
    }
  }
}
assert.deepEqual(await record(4,30,15,3,4), [15]);
assert.ok(Object.values(outcomes).every(Boolean));

// Finish and hash the pinned transcript before launching any native process.
const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
const hash = data => createHash('sha256').update(data).digest('hex');
const input_sha256 = hash(requests), output_sha256 = hash(responses);
if (compared) {
  const actual = execFileSync(probe, [], {input:requests, env:{}, encoding:'utf8',
    timeout:90000, maxBuffer:16*1024**2}).split('\n');
  for (const [i,line] of expected.entries()) {
    assert.equal(actual[i], line, `Row ${i+1} [${input[i]}] expected ${line}, got ${actual[i]}`);
  }
  assert.equal(actual.length, expected.length+1);
  assert.equal(actual.at(-1), '');
}
console.log(JSON.stringify({revision, compared, smoke, templates:f.templates.length, packs, zeroPrices,
  rows:input.length, counts, outcomes, input_sha256, output_sha256}));
