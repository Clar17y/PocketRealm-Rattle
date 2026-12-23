// Node 24. Usage: node realm/checks/fortune_replay.mjs [PROBE | --reference-only] [--game PATH] [--smoke]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './fortune-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, smoke:{type:'boolean'}, 'reference-only':{type:'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/fortune/probe/probe';
const original = Math.random;
const {rarity, grant} = await fixture(values.game);
const input = [], expected = [];
function record(luck, word, rank) {
  assert.ok([luck, word, rank].every(x => x === (x >>> 0)));
  assert.ok(luck > 104 ? rank === 0 : rank >= 1 && rank <= 5);
  if (luck === 0) {
    const bucket = Math.floor(word / 2**32 * 101);
    assert.equal(rank, 1 + [50, 80, 95, 100].filter(cut => bucket >= cut).length);
  }
  input.push(luck + ' ' + word);
  expected.push(String(rank));
}

// Locate transitions using only the exported TS helper. No estimate of
// a threshold or its rounding enters the requests or expected answers.
async function boundary(luck, rank) {
  let low = 0, high = 0xffffffff;
  while (low + 1 < high) {
    const mid = Math.floor((low + high) / 2);
    if (await rarity(luck, mid) <= rank) low = mid;
    else high = mid;
  }
  const before = await rarity(luck, low), after = await rarity(luck, high);
  assert.deepEqual([before, after], [rank, rank + 1]);
  record(luck, low, before);
  record(luck, high, after);
}

// Both seeds give two gem picks. Word four hits for 11 and misses for 0.
// The miss only triggers a zone recipe when neither gem was credited.
function stream(seed) {
  return Array.from({length:6}, () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed;
  });
}
const family = stream(11), fallback = stream(0);
assert.deepEqual([family.at(-1), fallback.at(-1)], [3636235385, 2670642822]);
const levels = values.smoke ? [0, 1, 57, 58, 89, 90, 91, 99, 100, 101, 104]
  : Array.from({length:105}, (_, i) => i);
for (const luck of levels) {
  for (const word of [0, 0xffffffff]) {
    const rank = await rarity(luck, word);
    assert.equal(rank, word === 0 ? 1 : 5);
    record(luck, word, rank);
  }
  for (let rank = 1; rank <= 4; rank++) await boundary(luck, rank);
  for (const slots of [2, 1, 0]) {
    record(luck, family.at(-1), await grant(luck, family, slots, 'family'));
  }
  record(luck, fallback.at(-1), await grant(luck, fallback, 0, 'fallback'));
  await grant(luck, fallback.slice(0, 4), 1, null);
}
// Complete Forest Edge journeys in build_restart.py keep these exact
// final draws while raising Luck between zero and the local maximum.
for (const [word, low, high] of [[3823185702, 3, 4], [551264756, 1, 2]]) {
  assert.equal(await rarity(0, word), low);
  assert.equal(await rarity(99, word), high);
}
assert.equal(Math.random, original);
for (const luck of [105, 0xffffffff]) {
  for (const word of [0, 0xffffffff]) record(luck, word, 0);
}

const requests = input.join('\n') + '\n', answers = expected.join('\n') + '\n';
if (!values['reference-only']) {
  const actual = execFileSync(probe, [], {
    input:requests, encoding:'utf8', env:{}, timeout:30000,
  }).split('\n');
  for (const [i, answer] of expected.entries()) {
    assert.equal(actual[i], answer, 'Mismatch at row ' + (i + 1) + ' [' + input[i] + ']');
  }
  assert.equal(actual.length, expected.length + 1);
  assert.equal(actual.at(-1), '');
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({revision, smoke:!!values.smoke, compared:!values['reference-only'],
  rows:input.length, luckValues:levels.length, boundaryPairs:4*levels.length,
  cacheCalls:5*levels.length, input_sha256:hash(requests), output_sha256:hash(answers)}));
