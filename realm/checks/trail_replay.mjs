// Replay the six Forest Edge selectors as one stream of independent requests.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {tape, ambush, node, exit, site, cacheFamily, checkOutcomes} from './trail-reference.mjs';
const {definitions} = await import('../../prefixes/game.mjs');
const {getScaledZoneExitChance} = await import('../../exploration/game.mjs');

// Invert the campaign stream only to place draws around probability cuts.
// Include the successor for exact ties (the weighted picker uses <=).
function edges(draw, cuts) {
  const seeds = [];
  for (const cut of cuts) {
    const first = Math.ceil(cut * 2**32);
    for (let word of [first-1, first, first+1]) {
      if (word < 0 || word >= 2**32) continue;
      for (let i = 0; i < draw; i++) word = Math.imul(word - 1013904223, 4276115653) >>> 0;
      seeds.push(word);
    }
  }
  return seeds;
}

const rows = [];
const progressCases = [0, 7499, 7500, 11999, 12000, 14999, 15000, 15001,
  17999, 18000, 22499, 22500, 25000, 29999, 30000];
const masks = [0,1,2,3];
const common = [0,1,9,42,253,361,500,663,1000,1323,1513,1600,1770,1800,2000,2646,
  0x7fffffff,0x80000000,0xffffffff];
const varied = Array.from({length:512}, (_, i) => Math.imul(i+1, 0x9e3779b1) >>> 0);
const half = edges(1, [0,0.5,1]);
const rateSeeds = [
  ...edges(1, [0,0.005,1]), ...edges(2, [0.0015]), ...edges(3, [0.0005]),
  ...edges(4, [0.0002,0.00022]), ...edges(5, [0.0001]), ...edges(6, [0.0001]),
  709108652, 3411497133, 1513, 253,
];
for (const champion of [0,1]) {
  for (const known of [0,3]) {
    for (const seed of rateSeeds) rows.push([1,30000,known,champion,100,seed]);
  }
}
const prefixCuts = [100];
for (const {weight} of definitions) prefixCuts.push(prefixCuts.at(-1) + weight);
const ambushSeeds = [...common, ...edges(1, [0,0.1,0.25,0.75,0.9,1]),
  ...edges(2, [0,0.25,1/3,0.5,2/3,0.75,1]),
  ...edges(3, [0,...prefixCuts.map(w => w / prefixCuts.at(-1))]), ...edges(4, [0.05])];
for (const progress of progressCases) {
  const exitSeeds = edges(5, [getScaledZoneExitChance(0.0001, progress / 30000 * 100)]);
  for (const known of masks) {
    for (const seed of half) rows.push([4,progress,known,seed]);
    for (const champion of [0,1]) {
      for (const seed of exitSeeds) rows.push([1,progress,known,champion,100,seed]);
      rows.push([1,progress,known,champion,2500,42]);
    }
  }
  for (let tier = 1; tier <= 4 && (tier-1)*7500 <= progress; tier++) {
    for (const seed of ambushSeeds) rows.push([2,progress,tier,seed]);
  }
}
// Both orders of exit and event, a simultaneous pair, and an exit roll
// before any neighbor is eligible. The fifth draw changes duty at mask 3.
rows.push([1,29999,1,0,100,663], [1,25000,2,0,100,2646], [1,0,0,0,100,253],
  [1,0,3,0,100,253], [1,0,0,0,100,0], [1,0,0,0,100,1513]);
for (const [i, seed] of varied.entries()) {
  rows.push([1,progressCases[i % progressCases.length],i % 4,(i >> 2) & 1,100 + seed % 2401,seed]);
  rows.push([2,30000,1+i%4,seed]);
}
for (const seed of [...common,...varied,...edges(1, [0,1/3,2/3,1]),
  ...edges(2, Array.from({length:67}, (_, i) => i/66))]) rows.push([3,seed]);

const familySeeds = edges(1, [0,110/200,110/280,200/280,1]);
const siteSeeds = new Set([...common,...varied,...familySeeds,...edges(2, [0.5]),
  ...edges(3, [1/3,2/3]), ...edges(4, [0.1,1/3,2/3]), ...edges(5, [0.1]),
  ...Array.from({length:27}, (_, i) => i)]);
for (const seed of siteSeeds) {
  rows.push([6,seed]);
  for (let tier = 1; tier <= 4; tier++) rows.push([5,tier,seed]);
}
const repeated = [[1,22500,0,0,2500,42], [2,7500,1,1800], [3,42], [4,18000,0,42],
  [5,4,3], [6,1800], [5,1,2], [1,0,3,1,100,253]];
rows.push(...repeated, ...repeated);

const operations = [null, tape, ambush, node, exit, site, cacheFamily];
const fields = [null, ['endSeed','used'], ['mob','prefix','elite','endSeed'],
  ['kind','capacity','endSeed'], ['updatedMask','endSeed'], ['family','size','count','endSeed'],
  ['family','endSeed']];
const slotFields = ['mob','role','prefix','room'];
const u32 = x => (x >>> 0) === x;
const counts = {};
const orders = new Set(), layouts = new Set(), prefixes = new Set(), mobs = new Set();
const roles = new Set(), sitePrefixes = new Set(), capacities = new Set(), kinds = new Set();
let turns = 0, draws = 0, simultaneous = 0, empty = 0, slots = 0;
let cache, previousSite;
function validate([op, a, b, , n], words) {
  assert.ok(words.every(u32));
  assert.equal(words.length, fields[op].length + (op === 1 ? n : op === 5 ? words[2]*4 : 0));
  if (op === 1) {
    const [,used,...tapeMasks] = words;
    let expectedDraws = 4*n;
    const hits = [];
    for (const bit of [16,32]) {
      const first = tapeMasks.findIndex(mask => mask & bit);
      if (bit === 16 && b === 3) assert.equal(first, -1);
      else expectedDraws += first < 0 ? n : first+1;
      if (first >= 0) assert.ok(!tapeMasks.slice(first+1).some(mask => mask & bit));
      hits.push(first);
    }
    if (!hits.includes(-1)) orders.add(Math.sign(hits[0] - hits[1]));
    assert.equal(used, expectedDraws);
    turns += n;
    draws += used;
    simultaneous += tapeMasks.filter(mask => mask & (mask-1)).length;
    if (!tapeMasks.some(Boolean)) empty++;
  } else if (op === 2) {
    mobs.add(words[0]);
    prefixes.add(words[1]);
    roles.add(words[2]);
  } else if (op === 3) {
    assert.ok(words[0] < 3 && words[1] >= 15 && words[1] <= 80);
    kinds.add(words[0]);
    capacities.add(words[1]);
  } else if (op === 4) {
    const added = words[0] ^ b;
    assert.equal(added & b, 0);
    assert.ok(added === 0 || (added === 1 && a >= 12000) || (added === 2 && a >= 18000));
    assert.equal(added === 0, (a < 12000 || !!(b & 1)) && (a < 18000 || !!(b & 2)));
  } else if (op === 6) {
    cache = {seed:a, family:words[0]};
  } else {
    const [family,size,count,endSeed] = words;
    if (a === 1) assert.ok(family < 2);
    if (a > 1 && cache?.seed === b) assert.equal(family, cache.family);
    const rooms = Array(size+1).fill(0);
    const structure = [size,count,endSeed];
    let last = 1;
    for (let i = 4; i < words.length; i += 4) {
      const [,role,prefix,room] = words.slice(i, i+4);
      assert.ok(role <= 1 && room >= last && room <= rooms.length);
      rooms[room-1]++;
      last = room;
      sitePrefixes.add(prefix);
      structure.push(role,prefix,room);
    }
    if (previousSite?.seed === b) assert.deepEqual(structure, previousSite.structure);
    previousSite = {seed:b, structure};
    assert.ok(rooms.every(c => c >= 2+size && c <= 4+size));
    layouts.add(rooms.join(','));
    slots += count;
  }
}

function compare(i, want, got) {
  if (want === got) return;
  const expected = want.split('\t'), actual = got?.split('\t') ?? [];
  let j = 0;
  while (expected[j] === actual[j]) j++;
  const op = rows[i][0];
  const k = j - 1 - fields[op].length;
  const field = j === 0 ? 'status' : expected[j] === undefined ? 'extra field ' + j
    : k < 0 ? fields[op][j-1] : op === 1 ? 'turn ' + (k+1) + ' mask'
    : 'slot ' + Math.floor(k/4) + ' ' + slotFields[k%4];
  const show = x => x === undefined ? '<missing>' : JSON.stringify(x);
  throw Error(`row ${i+1} [${rows[i].join(' ')}] ${field} expected ${show(expected[j])} actual ${show(actual[j])}`);
}

const requests = rows.map(row => {
  assert.ok(row.length <= 9 && row.every(u32));
  return row.join(' ') + '\n';
}).join('');
const probe = process.argv[2] ?? 'bazel-bin/realm/trail/probe/probe';
const actual = probe === '--reference-only' ? null : execFileSync(probe, [], {
  input:requests, env:{}, encoding:'utf8', timeout:60000, maxBuffer:64*1024**2,
}).split('\n');
const output = createHash('sha256');
const repeats = new Map();
for (const [i, row] of rows.entries()) {
  const [op,...args] = row;
  const run = operations[op];
  const words = run(...args);
  validate(row, words);
  counts[run.name] = (counts[run.name] ?? 0) + 1;
  const line = 'OK\t' + words.join('\t');
  if (actual) compare(i, line, actual[i]);
  if (repeats.has(row)) compare(i, repeats.get(row), line);
  if (i >= rows.length - 2*repeated.length) repeats.set(row, line);
  output.update(line + '\n');
  if (i % 512 === 511) await checkOutcomes();
}
await checkOutcomes();
if (actual && actual.length === rows.length) {
  throw Error(`row ${rows.length} [${rows.at(-1).join(' ')}] expected newline actual <EOF>`);
}
if (actual && (actual.length !== rows.length+1 || actual.at(-1) !== '')) {
  throw Error(`row ${rows.length+1} [no input] expected <EOF> actual ${JSON.stringify(actual[rows.length])}`);
}
assert.ok(empty && simultaneous);
assert.deepEqual([orders.size, layouts.size, mobs.size, prefixes.size, roles.size,
  sitePrefixes.size, kinds.size, capacities.size], [3,12,11,11,2,11,3,66]);
console.log(JSON.stringify({revision, rows:rows.length, counts, turns, tapeDraws:draws,
  emptyTapes:empty, simultaneousTurns:simultaneous,
  slots, layouts:layouts.size, input_sha256:createHash('sha256').update(requests).digest('hex'),
  output_sha256:output.digest('hex')}));
