// Node 24. node realm/checks/birth_replay.mjs [PROBE | --reference-only] [--game PATH] [--smoke]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './birth-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, smoke:{type:'boolean'}, 'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'], smoke = !!values.smoke;
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/arrival/probe/probe';
const {start, points, allocate, kits, snapshot} = await fixture(values.game);
const input = [], expected = [];
function record(row, answer) {
  assert.ok(row.every(n => n === (n >>> 0)));
  if (answer[0] === 'OK') {
    assert.ok(answer.slice(1).every(n => typeof n === 'bigint' || n === (n >>> 0)));
  } else {
    assert.equal(answer[0], 'ERR');
  }
  input.push(row.join(' '));
  expected.push(answer.join('\t'));
}

// Traverse service results once per distinct state, including the five-Vitality
// preset. Each legal next quantity is a separate edge, even for a known state.
const states = new Map([[start.join(), [start, points]]]);
const bySpent = Array(points + 1).fill(0);
let grants = 0, lastPoint = 0, refused = 0, zeroVitality = 0, finalZeroVitality = 0;
for (const [stats, balance] of states.values()) {
  const spent = stats.reduce((a, b) => a + b);
  assert.equal(spent + balance, points);
  bySpent[spent]++;
  if (!stats[0]) {
    zeroVitality++;
    if (!balance) finalZeroVitality++;
  }
  for (let attr = 0; attr < 6; attr++) {
    const quantities = Array.from({length:balance + 2}, (_, i) => i);
    if (!spent) quantities.push(0xffffffff);
    for (const quantity of quantities) {
      const answer = await allocate(stats, balance, attr, quantity);
      record([1, ...stats, balance, attr, quantity], answer);
      if (!quantity || quantity > balance) {
        assert.deepEqual(answer, ['ERR', quantity ? 'INSUFFICIENT_ATTRIBUTE_POINTS' : 'INVALID_POINTS']);
        refused++;
        continue;
      }
      assert.equal(answer[0], 'OK');
      grants++;
      if (balance === 1) lastPoint++;
      const next = answer.slice(1, 7);
      if (!states.has(next.join())) states.set(next.join(), [next, answer[7]]);
    }
  }
}
assert.deepEqual(bySpent, [1, 6, 21, 56, 126, 252]);
assert.deepEqual([zeroVitality, finalZeroVitality, grants, lastPoint, refused], [252, 126, 1980, 756, 5550]);
assert.deepEqual(states.get('5,0,0,0,0,0'), [[5, 0, 0, 0, 0, 0], 0]);

// Smoke keeps every allocation and shield state, omitting broken main hands.
const gear = kits.filter(k => !smoke || !k.main || k.active);
assert.equal(gear.length, smoke ? 12 : 21);
const shields = {removed:0, working:0, broken:0};
const styles = {melee:0, ranged:0, magic:0};
let snapshots = 0, recovery = 0, overCap = 0;
function read(stats, kit, stored, elapsed, recovering) {
  const answer = snapshot(stats, kit, stored, elapsed, recovering);
  const [, , , , , , cap, current] = answer;
  record([2, ...stats, kit.main, kit.active, kit.shield, stored, elapsed, recovering], answer);
  snapshots++;
  shields[['removed', 'working', 'broken'][kit.shield]]++;
  if (recovering) {
    recovery++;
    assert.equal(current, 0);
  } else {
    styles[kit.style]++;
    assert.ok(current > 0 && current <= cap);
    if (stored > cap) {
      overCap++;
      assert.equal(current, cap);
    }
  }
  return {cap, current};
}

for (const [stats] of states.values()) {
  for (const kit of gear) read(stats, kit, 100, 0, 0);
}
const combinations = snapshots;
const bare = gear.filter(k => !k.main);
for (let vitality = 0; vitality <= points; vitality++) {
  const [stats] = states.get([vitality, 0, 0, 0, 0, 0].join());
  const full = read(stats, bare.find(k => k.shield === 1), 100, 90000, 0);
  assert.equal(full.current, full.cap);
  if (!vitality) assert.equal(full.cap, 104);
  for (const kit of bare) {
    // Keep stored HP from before the break or removal, then read at the new cap.
    const after = read(stats, kit, full.current, 0, 0);
    assert.equal(after.current, full.cap - (kit.shield === 1 ? 0 : 4));
    read(stats, kit, 0, 90000, 1);
    const beforeTick = read(stats, kit, 1, 2499, 0);
    const tick = read(stats, kit, 1, 2500, 0);
    if (!vitality) assert.deepEqual([beforeTick.current, tick.current], [1, 2]);
  }
}
assert.deepEqual([recovery, overCap], [18, 12]);
assert.equal(new Set(input).size, input.length);

// Finish both transcripts, including refusals, before running any native code.
const requests = input.join('\n') + '\n', responses = expected.join('\n') + '\n';
const hash = data => createHash('sha256').update(data).digest('hex');
if (compared) {
  const actual = execFileSync(probe, [], {env:{}, input:requests, encoding:'utf8',
    timeout:90000, maxBuffer:16 * 1024 ** 2}).split('\n');
  for (const [i, line] of expected.entries()) {
    assert.equal(actual[i], line, 'Mismatch at row ' + (i + 1) + ' [' + input[i] + ']');
  }
  assert.equal(actual.length, input.length + 1);
  assert.equal(actual.at(-1), '');
}
console.log(JSON.stringify({revision, smoke, compared, rows:input.length, profiles:states.size,
  bySpent, zeroVitality, finalZeroVitality, grants, lastPoint, refused, kits:gear.length,
  combinations, snapshots, shields, styles, recovery, overCap,
  input_sha256:hash(requests), output_sha256:hash(responses)}));
