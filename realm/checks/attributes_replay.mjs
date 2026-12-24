// Node 24. Usage: node realm/checks/attributes_replay.mjs [PROBE | --reference-only] [--game PATH] [--smoke]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './attributes-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals: true, options: {
  game: {type: 'string'}, smoke: {type: 'boolean'}, 'reference-only': {type: 'boolean'},
}});
assert.ok(positionals.length <= 1 && !(positionals.length && values['reference-only']));
const probe = positionals[0] ?? 'bazel-bin/realm/attributes/probe/probe';
const f = await fixture(values.game);
const input = [], expected = [];
const uint = x => x === (x >>> 0);
function record(row, answer) {
  assert.ok(row.every(uint));
  assert.ok(answer[0] === 'OK' ? answer.slice(1).every(uint) :
    answer[0] === 'ERR' && answer.length === 2 && typeof answer[1] === 'string');
  input.push(row.join(' '));
  expected.push(answer.join('\t'));
}

const {starter} = f;
assert.deepEqual(starter, [5, 0, 0, 0, 0, 0]);
record([4], ['OK', ...starter]);
const profiles = [starter];
let grants = 0, refused = 0;
async function spend(stats, balance, attr, quantity) {
  const answer = await f.allocate(stats, balance, attr, quantity);
  record([1, ...stats, balance, attr, quantity], answer);
  if (quantity === 0 || quantity > balance) {
    assert.deepEqual(answer, ['ERR', quantity === 0 ? 'INVALID_POINTS' : 'INSUFFICIENT_ATTRIBUTE_POINTS']);
    refused++;
    return;
  }
  assert.equal(answer[0], 'OK');
  grants++;
  return [answer.slice(1, 7), answer[7]];
}

// Use actual allocation results as the next service inputs and combat profiles.
for (let attr = 0; attr < 6; attr++) {
  await spend(starter, 0, attr, 1);
  await spend(starter, 1, attr, 0);
  await spend(starter, 1, attr, 2);
  await spend(starter, 99, attr, 0xffffffff);
  for (const points of [1, 99]) {
    const [stats, left] = await spend(starter, points, attr, points);
    profiles.push(stats);
    await spend(stats, left, attr, points);
  }
}
for (const plan of [
  [[0, 94], [0, 1], [0, 1], [0, 3]],
  [[0, 10], [1, 20], [2, 13], [3, 23], [4, 13], [5, 9], [5, 1], [5, 1], [5, 9]],
]) {
  let stats = starter, balance = 99;
  for (const [attr, quantity] of plan) {
    await spend(stats, balance, attr, balance + quantity);
    [stats, balance] = await spend(stats, balance, attr, quantity);
    if (balance || attr !== 0) profiles.push(stats); // 104 vitality already covered above.
  }
  assert.equal(balance, 0);
}
assert.deepEqual(profiles.at(-1), [15, 20, 13, 23, 13, 20]);
assert.equal(new Set(profiles.map(s => s.join())).size, profiles.length);

const levels = values.smoke ? [1, 7, 8, 99, 100] : Array.from({length: 100}, (_, i) => i + 1);
const masks = Array.from({length: 16}, (_, i) => i);
let maxima = 0, combatants = 0;
for (const stats of profiles) {
  for (const mask of masks) {
    const cap = f.maximum(stats, mask);
    record([3, ...stats, mask], ['OK', 1, cap]);
    maxima++;
    for (const level of levels) {
      for (const hp of new Set([1, 125, cap])) {
        record([2, ...stats, hp, level, mask], f.combat(stats, hp, level, mask));
        combatants++;
      }
    }
  }
}

// These are local domain guards, outside the typed original service calls.
const originalRows = input.length - 1; // starter is also local
for (const attr of [6, 0xffffffff]) record([1, ...starter, 1, attr, 1], ['ERR', 'INVALID_ATTRIBUTE']);
for (const balance of [100, 0xffffffff]) record([1, ...starter, balance, 0, 1], ['ERR', 'INVALID_STATE']);
record([1, ...profiles.at(-1), 1, 5, 1], ['ERR', 'INVALID_STATE']);
for (const stats of [[4, 1, 0, 0, 0, 0], [105, 0, 0, 0, 0, 0], [5, 50, 0, 0, 50, 0],
  [5, 0xffffffff, 0, 0, 0, 1]]) {
  record([1, ...stats, 1, 1, 1], ['ERR', 'INVALID_STATE']);
  record([2, ...stats, 1, 1, 0], ['ERR', 'INVALID_STATE']);
  record([3, ...stats, 15], ['OK', 0, 0]);
}
for (const mask of [16, 0xffffffff]) {
  record([3, ...starter, mask], ['OK', 1, 0]);
  record([2, ...starter, 1, 1, mask], ['ERR', 'invalid equipment']);
}
for (const [hp, level] of [[0, 1], [126, 1], [1, 0], [1, 101], [0xffffffff, 1]]) {
  record([2, ...starter, hp, level, 0], ['ERR', 'invalid combat stats']);
}
assert.equal(new Set(input).size, input.length);

// Freeze the transcript before the probe sees any requests.
const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
if (!values['reference-only']) {
  const actual = execFileSync(probe, [], {env: {}, input: requests, encoding: 'utf8',
    timeout: 90000, maxBuffer: 16 * 1024 ** 2}).split('\n');
  for (const [i, line] of expected.entries()) {
    assert.equal(actual[i], line, 'Mismatch at row ' + (i + 1) + ' [' + input[i] + ']');
  }
  assert.equal(actual.length, input.length + 1);
  assert.equal(actual.at(-1), '');
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({revision, smoke: !!values.smoke, compared: !values['reference-only'],
  rows: input.length, originalRows, localRows: input.length - originalRows,
  grants, refused, profiles: profiles.length, levels: levels.length, masks: masks.length, maxima, combatants,
  input_sha256: hash(requests), output_sha256: hash(responses)}));
