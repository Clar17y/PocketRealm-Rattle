// Node 24. The optional zone limits a reference-only smoke test.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {zones, resources, mobs, tables, items, chance, xpForLevel, levelFromXp,
  available, gather, drops, sale} from './harvest-reference.mjs';

const [probe, , only] = process.argv.slice(2);
if (!probe || process.argv.length > 5 || (only && probe !== '--reference-only')) {
  throw Error('Usage: node realm/checks/harvest_replay.mjs PROBE|--reference-only [GAME [ZONE]]');
}
const selected = row => !only || row.zoneId === zones[Number(only)]?.id;
const requests = [], responses = [], counts = {};
function record(args, result) {
  requests.push(args.join(' '));
  responses.push((Array.isArray(result) ? ['OK',...result] : ['ERR',result]).join('\t'));
  counts[args[0]] = (counts[args[0]] ?? 0) + 1;
  return result;
}

// Adjacent campaign words around strict chance comparisons and quantity bins.
function edges(slot, cut) {
  const seeds = [];
  const first = Math.ceil(cut * 2**32);
  for (let w of [first-1,first]) {
    if (w < 0 || w >= 2**32) continue;
    for (let j = 0; j < slot; j++) w = Math.imul(w-1013904223,4276115653) >>> 0;
    seeds.push(w);
  }
  return seeds;
}
const at = Date.UTC(2028,2,1) + 123, max = 0xffffffff;
const check = (...args) => record([1,...args], available(...args));
const take = async (...args) => record([2,...args], await gather(...args));
let transitions = 0, nodes = 0;
for (const [id,n] of resources.entries()) {
  if (!selected(n)) continue;
  nodes++;
  const zone = zones.findIndex(z => z.id === n.zoneId);
  assert.equal(zones[zone].zoneType, 'wild');
  const {maxCapacity:cap, levelRequired:need} = n;
  const fresh = [id,cap,0,at,at];
  for (const z of [...zones.keys(),11,max]) {
    await take(...fresh,z,30,need,0,12345);
  }
  for (const level of [0,need-1,101,max]) await take(...fresh,zone,30,level,0,0);
  for (const offer of [0,29,30,59,60,cap*30-1,cap*30,95040,95041,max]) {
    await take(...fresh,zone,offer,need,0,12345);
  }
  // Removed, weathered away, under-level and short offers precede zone validation.
  for (const args of [[id,0,0,at,at], [id,1,0,at,at+7200000], fresh]) {
    await take(...args,0,29,need-1,0,0);
    await take(...args,0,29,need,1,0);
  }
  for (const args of [[id,cap+1,0,at,at], [id,cap,1,at,at], [id,max,max,at,at],
    [id,1,1,at,at], [id,1,0,at,at-1], [id,1,0,Date.UTC(2000,0)-1,at],
    [id,1,0,at,Date.UTC(2100,0)]]) {
    check(...args);
    await take(...args,zone,30,need,0,0);
  }
  const times = new Set([0,31536000999,31536001000,Date.UTC(2100,0)-1-at]);
  for (const loss of [1,13,cap-1,cap]) {
    const crossing = Math.ceil(loss * 3600000 / 0.65);
    for (const age of [crossing-1,crossing,crossing+1]) times.add(age);
  }
  for (const age of times) {
    const args = [id,cap,0,at,at+age];
    check(...args);
    await take(...args,zone,60,need,1,42);
  }
  for (const champion of [0,1]) {
    // One action completes a level. Feed the new level and exact remaining
    // deposit to a later batch. No window reduction or other XP settlement.
    const xp = xpForLevel(need+1)-1;
    assert.equal(levelFromXp(xp), need);
    const a = await take(id,cap-3,1,at,at+14400000,zone,30,need,champion,2049);
    assert.ok(Array.isArray(a));
    const after = levelFromXp(xp+a[6]);
    assert.equal(after, need+1);
    check(id,a[0],a[1],at,at+14400000);
    const b = await take(id,a[0],a[1],at,at+21600000,zone,329,after,champion,a[7]);
    assert.ok(Array.isArray(b));
    await take(id,b[0],b[1],at,at+21600000,zone,95040,after,champion,b[7]);
    transitions++;
    for (let level = need; level <= 100; level++) {
      for (const seed of edges(1,chance(level,need,champion))) {
        await take(...fresh,zone,30,level,champion,seed);
      }
      await take(id,n.minCapacity,0,at,at,zone,95040,level,champion,12345);
      await take(...fresh,zone,329,level,champion,42);
    }
  }
}
assert.ok(nodes);
for (const id of [resources.length,max]) {
  check(id,1,0,at,at);
  await take(id,1,0,at,at,1,30,1,0,0);
}

let opponents = 0, dropRows = 0, singletonHits = 0, bosses = 0;
const itemIndex = new Map(items.map((t,i) => [t.id,i]));
for (const [id,m] of mobs.entries()) {
  if (!selected(m)) continue;
  opponents++;
  if (m.isBoss) bosses++;
  const table = tables[id], ids = table.map(d => itemIndex.get(d.itemTemplateId));
  assert.equal(new Set(ids).size, table.length);
  const seen = table.map(() => new Set());
  const seeds = new Set([0,max,12345,8263]);
  for (const [i,row] of table.entries()) {
    // Each earlier success shifts this check by one draw.
    for (let slot = i+1; slot <= 2*i+1; slot++) {
      for (const s of edges(slot,row.dropChance)) seeds.add(s);
      const span = row.maxQuantity-row.minQuantity+1;
      for (let k = 0; k <= span; k++) for (const s of edges(slot+1,k/span)) seeds.add(s);
    }
  }
  for (let j = 1; j <= 512; j++) seeds.add(Math.imul(j,0x9e3779b1) >>> 0);
  for (const seed of seeds) {
    const result = record([3,id,seed], await drops(id,seed));
    let j = 1;
    for (const [i,item] of ids.entries()) {
      if (result[j] !== item) {
        seen[i].add(0);
        continue;
      }
      const {minQuantity:lo,maxQuantity:hi} = table[i];
      assert.ok(lo <= result[j+1] && result[j+1] <= hi);
      if (lo === hi) singletonHits++;
      seen[i].add(result[j+1]);
      j += 2;
    }
    assert.equal(j, result.length, 'unexpected or out-of-order drop');
  }
  for (const [i,row] of table.entries()) {
    assert.equal(seen[i].size, row.maxQuantity-row.minQuantity+2, 'miss or quantity missing for '+id+'/'+i);
    dropRows++;
  }
}
for (const id of [mobs.length,138,max]) record([3,id,0], await drops(id,0));
for (const id of [...items.keys(),items.length,max]) record([4,id], await sale(id));
if (!only) assert.deepEqual([nodes,transitions,opponents,bosses,dropRows], [25,50,107,2,318]);

const input = requests.join('\n') + '\n', output = responses.join('\n') + '\n';
if (probe !== '--reference-only') {
  const actual = execFileSync(probe, [], {input,encoding:'utf8',env:{},timeout:120000,maxBuffer:64*1024**2});
  const lines = actual.split('\n');
  for (const [i,expected] of responses.entries()) {
    assert.equal(lines[i],expected,'row '+(i+1)+' request ['+requests[i]+']');
  }
  assert.equal(lines.length, responses.length+1);
  assert.equal(lines.at(-1), '');
}
const sha = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({revision, compared:probe !== '--reference-only', rows:requests.length,
  counts, nodes, transitions, opponents, bosses, dropRows, singletonHits, items:items.length,
  input_sha256:sha(input), output_sha256:sha(output)}));
