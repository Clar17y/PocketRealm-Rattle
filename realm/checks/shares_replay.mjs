// Node 24. node realm/checks/shares_replay.mjs BINARY|--reference-only [--game PATH]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared} from '../../inventory/pinned.mjs';

const {values, positionals} = parseArgs({allowPositionals: true, options: {
  game: {type: 'string'}, 'reference-only': {type: 'boolean'},
}});
const reference = !!values['reference-only'];
assert.equal(positionals.length, reference ? 0 : 1, 'Expected BINARY or --reference-only');
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const hash = data => createHash('sha256').update(data).digest('hex');

// Load the actual weight and bind just the service function, with no DB imports.
const source = pinned(game, {shared}, {});
const {COMBAT_CONSTANTS} = await import(source.urls.shared).finally(source.close);
assert.equal(COMBAT_CONSTANTS.RESOURCE_XP_WEIGHT, 0.5);
const path = 'apps/api/src/services/combatOrchestrationService.ts';
const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
const serviceHash = hash(bytes);
assert.equal(serviceHash, '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed');
const section = bytes.toString().match(/^export (async function splitAndGrantXp\([\s\S]*?^})/m);
assert.ok(section);
const bind = compileFunction('"use strict";\n' + stripTypeScriptTypes(section[1]) + '\nreturn splitAndGrantXp;',
  ['COMBAT_CONSTANTS', 'grantSkillXp']);

const names = ['melee', 'ranged', 'magic'];
const stats = ([melee, ranged, magic]) => ({melee, ranged, magic});
const input = [], expected = [];
const grants = createHash('sha256');
const counts = {fallback: 0, single: 0, mixed: 0, topTies: 0, zeroXp: 0, grants: 0, zeroGrants: 0};
async function record(xp, fallback, damage, cost) {
  const calls = [];
  const split = bind(COMBAT_CONSTANTS, async (player, skill, raw) => {
    assert.equal(player, 'fixture');
    assert.ok(Number.isInteger(raw) && raw >= 0 && raw <= xp);
    calls.push([skill, raw]);
    return {skill, raw};
  });
  const result = await split('fixture', xp, names[fallback], stats(damage), stats(cost), undefined);
  assert.deepEqual(result, calls.map(([skill, raw]) => ({skill, raw})));
  const weights = damage.map((d, i) => 2 * d + cost[i]);
  const contributors = names.filter((_, i) => weights[i] > 0);
  if (contributors.length < 2) {
    counts[contributors.length ? 'single' : 'fallback']++;
    assert.deepEqual(calls, [[contributors[0] ?? names[fallback], xp]]);
  } else {
    counts.mixed++;
    if (weights.filter(w => w === Math.max(...weights)).length > 1) counts.topTies++;
    let previous = -1;
    for (const [skill, raw] of calls) {
      const index = contributors.indexOf(skill);
      assert.ok(index > previous && raw > 0);
      previous = index;
    }
  }
  counts.zeroXp += Number(xp === 0);
  counts.grants += calls.length;
  counts.zeroGrants += calls.filter(([, raw]) => raw === 0).length;
  grants.update(JSON.stringify(calls) + '\n');
  const shares = [0, 0, 0];
  for (const [skill, raw] of calls) shares[names.indexOf(skill)] = raw;
  assert.equal(shares[0] + shares[1] + shares[2], xp);
  input.push([xp, fallback, ...damage, ...cost].join(' '));
  expected.push(['OK', ...shares].join('\t'));
  return shares;
}

const max = 0xffffffff, limit = 1_000_000_000, zero = [0, 0, 0];
// All placements of ties, half-point costs, absent skills and maximum words.
function triples(values) {
  return values.flatMap(a => values.flatMap(b => values.map(c => [a, b, c])));
}
const damages = triples([0, 1, max]), costs = triples([0, 1, 2, max]);
for (const damage of damages) for (const cost of costs) {
  for (const xp of [0, 1, 2, 7, limit]) for (const fallback of names.keys()) {
    await record(xp, fallback, damage, cost);
  }
}
const grid = input.length;
// The rounded product loses a point on all three floors. The next example
// rounds a quotient up across the floor boundary on a non-winning skill.
assert.deepEqual(await record(limit - 1, 1, Array(3).fill(2_499_999_520), zero),
  [333_333_335, 333_333_332, 333_333_332]);
assert.deepEqual(await record(limit, 0, [714_285_716, 4_285_714_291, 0], zero),
  [142_857_143, 857_142_857, 0]);

let seed = 0x4137fe23;
const word = () => seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
const random = 4096;
for (let i = 0; i < random; i++) {
  await record(word() % (limit + 1), word() % 3, [word(), word(), word()], [word(), word(), word()]);
}
const originalRows = input.length;
// Local input guards have no corresponding service request.
for (const xp of [limit + 1, max]) {
  input.push([xp, 0, ...zero, ...zero].join(' '));
  expected.push('ERR\tINVALID_XP');
}
for (const fallback of [3, max]) {
  input.push([limit, fallback, max, max, max, ...zero].join(' '));
  expected.push('ERR\tINVALID_SKILL');
}
assert.equal(new Set(input).size, input.length);
const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
if (!reference) {
  const actual = execFileSync(positionals[0], [], {input: requests, encoding: 'utf8',
    env: {}, timeout: 90000, maxBuffer: 16 * 1024 ** 2}).split('\n');
  for (const [i, row] of expected.entries()) {
    assert.equal(actual[i], row, 'Mismatch at row ' + (i + 1) + ' [' + input[i] + ']');
  }
  assert.equal(actual.length, input.length + 1);
  assert.equal(actual.at(-1), '');
}
console.log(JSON.stringify({revision, compared: !reference, rows: input.length, originalRows,
  localRows: input.length - originalRows, grid, random, ...counts, service_sha256: serviceHash,
  input_sha256: hash(requests), output_sha256: hash(responses), grants_sha256: grants.digest('hex')}));
