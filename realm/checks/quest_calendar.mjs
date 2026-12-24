// Node 24. node realm/checks/quest_calendar.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture} from './quest-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
assert.equal(positionals.length + Number(!!values['reference-only']), 1,
  'Specify exactly one of PROBE or --reference-only');
const {step, definitions} = await fixture(values.game);
const signals = definitions.map(d => definitions.findIndex(other => other.progressType === d.progressType));
const day = 86400000, monday = Date.UTC(2024,1,26), first = Date.UTC(2000,0,1);
const last = Date.UTC(2100,0,1) - 1;
const requests = [], replies = [], campaigns = [];
const counts = {visits:0, dayGaps:0, weekGaps:0, dailyRolls:0, weeklyRolls:0,
  heldReplacement:0, heldCompleted:0, heldPaid:0, expiredPaid:0, sharedProgress:0,
  dailyClaims:0, weeklyClaims:0, bonuses:0, refusals:0};
let board, access, campaign;

async function send(command, refusal) {
  const {reply, board:after} = await step(...command);
  requests.push(command.join('\t'));
  replies.push(reply);
  campaigns.push(campaign);
  if (refusal) {
    assert.equal(reply, 'ERR\t' + refusal);
    assert.deepEqual(after, board);
    counts.refusals++;
    return;
  }
  assert.ok(reply.startsWith('OK\t'), `${campaign} #${requests.length} ${command}: ${reply}`);
  if (command[0] === 'PROGRESS' && after.rows.filter((r,i) => r.progress > board.rows[i].progress).length > 1) {
    counts.sharedProgress++;
  }
  board = after;
}

const refresh = now => send(['REFRESH',now,...access]);
async function replace(slot) {
  const row = board.rows[slot];
  await send(['REROLL',board.updated,...access,row.id]);
  if (slot === 3) counts.weeklyRolls++;
  else counts.dailyRolls++;
  return board.rows[slot].id;
}

async function advance(slot, amount) {
  const row = board.rows[slot];
  if (row.completed) return;
  const units = amount ?? row.target - row.progress;
  // A prefixed kill also counts as a kill, a rare craft as a crafted unit.
  if (row.prefix) await send(['PROGRESS',board.updated,0,units,0]);
  if (row.kind === 14) await send(['PROGRESS',board.updated,6,units,0]);
  await send(['PROGRESS',board.updated,signals[row.kind],units,row.prefix]);
}

async function claim(slot) {
  await send(['CLAIM',board.updated,board.rows[slot].id]);
  if (slot === 3) counts.weeklyClaims++;
  else counts.dailyClaims++;
}

async function visit(now, replacedId) {
  const before = board, weekly = before.rows[3];
  await refresh(now);
  assert.equal(board.tokens, before.tokens);
  if (board.day - before.day > day) counts.dayGaps++;
  if (board.week - before.week > 7*day) counts.weekGaps++;
  if (board.week === before.week) {
    assert.deepEqual(board.rows[3], weekly);
    if (weekly.id === replacedId) counts.heldReplacement++;
    if (weekly.claimed) counts.heldPaid++;
    else if (weekly.completed) counts.heldCompleted++;
  } else if (weekly.claimed) {
    counts.expiredPaid++;
    assert.equal(board.past, before.tokens);
  }
}

// Keep the service in charge of every outcome. Only the actions and dates
// are scripted. Some increases occur at exactly the assignment or bonus time.
const levels = {0:10,1:11,3:25,6:100};
async function run(name, full, seed, dates) {
  campaign = name + (full ? '/full' : '/local');
  access = [9,1,0,full,full];
  const mixed = name.startsWith('gaps');
  let replacedId;
  for (const [i,now] of dates.entries()) {
    counts.visits++;
    if (i === 0) await send(['OPEN',seed,now,...access]);
    else await visit(now, replacedId);
    if (levels[i]) {
      access = [levels[i],2,Number(i > 0),full,full];
      await refresh(now + i%2);
    }
    // Minimum allocation history with expired, unpaid goals. Leave the
    // second week's assignment active for a later replacement.
    if (name === 'unpaid' && i < 3) {
      if (i === 0) await advance(3);
      await advance(0);
      assert.equal(board.tokens, 0);
      continue;
    }

    // No extra IDs for the steady streak. At the other extreme, replace
    // on every visit, including consecutive replacements of a held weekly.
    const roll = name !== 'steady' && (!mixed || i%4 !== 2);
    const weekly = roll && !board.rows[3].completed && (i%7 < 2 || i === 3);
    const afterBonus = weekly && i === 3;
    if (roll && !afterBonus) {
      const slot = weekly ? 3 : i%3;
      const row = board.rows[slot];
      if (row.progress + 1 < row.target) await advance(slot, 1);
      const id = await replace(slot);
      if (weekly) replacedId = id;
      if (i%5 === 0) {
        await send(['REROLL',board.updated,...access,id], 'NO_REROLLS');
        await refresh(board.updated);
      }
    }

    // Alternate joint progress with completions and payments separated by
    // a midnight. Occasionally leave daily work unpaid or partially done.
    if (i%3 === 0) await advance(3, 1);
    if (mixed && i%4 === 2) {
      await advance(0);
      await claim(0);
      await advance(1);
    } else {
      for (const slot of [2,0,1]) await advance(slot);
      for (const slot of [1,2,0]) await claim(slot);
      if (i%3 === 2) await refresh(board.day + day - 1);
      await send(['BONUS',board.updated,access[0]]);
      counts.bonuses++;
    }
    if (i === 3) {
      access = [26,2,1,full,full];
      await refresh(board.updated + full);
      if (afterBonus) replacedId = await replace(3);
    }
    if (i%4 !== 0) await advance(3);
    if (board.rows[3].completed && !board.rows[3].claimed && i%4 !== 1) await claim(3);
    // Re-admit the last state even on the final campaign instant.
    const saved = board;
    await refresh(board.updated);
    assert.deepEqual(board, saved);
  }
}

const streak = Array.from({length:70}, (_,i) => monday + i*day);
const gaps = [0,1,2,3,5,6,7,9,13,14,28,29,34,56,57,58,121,122];
const unpaid = [0,21,23,24,26,27,63,64];
const limits = [first,first+day,first+2*day,first+3*day,last-3*day,last-2*day,last-day,last];
for (const full of [0,1]) {
  await run('steady', full, 0, streak);
  await run('reroll', full, 0xffffffff, streak);
  await run('unpaid', full, 11, unpaid.map(d => monday + d*day));
  for (let weekday = 0; weekday < 7; weekday++) {
    await run('gaps-' + weekday, full, 40+weekday, gaps.map(d => monday + (d+weekday)*day));
  }
  await run('limits', full, 11, limits);
}
for (const [key,n] of Object.entries(counts)) assert.ok(n > 0, key);
assert.equal(board.updated, last);
assert.ok(requests.length >= 4000 && requests.length <= 10000);

const bytes = lines => Buffer.from(lines.join('\n') + '\n');
const input = bytes(requests), expected = bytes(replies);
const hash = data => createHash('sha256').update(data).digest('hex');
function compare(actual) {
  if (actual.equals(expected)) return;
  let offset = 0, line = 0;
  while (offset < expected.length && actual[offset] === expected[offset]) {
    if (expected[offset++] === 10) line++;
  }
  const context = requests.slice(Math.max(0,line-3),line).join('\n');
  const excerpt = data => JSON.stringify(data.toString('utf8',offset,offset+48));
  throw Error(`Quest calendar mismatch at byte ${offset}, line ${line+1} (${campaigns[line] ?? 'EOF'})\n` +
    `${context}\n> ${requests[line] ?? 'EOF'}\nexpected ${excerpt(expected)}, got ${excerpt(actual)}`);
}

compare(expected);
const paid = requests.findIndex(s => s.startsWith('BONUS\t'));
assert.ok(paid > 0);
const wrong = bytes(replies.with(paid, 'ERR\tINVALID_STATE'));
assert.throws(() => compare(wrong), new RegExp(`mismatch at byte \\d+, line ${paid+1} `));
assert.throws(() => compare(expected.subarray(0,-1)), /mismatch/);
assert.throws(() => compare(Buffer.concat([expected,Buffer.from('\n')])), /mismatch/);
if (positionals.length) {
  const result = spawnSync(positionals[0], [], {input, env:{}, timeout:60000, maxBuffer:expected.length+65536});
  if (result.error) throw result.error;
  compare(result.stdout);
  assert.equal(result.status, 0, `Probe exit ${result.status ?? result.signal}: ${result.stderr.toString('utf8',0,256)}`);
}
console.log(JSON.stringify({revision, compared:!!positionals.length, commands:requests.length,
  schedules:{pools:['local','full'], steady:streak.length, reroll:streak.length,
    gapsFromEachWeekday:gaps, unpaid, limits}, ...counts, negativeControls:3,
  input_sha256:hash(input), output_sha256:hash(expected)}));
