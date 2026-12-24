// Node 24. node realm/checks/friend_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, SEND, ACCEPT, DECLINE, REMOVE, BLOCK, UNBLOCK} from './friend-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
assert.equal(positionals.length, values['reference-only'] ? 0 : 1,
  'Specify PROBE or --reference-only');
const f = await fixture(values.game);
const {MAX_FRIENDS, MAX_PENDING_REQUESTS} = f.limits;
assert.deepEqual([MAX_FRIENDS, MAX_PENDING_REQUESTS], [50, 20]);
const input = [], expected = [], errors = {}, successes = {};
const names = ['', 'send', 'accept', 'decline', 'remove', 'block', 'unblock'];
const first = 946684800000, last = 4102444799999, max = 0xffffffff;
const realDate = Date;
let world, now, step, histories = 0, searches = 0, aliases = 0, refused = 0, peak = 0;
function start(players, born = first, increment = 1) {
  histories++;
  world = f.reset(players);
  now = born;
  step = increment;
  input.push(['NEW', players, born].join('\t'));
  expected.push('OK\t0\t0\t0');
}

// An explicit expected outcome guards each scenario. Only the service and its
// stored rows supply the actual error, result ID and entire ordered ledger.
async function act(actor, op, arg, failure, alias) {
  // Refusals with a future timestamp must leave the next successful clock usable.
  const time = failure ? Math.min(last, now + 10000) : now;
  assert.ok(time <= last);
  const command = ['DO', actor, op, arg, time].join('\t');
  input.push(command);
  if (alias) aliases++;
  const result = await world.act(actor, op, arg, time, alias);
  assert.equal(result.error, failure, 'Unexpected service outcome for ' + command);
  if (result.error) {
    refused++;
    errors[result.error] = (errors[result.error] ?? 0) + 1;
    expected.push('ERR\t' + result.error);
    return;
  }
  now += step;
  successes[names[op]] = (successes[names[op]] ?? 0) + 1;
  const {revision, id, edges} = result;
  peak = Math.max(peak, edges.length);
  expected.push(['OK', revision, id, edges.length, ...edges.flat()].join('\t'));
  return id;
}

async function show(actor, target, visible, alias = false) {
  if (alias) aliases++;
  const found = await world.visible(actor, target, alias);
  assert.equal(found, visible);
  searches++;
  input.push(['SHOW', actor, target].join('\t'));
  expected.push('VISIBLE\t' + Number(found));
}

// A second character on the same account has the same local number.
start(4);
await show(1, 1, false);
await show(1, 1, false, true);
await show(1, 2, true);
assert.equal(await world.search(1, 'iLoT'), 'player-2');
for (const alias of [undefined, 'target']) {
  await act(1, SEND, 1, 'SELF_REQUEST', alias);
  await act(1, BLOCK, 1, 'SELF_BLOCK', alias);
}
for (const arg of [0, 5, max]) {
  for (const op of [SEND, ACCEPT, DECLINE, REMOVE, BLOCK, UNBLOCK]) {
    await act(1, op, arg, 'NOT_FOUND');
  }
}
const old = await act(2, SEND, 1, undefined, 'target');
const other = await act(3, SEND, 4);
await show(1, 2, true);
await show(2, 1, true);
await act(2, SEND, 1, 'ALREADY_PENDING');
await act(1, SEND, 2, 'ALREADY_PENDING');
await act(2, ACCEPT, old, 'NOT_FOUND');
await act(3, ACCEPT, old, 'NOT_FOUND');
await act(3, DECLINE, old, 'NOT_FOUND');
await act(1, REMOVE, old, 'NOT_FOUND');
await act(2, UNBLOCK, old, 'NOT_FOUND');
await act(1, ACCEPT, old, undefined, 'actor');
await show(1, 2, true);
await show(2, 1, true);
await act(1, ACCEPT, old, 'NOT_FOUND');
await act(2, DECLINE, old, 'NOT_FOUND');
await act(3, REMOVE, old, 'NOT_FOUND');
await act(1, SEND, 2, 'ALREADY_FRIENDS');
await act(2, SEND, 1, 'ALREADY_FRIENDS');
await act(2, REMOVE, old);
await act(1, REMOVE, old, 'NOT_FOUND');
const replacement = await act(2, SEND, 1);
assert.notEqual(replacement, old);
await act(1, ACCEPT, old, 'NOT_FOUND');
await act(2, DECLINE, old, 'NOT_FOUND');
await act(1, ACCEPT, replacement);
await act(2, REMOVE, old, 'NOT_FOUND');
await act(1, REMOVE, replacement);
await act(4, DECLINE, other);

// The blocker can still find the blocked account. Reverse blocks survive an
// unblock, and an old block ID cannot remove a new block in the same direction.
const request = await act(1, SEND, 2);
const block = await act(2, BLOCK, 1, undefined, 'actor');
assert.equal(await world.search(1, 'iLoT'), 'player-3');
await show(1, 2, false, true);
await show(2, 1, true);
await show(3, 2, true);
await show(1, 3, true);
await act(2, ACCEPT, request, 'NOT_FOUND');
await act(1, DECLINE, request, 'NOT_FOUND');
await act(2, ACCEPT, block, 'NOT_FOUND');
await act(1, SEND, 2, 'BLOCKED');
await act(2, SEND, 1, 'BLOCKED');
await act(1, UNBLOCK, block, 'NOT_FOUND');
await act(3, UNBLOCK, block, 'NOT_FOUND');
const reverse = await act(1, BLOCK, 2);
assert.equal(await act(2, BLOCK, 1), block);
await show(1, 2, false);
await show(2, 1, false);
await act(2, UNBLOCK, block, undefined, 'actor');
await show(1, 2, true);
await show(2, 1, false);
await act(1, SEND, 2, 'BLOCKED');
const newBlock = await act(2, BLOCK, 1);
await act(2, UNBLOCK, block, 'NOT_FOUND');
await act(1, UNBLOCK, reverse);
await act(2, UNBLOCK, newBlock);
await show(1, 2, true);
await show(2, 1, true);
await act(2, ACCEPT, request, 'NOT_FOUND');
await act(1, SEND, 2);

// Both serial orders at exactly the same millisecond, including a block
// removing an accepted friendship and either side ending a pending request.
for (const [op, actor] of [[BLOCK, 1], [BLOCK, 2], [DECLINE, 1], [DECLINE, 2]]) {
  for (const acceptFirst of [false, true]) {
    start(2, last, 0);
    const pending = await act(1, SEND, 2);
    if (acceptFirst) await act(2, ACCEPT, pending);
    if (op === BLOCK) {
      const id = await act(actor, BLOCK, 3 - actor);
      if (!acceptFirst) await act(2, ACCEPT, pending, 'NOT_FOUND');
      await act(actor, UNBLOCK, id);
      await act(2, REMOVE, pending, 'NOT_FOUND');
    } else {
      await act(actor, DECLINE, pending, acceptFirst ? 'NOT_FOUND' : undefined);
      if (acceptFirst) await act(actor, REMOVE, pending);
      else await act(2, ACCEPT, pending, 'NOT_FOUND');
    }
    await act(2, SEND, 1);
  }
}

// Incoming requests don't count against outgoing capacity. Exercise precedence
// over the full pending count and recover slots by cancel, accept and block.
start(64);
const outgoing = [];
for (let i = 2; i <= MAX_PENDING_REQUESTS + 1; i++) outgoing.push(await act(1, SEND, i));
for (let i = 22; i <= 43; i++) await act(i, SEND, 1);
await act(1, SEND, 64, 'MAX_PENDING');
await act(1, SEND, 2, 'ALREADY_PENDING');
await act(1, SEND, 22, 'ALREADY_PENDING');
await act(1, SEND, 1, 'SELF_REQUEST');
await act(1, SEND, 65, 'NOT_FOUND');
await act(64, BLOCK, 1);
await act(1, SEND, 64, 'BLOCKED');
await act(1, DECLINE, outgoing[0]);
await act(1, SEND, 2);
await act(3, ACCEPT, outgoing[1]);
await act(1, SEND, 44);
await act(1, SEND, 3, 'ALREADY_FRIENDS');
await act(1, SEND, 45, 'MAX_PENDING');
await act(4, BLOCK, 1);
await act(1, SEND, 45);

// Three saturated accounts share the same 50 peers. Alternate sender and
// receiver roles so both halves of the accepted count matter.
start(64);
const both = await act(1, SEND, 2);
const sender = await act(1, SEND, 54);
const receiver = await act(55, SEND, 2);
const release = [];
for (let peer = 4; peer < 4 + MAX_FRIENDS; peer++) {
  for (const hub of [1, 2, 3]) {
    const [a, b] = peer % 2 ? [peer, hub] : [hub, peer];
    const id = await act(a, SEND, b);
    await act(b, ACCEPT, id);
    release[hub] = id;
  }
}
await act(1, SEND, 2, 'ALREADY_PENDING');
await act(2, SEND, 4, 'ALREADY_FRIENDS');
await act(1, SEND, 3, 'MAX_FRIENDS');
await act(3, SEND, 64, 'MAX_FRIENDS');
await act(64, SEND, 3, 'TARGET_MAX_FRIENDS');
await act(1, ACCEPT, both, 'NOT_FOUND');
await act(2, ACCEPT, both, 'MAX_FRIENDS');
await act(54, ACCEPT, sender, 'TARGET_MAX_FRIENDS');
await act(2, ACCEPT, receiver, 'MAX_FRIENDS');
for (let i = 4; i < 4 + MAX_PENDING_REQUESTS; i++) await act(64, SEND, i);
await act(64, SEND, 3, 'MAX_PENDING');
await act(2, REMOVE, release[2]);
await act(2, ACCEPT, both, 'TARGET_MAX_FRIENDS');
await act(2, ACCEPT, receiver);
await act(1, REMOVE, release[1]);
await act(54, ACCEPT, sender);
await act(3, BLOCK, 4);
const reopened = await act(3, SEND, 56);
await act(56, ACCEPT, reopened);
await act(3, SEND, 57, 'MAX_FRIENDS');
await act(2, DECLINE, both);

// Exercise both extremes of the roster in both block directions.
start(64);
for (let i = 1; i < 64; i++) {
  await act(i, BLOCK, 64);
  await show(64, i, false);
  await show(i, 64, true);
  await act(64, BLOCK, i);
  await show(i, 64, false);
}
assert.equal(await world.search(64, 'iLoT'), null);
assert.equal(Date, realDate);

const encode = lines => Buffer.from(lines.join('\n') + '\n');
const requests = encode(input), responses = encode(expected);
function compare(actual) {
  if (actual.equals(responses)) return;
  let i = 0, line = 0, offset = 0;
  while (i < responses.length && responses[i] === actual[i]) {
    if (responses[i] === 10) { line++; offset = i + 1; }
    i++;
  }
  throw Error('Mismatch at line ' + (line + 1) + ', byte ' + (i - offset + 1) +
    ' [' + (input[line] ?? 'EOF') + '], expected ' + (responses[i] ?? 'EOF') +
    ', received ' + (actual[i] ?? 'EOF'));
}

// Challenge the same byte comparator used for the child process. Change the
// earlier of two records while keeping the result and last record intact.
function challenge() {
  const controls = [];
  const index = expected.findIndex(line => line.startsWith('OK\t2\t2\t2\t'));
  assert.ok(index > 0);
  compare(encode(expected));
  function reject(label, bytes) {
    assert.throws(() => compare(bytes), /Mismatch at line/);
    controls.push(label);
  }
  function change(label, line, replacement) {
    assert.ok(line >= 0);
    reject(label, encode(expected.with(line, replacement)));
  }
  const fields = expected[index].split('\t');
  for (const [i, name] of ['revision', 'result', 'count', 'id', 'sender', 'recipient',
    'kind', 'created', 'accepted'].entries()) {
    change(name, index, fields.with(i + 1, String(+fields[i + 1] + 1)).join('\t'));
  }
  change('missingRecord', index, [...fields.slice(0, 3), 1, ...fields.slice(10)].join('\t'));
  change('wrongError', expected.indexOf('ERR\tSELF_REQUEST'), 'ERR\tNOT_FOUND');
  // Keep the refusal intact but expose an unauthorized deletion in the next snapshot.
  const after = expected.findIndex(line => line.startsWith('OK\t3\t1\t2\t'));
  change('unapprovedWrite', after, expected[after].split('\t').slice(0, 10).with(3, '1').join('\t'));
  change('visibility', expected.indexOf('VISIBLE\t1'), 'VISIBLE\t0');
  change('badEnvelope', 0, 'OK 0 0 0');
  reject('truncated', responses.subarray(0, -1));
  reject('extraLine', encode([...expected, '']));
  return controls;
}

const negativeControls = challenge();
if (!values['reference-only']) {
  const result = spawnSync(positionals[0], [], {
    env:{}, input:requests, timeout:90000, maxBuffer:64 * 1024 ** 2,
  });
  if (result.error) throw result.error;
  assert.equal(result.status, 0, 'Probe failed: ' + (result.signal ?? result.status));
  assert.equal(result.stderr.length, 0, 'Unexpected probe diagnostics');
  compare(result.stdout);
}
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
console.log(JSON.stringify({revision, compared:!values['reference-only'], rows:input.length,
  histories, searches, aliases, successes, refused, errors, peak, negativeControls,
  input_sha256:hash(requests), output_sha256:hash(responses)}));
