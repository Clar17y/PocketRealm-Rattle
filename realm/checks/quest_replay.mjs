// Node 24. node realm/checks/quest_replay.mjs (--reference-only | BINARY) [--game PATH]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './quest-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
assert.equal(positionals.length + Number(!!values['reference-only']), 1,
  'Specify exactly one of --reference-only or BINARY');
const {step, definitions, prefixes, dates, claimBeforeReset, concurrentProgress} = await fixture(values.game);
const signals = definitions.map(d => definitions.findIndex(other => other.progressType === d.progressType));
assert.deepEqual(signals, [0,1,2,3,4,5,6,7,8,9,10,0,5,2,14]);
assert.equal(new Set(prefixes).size, 10);
const input = [], expected = [], random = [], errors = {};
const endpoints = new Set(), paid = new Set(), matched = new Set(), coupled = new Set();
let board, access, repeats = 0, discarded = 0;

async function send(command, refusal) {
  const before = board;
  const {reply, board:after, draws} = await step(...command);
  input.push(command.join('\t'));
  expected.push(reply);
  random.push(draws.join('\t'));
  if (refusal) {
    assert.equal(reply, 'ERR\t' + refusal);
    assert.deepEqual(after, before);
    errors[refusal] = (errors[refusal] ?? 0) + 1;
    if (refusal === 'NO_REROLLS') {
      assert.ok(draws.length >= 2);
      discarded += draws.length;
    } else assert.equal(draws.length, 0);
    return;
  }
  assert.equal(reply.split('\t').length, 52, reply);
  board = after;
  const [verb, first, ...rest] = command;
  const open = verb === 'OPEN';
  if (open || verb === 'REFRESH') access = rest.slice(open ? 1 : 0);
  const [level, zones, prefixed, pvp, casino] = access;
  const {rows, next, updated} = board;
  assert.equal(updated, open ? rest[0] : first);
  assert.equal(board.seed, draws.at(-1) ?? (open ? first : before.seed));
  assert.equal(new Set(rows.map(r => r.kind)).size, 4);
  const fresh = rows.filter(r => open || r.id >= before.next);
  assert.equal(next, (open ? 1 : before.next) + fresh.length);
  // Shuffle, then one reward per assignment, one extra draw per prefix,
  // and a choice for weekly generation or replacement.
  const eligibleDaily = 5 + prefixed + Number(zones >= 2) + 2 * (casino + Number(pvp && level >= 10));
  const reset = open || before.day !== board.day;
  const weekly = open || before.week !== board.week;
  const choices = reset ? eligibleDaily - 1 + Number(weekly) : Number(verb === 'REROLL');
  assert.equal(draws.length, choices + fresh.length + fresh.filter(r => r.prefix).length);
  if (reset) {
    const categories = rows.slice(0,3).map(r => definitions[r.kind].category);
    assert.notEqual(categories[0], categories[1]);
    if (categories.slice(0,2).includes(categories[2])) repeats++;
    assert.equal(fresh.length, weekly ? 4 : 3);
  }
  for (const r of fresh) {
    const def = definitions[r.kind], band = dates.getLevelBracket(level);
    assert.equal(r.level, level);
    assert.equal(r.assigned, updated);
    assert.equal(r.target, def.targets[band]);
    const [min,max] = def.rewards[band];
    assert.ok(min <= r.reward && r.reward <= max);
    if (r.reward === min || r.reward === max) endpoints.add([band,r.kind,r.reward].join('/'));
    if (r.kind === 1) assert.ok(prefixed);
    if (r.kind === 4) assert.ok(zones >= 2);
    if ([7,8].includes(r.kind)) assert.ok(pvp && level >= 10);
    if ([9,10].includes(r.kind)) assert.ok(casino);
  }
  return board;
}

const open = (seed, time, ...flags) => send(['OPEN',seed,time,...flags]);
const refresh = (time, flags = access) => send(['REFRESH',time,...flags]);
const reroll = (id, error) => send(['REROLL',board.updated,...access,id], error);
const claim = (id, error) => send(['CLAIM',board.updated,id], error);
const bonus = error => send(['BONUS',board.updated,access[0]], error);
async function progress(signal, amount, prefix = 0) {
  const before = board;
  await send(['PROGRESS',board.updated,signal,amount,prefix]);
  assert.equal(board.tokens, before.tokens);
  for (const [index,r] of before.rows.entries()) {
    const applies = !r.completed && signals[r.kind] === signal && r.prefix === prefix;
    const progress = applies ? Math.min(r.target, r.progress + amount) : r.progress;
    const completed = r.completed || (progress === r.target ? board.updated : 0);
    assert.deepEqual(board.rows[index], {...r, progress, completed});
  }
}
async function finish(row) {
  if (row.prefix) await progress(0, row.target);
  await progress(signals[row.kind], row.target + 1, row.prefix);
}
async function collect(row) {
  const tokens = board.tokens;
  await claim(row.id);
  assert.equal(board.tokens, tokens + row.reward);
  paid.add(row.kind);
}

// Isolate each gate, including the distinction between PvP unlock (10)
// and the first target/reward increase (11). Equal seeds in different pools.
const saturday = Date.UTC(2024,1,3,12);
for (const level of [1,9,10,11,25,26]) {
  for (const [pvp,casino] of [[0,0],[0,1],[1,0],[1,1]]) {
    for (const zones of [1,2]) for (const prefix of [0,1]) {
      for (const seed of [0,11,123456789,0xffffffff]) {
        await open(seed, saturday, level, zones, prefix, pvp, casino);
      }
    }
  }
}

// Reach both inclusive endpoints for every bracket and template. Exercise
// same-signal daily and weekly rows together, including an over-target hit.
for (const level of [10,11,26]) {
  for (let i = 0; i < 128; i++) {
    await open(Math.imul(i, 2654435761) >>> 0, saturday, level, 2, 1, 1, 1);
    const weekly = board.rows[3], signal = signals[weekly.kind];
    const daily = board.rows.find(r => r.kind === signal && r !== weekly);
    if (daily && !coupled.has(signal)) {
      await progress(signal, 0);
      const concurrent = await concurrentProgress(signal, [1,2]);
      await progress(signal, 1);
      await progress(signal, 2);
      assert.deepEqual(board, concurrent);
      await progress(signal, daily.target - 3);
      await progress(signal, weekly.target + 1);
      await collect(weekly);
      await progress(signal, 1);
      coupled.add(signal);
    }
    for (const r of board.rows) {
      if (r.prefix && !matched.has(r.prefix)) {
        await progress(0, 1);
        await progress(1, 1, r.prefix % 10 + 1);
        await progress(0, 1);
        await progress(1, 1, r.prefix);
        matched.add(r.prefix);
      }
      if (!paid.has(r.kind)) {
        await finish(r);
        await collect(r);
        await claim(r.id, 'QUEST_NOT_CLAIMABLE');
        await progress(signals[r.kind], 1, r.prefix);
      }
    }
  }
}
assert.equal(endpoints.size, 90);
assert.equal(matched.size, 10);
assert.equal(paid.size, 15);
assert.deepEqual([...coupled].sort(), [0,2,5]);
assert.ok(repeats > 0);

// A completed and a claimed daily still exclude their keys on replacement.
// Keep a claimed weekly in place through the daily reset.
await open(0, saturday, 10, 2, 1, 1, 1);
const original = board.rows;
await finish(original[0]);
await collect(original[0]);
await finish(original[1]);
await reroll(original[0].id, 'QUEST_NOT_ACTIVE');
await reroll(original[1].id, 'QUEST_NOT_ACTIVE');
await reroll(original[2].id);
assert.ok(!original.some(r => r.kind === board.rows[2].kind));
await finish(original[3]);
await collect(original[3]);
const held = board.rows[3];
await refresh(Date.UTC(2024,1,4));
assert.deepEqual(board.rows[3], held);
assert.equal(board.past, original[0].reward);
await claim(held.id, 'QUEST_NOT_CLAIMABLE');
await reroll(held.id, 'QUEST_NOT_ACTIVE');
await refresh(board.updated);

// Saturday. Unlock a new pool and change bracket between assignment and
// replacement. The removed ID is stale and rejected draws must roll back.
const midnight = Date.UTC(2024,1,4), monday = Date.UTC(2024,1,5);
await open(11, saturday, 10, 1, 0, 0, 0);
await claim(2, 'QUEST_NOT_CLAIMABLE');
await bonus('INCOMPLETE_DAILIES');
await progress(0, 1);
await progress(2, 49);
await refresh(saturday + 1, [11,2,1,0,0]);
await reroll(2);
assert.deepEqual(board.rows.map(r => [r.id,r.kind,r.level]), [[1,3,10],[5,1,11],[3,5,10],[4,13,10]]);
assert.equal(board.rows[1].progress, 0);
await reroll(2, 'QUEST_NOT_ACTIVE');
await claim(2, 'QUEST_NOT_CLAIMABLE');
await reroll(4, 'NO_REROLLS');
await refresh(saturday + 2);
const [first, replacement, third, retained] = board.rows;
await finish(replacement);
await reroll(replacement.id, 'QUEST_NOT_ACTIVE');
await refresh(saturday + 3);
await collect(replacement);
await finish(third);
await finish(first);
await collect(third);
await bonus('INCOMPLETE_DAILIES');
await collect(first);
await refresh(midnight - 1, [25,2,1,0,0]);
await bonus();
assert.equal(board.bonus, 17);
assert.equal(board.bonus_at, midnight - 1);
await bonus('ALREADY_CLAIMED');
const earned = board.tokens;
await refresh(midnight);
assert.deepEqual(board.rows[3], retained);
assert.deepEqual([board.rerolled,board.bonus,board.bonus_at,board.past], [0,0,0,earned]);
await refresh(midnight + 1, [26,2,1,0,0]);
await reroll(retained.id);
const sundayWeekly = board.rows[3];
assert.notEqual(sundayWeekly.kind, retained.kind);
await reroll(board.rows[0].id, 'NO_REROLLS');
await finish(sundayWeekly);
await collect(sundayWeekly);
await refresh(monday - 1);
const expiring = board.rows[0];
await finish(expiring);
// The archived claim alone pays before lazy reset runs. Only the other
// ordering (refresh then claim) is part of the local comparison stream.
const race = await claimBeforeReset(monday, expiring.id);
assert.equal(race.tokensAwarded, expiring.reward);
await refresh(monday);
assert.equal(board.past, earned + sundayWeekly.reward);
await claim(expiring.id, 'QUEST_NOT_CLAIMABLE');
await reroll(sundayWeekly.id, 'QUEST_NOT_ACTIVE');
await refresh(monday + 1);
await finish(board.rows[3]);
const missed = board.rows[3].id, next = board.next;
await refresh(Date.UTC(2024,2,1));
assert.equal(board.next, next + 4);
await claim(missed, 'QUEST_NOT_CLAIMABLE');
await refresh(board.updated);

// First and last valid campaign instants. Clock rejection is a local
// admission rule, exercised separately from valid service inputs.
await open(0, 946684800000, 1, 1, 0, 0, 0);
await refresh(4102444799999);
for (const time of [946684800000,4102444800000]) {
  const result = await step('REFRESH',time,...access);
  assert.equal(result.reply, 'ERR\tCLOCK_RANGE');
  assert.deepEqual(result.board, board);
}

const bytes = lines => Buffer.from(lines.join('\n') + '\n');
const requests = bytes(input), answers = bytes(expected);
const hash = data => createHash('sha256').update(data).digest('hex');
const hashes = {input_sha256:hash(requests), output_sha256:hash(answers), draws_sha256:hash(bytes(random))};
function compare(actual) {
  if (actual.equals(answers)) return;
  let offset = 0, line = 0;
  while (offset < answers.length && actual[offset] === answers[offset]) {
    if (answers[offset++] === 10) line++;
  }
  throw Error(`Quest mismatch at byte ${offset}, line ${line+1} [${input[line] ?? 'EOF'}]: ` +
    `expected ${expected[line] ?? 'EOF'}, got ${actual.toString().split('\n')[line] ?? 'EOF'}`);
}
compare(answers);
const wrong = [answers.subarray(0,-1), Buffer.concat([answers,Buffer.from('\n')])];
const firstPayment = input.findIndex((s,i) => s.startsWith('CLAIM') && expected[i].startsWith('OK'));
const denied = expected.indexOf('ERR\tNO_REROLLS');
// Corrupt the seed, reward, paid balance, refusal and first state after refusal.
for (const [line, column] of [[0,2], [0,17], [firstPayment,3], [denied,1], [denied+1,2]]) {
  assert.ok(line >= 0);
  const fields = expected[line].split('\t');
  assert.ok(fields[column]);
  fields[column] = column === 1 ? 'ALREADY_CLAIMED' : String(+fields[column]+1);
  wrong.push(bytes(expected.with(line, fields.join('\t'))));
}
for (const bad of wrong) assert.throws(() => compare(bad), /Quest mismatch/);
hashes.wrong_sha256 = hash(Buffer.concat(wrong));
assert.deepEqual(hashes, {
  input_sha256:'0fd4cf29a9f6ed662f997dc33876f851687786238f85131f4773088b7f119a42',
  output_sha256:'e5fc8edf163006738e499c766a2d3a6a2929e7b537cb63b41f38c5d9d133f332',
  draws_sha256:'c01bd942c5e5b3d727f835f3bd90f9d7a20ab74fc1ef3c4a1bc31a1797d54cd5',
  wrong_sha256:'2369003a5957453280f82a38ed8bb86fd3fe69cbc0b92cc38886752b276f4cb0',
});
if (positionals.length) {
  compare(execFileSync(positionals[0], [], {input:requests, env:{}, timeout:30000, maxBuffer:answers.length+65536}));
}
console.log(JSON.stringify({revision, compared:!!positionals.length, rows:input.length,
  opens:input.filter(s => s.startsWith('OPEN')).length, paidKinds:paid.size, prefixes:matched.size,
  rewardEndpoints:endpoints.size, repeatedCategories:repeats, coupled:[...coupled].sort(),
  localExclusions:['pvp','casino'], errors, discardedDraws:discarded, claimBeforeReset:race.tokensAwarded,
  negativeControls:wrong.length, ...hashes}));
