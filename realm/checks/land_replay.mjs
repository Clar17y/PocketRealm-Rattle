// Node 24. The optional last argument narrows a reference-only smoke test.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {zones, rows, mobs, resources, prefixWeights, unlocked, advance, exitRate, roll,
  encounter, travel, node} from './land-reference.mjs';

const [probe, , only] = process.argv.slice(2);
if (!probe || process.argv.length > 5 || (only && probe !== '--reference-only')) {
  throw Error('Usage: node realm/checks/land_replay.mjs PROBE|--reference-only [GAME [ZONE]]');
}
const wild = zones.flatMap((z,i) => z.zoneType === 'wild' ? [i] : []);
assert.equal(wild.length, 9);
const scope = wild.filter(i => !only || i === Number(only));
assert.ok(scope.length);
const requests = [], responses = [], counts = {};
function record(args, result) {
  requests.push(args.join(' '));
  responses.push((Array.isArray(result) ? ['OK', ...result] : ['ERR', result]).join('\t'));
  counts[args[0]] = (counts[args[0]] ?? 0) + 1;
}

// Invert the campaign generator to straddle each comparison. Weighted
// selection includes exact ties, whereas rarity and chance checks do not.
function seedAt(slot, w) {
  for (let i = 0; i < slot; i++) w = Math.imul(w - 1013904223, 4276115653) >>> 0;
  return w;
}
function edges(slot, cuts) {
  const seeds = new Set();
  for (const cut of cuts) {
    const first = Math.ceil(cut * 2**32);
    for (const w of [first-1,first,first+1]) {
      if (w < 0 || w >= 2**32) continue;
      seeds.add(seedAt(slot,w));
    }
  }
  return [...seeds];
}
function weights(slot, values) {
  const sum = values.reduce((a,b) => a+b, 0);
  let total = 0;
  return edges(slot, [0, ...values.map(v => (total += v)/sum)]);
}

const links = i => rows.filter(r => r.fromId === zones[i].id);
const bit = id => 1 << zones.findIndex(z => z.id === id);
const known = new Set([3]);
for (const mask of known) {
  for (const [i,z] of zones.entries()) {
    if (!(mask & (1 << i))) continue;
    const neighbors = links(i).map(r => bit(r.toId));
    if (z.zoneType === 'town') known.add(neighbors.reduce((m,b) => m | b, mask));
    else if (z.zoneExitChance) for (const b of neighbors) known.add(mask | b);
  }
}
assert.ok(known.has(2047));

let tapeTurns = 0, tapeDraws = 0, travelTurns = 0, emptyTrips = 0, simultaneous = 0;
const found = new Set(), orders = new Set();
const selected = [new Set(), new Set()], variants = [new Set(), new Set()];
function checkMob(i,p,t,s) {
  const mode = +(t === null);
  const result = encounter(i,p,t,s);
  if (Array.isArray(result)) {
    selected[mode].add(result[0]);
    variants[mode].add(result[1] * 2 + result[2]);
  }
  record(mode ? [4,i,p,s] : [3,i,p,t,s], result);
}
// Seed 1314 hits cache and event together even without an active exit.
const rateSeeds = [0,253,663,1314,1513,2646,709108652,3411497133,
  ...edges(1,[0.005]), ...edges(2,[0.0015]), ...edges(3,[0.0005]), ...edges(4,[0.0002,0.00022])];
const shiftSeeds = edges(1,[0,0.1,0.25,0.75,0.9,1]);
function variantsFor(slot) {
  const seeds = [...weights(slot,prefixWeights), ...edges(slot+1,[0.05])];
  const total = prefixWeights.reduce((a,b) => a+b, 0);
  let start = 0;
  for (const weight of prefixWeights) {
    // Keep the prefix word inside its interval and sample both role outcomes.
    const middle = Math.floor((start + weight/2) * 2**32 / total);
    const roles = new Set();
    for (let w = middle; w < middle + 4096 && roles.size < 2; w++) {
      const elite = ((Math.imul(w,1664525) + 1013904223) >>> 0) < 0.05 * 2**32;
      if (!roles.has(elite)) seeds.push(seedAt(slot,w));
      roles.add(elite);
    }
    start += weight;
  }
  return seeds;
}
const exploreVariants = variantsFor(3), travelVariants = variantsFor(2);
for (const i of scope) {
  const z = zones[i], full = z.turnsToExplore;
  const localMobs = mobs.filter(r => r.zoneId === z.id);
  const localNodes = resources.filter(r => r.zoneId === z.id);
  assert.deepEqual(new Set(localMobs.map(m => m.explorationTier)), new Set([1,2,3,4]));
  assert.ok(localNodes.length > 0);
  const adjacent = links(i).reduce((m,r) => m | bit(r.toId), 0);
  // One reachable discovery set per combination of known adjacent zones.
  const masks = new Map();
  for (const m of known) if (m & (1 << i)) masks.set(m & adjacent, m);
  const points = new Set([0,full-1,full]);
  for (const percent of [...Object.values(z.explorationTiers), ...links(i).map(r => r.explorationThreshold)]) {
    const p = full * percent / 100;
    if (p) for (const n of [p-1,p,p+1]) points.add(n);
  }
  for (const p of points) {
    const highest = unlocked(i,p);
    for (let t = 1; t <= 4; t++) {
      for (const spent of [0,1,99,100,2500,0xffffffff]) {
        record([1,i,p,t,spent], await advance(i,p,t,spent));
      }
      for (const s of t > highest ? [0] : shiftSeeds) checkMob(i,p,t,s);
    }
    const eligible = localMobs.filter(m => m.explorationTier <= highest);
    const pool = eligible.map(m => m.encounterWeight * (highest > 1 && m.explorationTier === highest ? 2 : 1));
    for (const s of weights(1,pool)) checkMob(i,p,null,s);

    for (const m of masks.values()) {
      const rate = exitRate(i,p,m);
      const seeds = new Set([42, ...edges(5,[rate ?? 0.0001]), ...edges(rate ? 6 : 5,[0.0001])]);
      if (p === 0 || p === full) for (const s of rateSeeds) seeds.add(s);
      for (const champion of [0,1]) {
        for (const seed of seeds) {
          const turns = seed === 42 ? 2500 : 100;
          const result = roll(i,p,m,champion,turns,seed);
          const [,used,...flags] = result;
          tapeTurns += turns;
          tapeDraws += used;
          const x = flags.findIndex(v => v & 16), e = flags.findIndex(v => v & 32);
          if (x >= 0 && e >= 0) orders.add(Math.sign(x-e));
          simultaneous += flags.filter(v => v & (v-1)).length;
          record([2,i,p,m,champion,turns,seed], result);
        }
      }
    }
  }
  for (const t of [1,2,3,4]) {
    const band = localMobs.filter(m => m.explorationTier === t);
    // At this unlock cap, an upward shift falls back to this same band.
    const cuts = weights(2,band.map(m => m.encounterWeight));
    for (const s of cuts) checkMob(i,full*(t-1)/4,t,s);
    for (const s of exploreVariants) checkMob(i,full,t,s);
  }
  for (const s of travelVariants) checkMob(i,full,null,s);
  for (let j = 1; j <= 256; j++) {
    const seed = Math.imul(j,0x9e3779b1) >>> 0;
    checkMob(i,full,1 + j%4,seed);
    checkMob(i,full,null,seed);
  }
  const nodeSeeds = new Set(weights(1,localNodes.map(n => n.discoveryWeight)));
  for (const n of localNodes) {
    const span = n.maxCapacity - n.minCapacity + 1;
    for (const s of edges(2,Array.from({length:span+1}, (_,j) => j/span))) nodeSeeds.add(s);
  }
  for (const s of nodeSeeds) {
    const result = await node(i,s);
    found.add(result[0]);
    record([6,i,s], result);
  }
  for (const t of [0,5,0xffffffff]) checkMob(i,full,t,0);
  record([2,i,full+1,2047,0,100,0], 'INVALID_STATE');
  record([3,i,full+1,1,0], 'INVALID_STATE');
  record([4,i,full+1,0], 'INVALID_STATE');
  for (const n of [0,99,2501,0xffffffff]) record([2,i,0,2047,0,n,0], roll(i,0,2047,0,n,0));
}

for (const n of new Set([0,1,2,599,600,...wild.map(i => zones[i].travelCost)])) {
  for (const s of [0,42,0xffffffff,...edges(1,[0,0.04,1]),...edges(n,[0.04])]) {
    const result = travel(n,s);
    travelTurns += n;
    if (n && result.length === 1) emptyTrips++;
    record([5,n,s], result);
  }
}
for (const n of [601,0xffffffff]) record([5,n,42], 'INVALID_TURNS');
for (const i of [0,7,11,0xffffffff]) {
  record([1,i,0,1,100], [0,0]);
  record([2,i,0,2047,0,100,0], 'INVALID_ZONE');
  record([3,i,0,1,0], 'INVALID_ZONE');
  record([4,i,0,0], 'INVALID_ZONE');
  record([6,i,0], 'INVALID_ZONE');
}
for (const m of [0,1,19,2048,0xffffffff]) record([2,1,0,m,0,100,0], 'INVALID_STATE');
record([2,2,0,3,0,100,0], 'INVALID_STATE');

const expectedIds = list => new Set(list.flatMap((r,id) => scope.some(i => zones[i].id === r.zoneId) ? [id] : []));
assert.deepEqual(found, expectedIds(resources));
for (const set of selected) assert.deepEqual(set, expectedIds(mobs));
assert.ok(emptyTrips && simultaneous);
if (!only) assert.equal(orders.size, 3);
for (const set of variants) assert.equal(set.size, 2 * prefixWeights.length);
const input = requests.join('\n') + '\n', output = responses.join('\n') + '\n';
if (probe !== '--reference-only') {
  const actual = execFileSync(probe, [], {input, encoding:'utf8', env:{}, timeout:120000, maxBuffer:64*1024**2});
  const lines = actual.split('\n');
  for (const [i,expected] of responses.entries()) {
    assert.equal(lines[i], expected, 'row ' + (i+1) + ' request [' + requests[i] + ']');
  }
  assert.equal(lines.length, responses.length+1);
  assert.equal(lines.at(-1), '');
}
const sha = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({revision, compared:probe !== '--reference-only', zones:scope.length,
  rows:requests.length, counts, tapeTurns, tapeDraws, simultaneous, oneShotOrders:orders.size,
  travelTurns, emptyTrips, resources:found.size, mobs:selected.map(s => s.size),
  prefixRolePairs:variants.map(s => s.size), input_sha256:sha(input), output_sha256:sha(output)}));
