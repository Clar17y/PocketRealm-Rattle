// Produce the entire original-service transcript before starting the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {chest, stacks} from './coffer-reference.mjs';

const probe = process.argv[2];
if (!probe || process.argv.length !== 3) throw Error('Usage: node realm/checks/coffer_replay.mjs PROBE|--reference-only');
const fields = ['status', 'finalSeed', 'materialRolls', 'recipe', 'gear', ...stacks];
const input = [], expected = [];
const recipes = Array(5).fill(0), gear = Array(5).fill(0);
const stackHits = stacks.map(() => 0), materialRolls = {}, eliteKills = Array(11).fill(0);
const familyCodes = [[1], [2], [3, 4]];
const u32 = x => (x >>> 0) === x;

const originalRandom = Math.random;
for (const [index, value] of [[0,3], [1,0], [1,3], [2,0], [2,2], [3,11], [4,16], [5,-1], [5,2**32]]) {
  const args = [0, 1, 1, 0, 0, 0];
  args[index] = value;
  await assert.rejects(chest(...args), {code:'ERR_ASSERTION'});
}

// Invert only to position random words around selection and quantity cuts.
function edges(draw, cuts) {
  const seeds = [];
  for (const cut of cuts) {
    const first = Math.ceil(cut * 2**32);
    for (let seed of [first-1, first]) {
      if (!u32(seed)) continue;
      for (let i = 0; i < draw; i++) seed = Math.imul(seed - 1013904223, 4276115653) >>> 0;
      seeds.push(seed);
    }
  }
  return seeds;
}
const quantities = [0, 1/5, 1/3, 2/5, 1/2, 3/5, 2/3, 4/5, 1];
const seeds = new Set([0, 1, 42, 0x7fffffff, 0x80000000, 0xffffffff,
  ...Array.from({length:128}, (_, i) => Math.imul(i+1, 0x9e3779b1) >>> 0),
  ...edges(1, [0, 1/3, 1/2, 2/3, 1]),
  ...edges(2, [0, 7/13, 1]), ...edges(3, quantities),
  ...edges(4, [0, 7/13, 7/18, 13/18, 3/5, 1]), ...edges(5, quantities),
]);

// Each pair of [elite, seed] inputs places the last passing and first
// failing word at the actual recipe or gear check. Both rolls pass for
// the final seed, so learning every family recipe exposes the gear path.
const layouts = [
  {rooms:1, automatic:1, recipe:[[0,2674347303], [0,137430680]],
    item:[[0,2769428098], [0,15510135]], both:3521},
  // First room expired. Retain the two-room tier with only half the bonus.
  {rooms:2, automatic:1, recipe:[[2,3311298470], [1,2582783425]],
    item:[[1,2712453414], [0,2396922491]], both:5160},
  {rooms:2, automatic:2, recipe:[[0,1547987230], [0,1561954183]],
    item:[[0,3985783499], [0,800983016]], both:2253},
];

const branches = [];
for (const {rooms, automatic, recipe, item, both} of layouts) {
  for (const [family, codes] of familyCodes.entries()) {
    const stats = {family, rooms, automatic, rows:0, unlock:0, item:0, pairedFallbackItems:0};
    branches.push(stats);
    async function record(elite, known, seed) {
      const args = [family, rooms, automatic, elite, known, seed];
      const words = await chest(...args);
      const request = [2, ...args].join(' ');
      assert.ok(words.length + 1 === fields.length && words.every(u32), request);
      const [, rolls, learned, awarded, ...counts] = words;
      assert.ok(!learned || (codes.includes(learned) && !(known & (1 << (learned-1)))), request);
      assert.ok(!awarded || (!learned && codes.includes(awarded)), request);
      // Seed filtering excludes ambient resources. Common chests can
      // grant only signature stacks, including the extra elite signatures.
      assert.ok(counts.slice(5, 11).every(x => x === 0), request);
      if (rooms === 1) {
        assert.equal(counts[11], 0, request);
        if (family === 2) assert.equal(counts[4], 0, request);
      }
      assert.ok(counts.slice(0, 5).some(x => x > 0), request);
      input.push(request);
      expected.push(['OK', ...words].join('\t'));
      stats.rows++;
      if (learned) stats.unlock++;
      if (awarded) stats.item++;
      recipes[learned]++;
      gear[awarded]++;
      eliteKills[elite]++;
      materialRolls[rolls] = (materialRolls[rolls] ?? 0) + 1;
      counts.forEach((n, i) => { if (n) stackHits[i]++; });
      return words;
    }

    let mask = 0;
    for (const seed of seeds) {
      let previous = 0;
      for (let elite = 0; elite <= 10; elite++) {
        const words = await record(elite, mask, seed);
        assert.ok(words[1] >= previous);
        previous = words[1];
        if (seed === 42) assert.deepEqual(await chest(family, rooms, automatic, elite, mask, seed), words);
      }
      mask = (mask + 1) & 15;
    }
    for (const [column, pair] of [[2, recipe], [3, item]]) {
      for (const [i, [elite, seed]] of pair.entries()) {
        const words = await record(elite, 0, seed);
        assert.equal(!!words[column], i === 0, input.at(-1));
      }
    }
    const [elite, seed] = recipe[0];
    assert.deepEqual((await record(elite, 15, seed)).slice(2, 4), [0, 0]);
    for (let known = 0; known < 16; known++) {
      const [, , learned, awarded] = await record(0, known, both);
      const unknown = codes.filter(c => !(known & (1 << (c-1))));
      if (unknown.length) assert.ok(unknown.includes(learned), input.at(-1));
      else {
        assert.ok(awarded, input.at(-1));
        stats.pairedFallbackItems++;
      }
    }
  }
}
assert.equal(Math.random, originalRandom);
for (const hits of [recipes, gear, eliteKills, stackHits.slice(0, 5), stackHits.slice(11)]) {
  assert.ok(hits.every(n => n > 0));
}

const requests = input.join('\n') + '\n';
const responses = expected.join('\n') + '\n';
function mismatch(i, field, want, got) {
  const show = value => value === undefined ? '<missing>' : JSON.stringify(value);
  throw Error(`row ${i+1} [${input[i] ?? 'no input'}] ${field} expected ${show(want)} actual ${show(got)}`);
}
if (probe !== '--reference-only') {
  const actual = execFileSync(probe, [], {
    input:requests, env:{}, encoding:'utf8', timeout:60000, maxBuffer:4*1024**2,
  }).split('\n');
  for (const [i, line] of expected.entries()) {
    if (actual[i] === line) continue;
    const want = line.split('\t'), got = actual[i]?.split('\t') ?? [];
    let j = 0;
    while (want[j] === got[j]) j++;
    mismatch(i, fields[j] ?? 'extra field ' + j, want[j], got[j]);
  }
  if (actual.length === input.length) mismatch(input.length-1, 'line ending', '\n', undefined);
  if (actual.length !== input.length+1 || actual.at(-1) !== '') {
    mismatch(input.length, 'extra row', '<EOF>', actual[input.length]);
  }
}
const sha256 = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({revision, rows:input.length, branches, recipes, gear, materialRolls, eliteKills,
  stackHits:Object.fromEntries(stacks.map((name, i) => [name, stackHits[i]])),
  input_sha256:sha256(requests), output_sha256:sha256(responses)}));
