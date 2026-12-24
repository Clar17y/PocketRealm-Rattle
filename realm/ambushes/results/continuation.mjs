// Extra check added during review. Use the same original engine and A14
// probe as the measured corpus, without changing that corpus or its counts.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {reference} from '../../checks/tactics-reference.mjs';

const {ambush, kit, mobs, actions} = await reference();
const gear = await kit([]);
const stock = Array(14).fill(0);
const same = [7,2,0,3,7,'-']; // Stamina potion on either branch, none carried
const basic = id => [id,0,0,0,50,'-'];
const start = {profile:[5,0,0,0,0,0], levels:[1,1,1], gear, stock, mob:0, prefix:0, seed:1};
const inputs = [], replies = [];
const hash = bytes => createHash('sha256').update(bytes).digest('hex');

async function fight(args) {
  const r = await ambush({...start,...args});
  inputs.push(r.request);
  replies.push(r.reply);
  return r;
}

assert.equal(actions[7].cost.stamina, 5);
assert.equal(mobs.length, 107);
let enteredSecond = 0;
for (const mob of mobs.keys()) {
  const r = await fight({mob, rotation:[same,same,basic(0)], stamina:0});
  assert.deepEqual([r.rounds[0].action, r.rounds[0].reason, r.rounds[0].potion], [7,6,14]);
  assert.equal(r.rounds[0].enemy_tick, 0);
  assert.equal(r.rounds[0].player, 0);
  if (r.rounds.length === 1) {
    assert.notEqual(r.outcome, 1);
  } else {
    enteredSecond++;
    assert.equal(r.choices[1].stamina, 10.2 - 5);
    assert.ok(r.choices.slice(1).every(c => c.stamina >= 5));
  }
  if (r.outcome === 1) assert.ok(r.next.stamina >= 0);
}
assert.ok(enteredSecond > 0);

// Spend all 25 stamina on Rending Slash. In the next round the unavailable
// potion still takes five, and the final Bleed tick wins the encounter.
const args = {mob:1, levels:[3,3,3], seed:18, stamina:25, rotation:[basic(13),same]};
const won = await fight(args);
assert.equal(won.rounds.length, 2);
const last = won.rounds[1];
assert.deepEqual([last.action,last.reason,last.potion,last.enemy_tick,won.outcome], [7,6,14,3,1]);
assert.deepEqual(won.next.stock, stock);
assert.equal(won.choices[1].stamina, 10.4);
assert.equal(won.next.stamina, 5.4);
const again = await fight({...args,...won.next});
assert.equal(again.choices[0].stamina, 5.4);
assert.equal(again.outcome, 1);

const input = inputs.join('\n') + '\n', expected = replies.join('\n') + '\n';
const probe = 'bazel-bin/realm/tactics/probe/probe';
const actual = execFileSync(probe, [], {input, env:{}, timeout:30000, maxBuffer:expected.length+65536});
assert.ok(actual.equals(Buffer.from(expected)), 'stamina carry differs from the original');
console.log(JSON.stringify({rows:inputs.length,enteredSecond,bleed:last.enemy_tick,
  carried:again.choices[0].stamina,input_sha256:hash(input),output_sha256:hash(actual)}));
