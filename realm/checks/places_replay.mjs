// Node 24. Generate the expected transcript independently of the probe.
// --smoke checks a short reference sample without a native executable.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {wild, eligible, discover, event} from './places-reference.mjs';

const probe = process.argv[2] ?? 'bazel-bin/realm/places/probe/probe';
const smoke = probe === '--smoke';
const requests = [], expected = [];
const mobs = new Set(), families = new Set(), bosses = new Set(), events = new Set();
const prefixes = new Set(), roles = new Set(), counts = new Set(), layouts = new Set();
let sites = 0, slots = 0, eventRows = 0, draws = 0;
const hash = s => createHash('sha256').update(s).digest('hex');

function record(request, result) {
  requests.push(request.join(' '));
  expected.push(Array.isArray(result) ? ['OK', ...result].join('\t') : 'ERR\t' + result);
}

// Invert the campaign generator to put adjacent words at specific draws.
// Family ties use <= while size, tier, promotion and boss checks use <.
function edges(draw, cuts) {
  const seeds = [];
  for (const cut of cuts) {
    const first = Math.ceil(cut * 2**32);
    for (let word of [first-1, first, first+1]) {
      if (word < 0 || word >= 2**32) continue;
      for (let i = 0; i < draw; i++) word = Math.imul(word-1013904223, 4276115653) >>> 0;
      seeds.push(word);
    }
  }
  return seeds;
}

const varied = Array.from({length:smoke ? 24 : 256}, (_,i) => Math.imul(i, 0x9e3779b1) >>> 0);
const common = [...varied, 1, 18, 41, 129, 294, 636, 735, 1000, 1323, 1800, 2000, 4625, 0xffffffff];
// The closest reachable promotion words around 35% in the seeded layouts.
const promotion = new Map([[3265882578, [3,17]], [1639196588, [10,23]], [1595726342, [3,23]]]);
const siteSeeds = [...common, ...promotion.keys()];
if (!smoke) {
  for (let i = 2; i <= 7; i++) siteSeeds.push(...edges(i, [0,0.1,0.25,1/3,0.5,2/3,0.75,1]));
  for (let i = 8; i <= 28; i++) siteSeeds.push(...edges(i, [0.1,0.25,0.35,0.5,0.75,0.9]));
}
const eventSeeds = new Set([...common, ...edges(1, [0,0.05,1]),
  ...edges(2, Array.from({length:11}, (_,i) => i/10))]);

for (const zone of wild) {
  for (let tier = 1; tier <= 4; tier++) {
    const links = eligible(zone, tier);
    const total = links.reduce((n, l) => n + l.weight, 0);
    let sum = 0;
    const cuts = [0, ...links.map(l => (sum += l.weight)/total)];
    const observed = new Set();
    for (const seed of new Set([...siteSeeds, ...edges(1, cuts)])) {
      const s = await discover(zone, tier, seed);
      const link = links.find(l => l.family === s.family);
      assert.ok(link && s.size >= link.min && s.size <= link.max);
      const n = s.slots.length;
      const rooms = s.slots.at(-1)[3];
      assert.ok(s.size === 2 ? rooms === 3 || rooms === 4 : rooms === s.size + 1);
      const layout = Array(rooms).fill(0);
      let last = 0, elite = 0;
      for (const [i, [mob,role,prefix,room]] of s.slots.entries()) {
        assert.ok(room > 0 && room >= last && room <= last + 1);
        if (role === 2) assert.ok(i === n-1 && s.size === 2);
        if (role === 1) elite++;
        last = room;
        layout[room-1]++;
        mobs.add(mob);
        roles.add(role);
        prefixes.add(prefix);
      }
      for (const k of layout) assert.ok(k >= [2,3,2][s.size] && k <= [4,5,5][s.size]);
      if (rooms === 4) assert.ok(elite >= 2);
      if (rooms >= 3) {
        assert.ok(s.slots.some(m => m[3] === rooms && m[1] === 1));
        assert.equal(s.slots.at(-1)[1] === 2, s.draws[3+rooms+n] < 0.35);
      }
      const edge = promotion.get(seed);
      if (edge && edge[0] === zone) {
        assert.equal(edge[1], 4+rooms+n);
        assert.ok(Math.abs(s.draws[edge[1]-1]-0.35) < 2/2**32);
      }
      layouts.add(layout.join(','));
      observed.add(s.family*3 + s.size);
      families.add(s.family);
      counts.add(n);
      sites++;
      slots += n;
      draws += s.draws.length;
      record([1, zone, tier, seed], [s.family, s.size, n, s.seed, ...s.slots.flat()]);
    }
    if (!smoke) {
      for (const {family, min, max} of links) {
        for (let size = min; size <= max; size++) assert.ok(observed.has(family*3+size));
      }
    }
  }

  for (const seed of eventSeeds) {
    const occupied = await event(zone, false, seed);
    const free = await event(zone, true, seed);
    assert.equal(free[1], occupied[1]);
    assert.ok(occupied[0] < 10);
    events.add(occupied[0]);
    if (free[0] >= 10) bosses.add(zone + '/' + (free[0]-10));
    else assert.deepEqual(free, occupied);
    record([2, zone, 0, seed], occupied);
    record([2, zone, 1, seed], free);
    eventRows += 2;
    draws += 4;
  }
}
for (const zone of [0,7,11,0xffffffff]) {
  record([1, zone, 1, 0], 'INVALID_ZONE');
  for (const available of [0,1]) record([2, zone, available, 2000], 'INVALID_ZONE');
}
for (const tier of [0,5,0xffffffff]) record([1, 1, tier, 0], 'INVALID_TIER');
record([2, 2, 2, 0], 'bad query');

assert.deepEqual([families.size, mobs.size, prefixes.size, roles.size, events.size], [19,107,11,3,10]);
assert.deepEqual([...bosses].sort(), ['2/14','4/26','6/14']);
assert.ok(counts.has(2) && counts.has(20));
const input = requests.join('\n')+'\n';
const output = expected.join('\n')+'\n';
const compare = !smoke && probe !== '--reference-only';
if (compare) {
  const actual = execFileSync(probe, [], {
    input, encoding:'utf8', env:{}, timeout:60000, maxBuffer:32*1024**2,
  }).split('\n');
  assert.equal(actual.length, expected.length+1);
  assert.equal(actual.at(-1), '');
  for (const [i,line] of expected.entries()) {
    assert.equal(actual[i], line, 'row ' + (i+1) + ' [' + requests[i] + ']');
  }
}
console.log(JSON.stringify({revision, smoke, compared:compare, rows:requests.length, sites, slots,
  eventRows, draws, families:families.size, mobs:mobs.size, layouts:layouts.size,
  bosses:[...bosses].sort(), input_sha256:hash(input), output_sha256:hash(output)}));
