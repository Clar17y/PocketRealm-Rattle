// Run sequentially because the nontransactional fixture shares its client.
import assert from 'node:assert/strict';
import { closeSync, openSync, writeSync } from 'node:fs';
import { capacity, consume } from './game.mjs';
import { revision } from './pinned.mjs';

const U32 = 0xffff_ffff;
const root = 'ordered/inventory/';
function grid(name) {
  const input = openSync(root + name + '.in', 'w');
  const expected = openSync(root + name + '.expected', 'w');
  let id = 0;
  function line(fd, fields) {
    const s = id + '\t' + fields.join('\t') + '\n';
    if (writeSync(fd, s) !== s.length) throw Error('Short write');
  }
  return {
    write(values, answer) {
      id++;
      line(input, values);
      line(expected, answer);
    },
    close() {
      closeSync(input);
      closeSync(expected);
      return id;
    },
  };
}

// Independent prefix model. A stack spans the half-open interval from
// the stock before it to the stock after it. All sums are mathematical.
function byPrefix(stacks, request, rollback) {
  if (request === 0) return [1, 0, 0, 0, 0, 0];
  const q = BigInt(request);
  let prefix = 0n, deleted = 0, partial = 0;
  for (const size of stacks) {
    const end = prefix + BigInt(size);
    if (prefix < q && end <= q) deleted++;
    if (prefix < q && q < end) partial = Number(end - q);
    prefix = end;
  }
  const missing = prefix < q ? Number(q - prefix) : 0;
  const discard = rollback && missing > 0;
  return [missing ? 2 : 0, deleted, partial, missing,
    discard ? 0 : deleted, discard ? 0 : request - missing];
}

const plans = grid('fifo');
const witnesses = {};
function example(fault, input, field, expected, changed) {
  if (expected !== changed && !witnesses[fault]) {
    witnesses[fault] = { input, field, expected, changed };
  }
}

const summary = { revision, valid: 0, invalid: 0, insufficient: 0, exact: 0,
  partial: 0, rolledBack: 0, exposed: 0, maxLength: 0, aboveWord: 0 };
async function test(stacks, requests) {
  const stock = stacks.reduce((s, x) => s + x, 0);
  summary.maxLength = Math.max(summary.maxLength, stacks.length);
  for (const request of new Set(requests)) {
    if (request < 0 || request > U32) continue;
    for (const rollback of [0, 1]) {
      const actual = await consume(stacks, request, rollback);
      assert.deepEqual(actual, byPrefix(stacks, request, rollback));
      const [status, deleted, left, , committed, taken] = actual;
      // One concrete effect of each isolated source change. Failed Rattle
      // builds do not execute. Compare just the first affected field here.
      const input = [request, rollback, ...stacks];
      if (status === 0 && !left) example('keep-exact', input, 'deleted', deleted, deleted - 1);
      if (!request && stacks.length === 1 && !stacks[0]) example('ignore-stop', input, 'deleted', deleted, 1);
      if (left) example('skip-partial', input, 'partial_left', left, stacks[deleted]);
      if (status === 2 && stock > 0) {
        example('wrong-rollback', input, 'committed_deletes', committed, rollback ? deleted : 0);
      }
      if (status === 2) example('wrong-shortage', input, 'status', status, 0);
      if (!status) {
        summary.valid++;
        if (left) summary.partial++;
        else summary.exact++;
        assert.equal(taken, request);
      } else if (status === 1) summary.invalid++;
      else {
        summary.insufficient++;
        if (deleted && !committed) summary.rolledBack++;
        if (taken) summary.exposed++;
      }
      if (stock > U32) summary.aboveWord++;
      plans.write([request, rollback, stacks.length, ...stacks], actual);
    }
  }
}

// Every sequence up to length six over an alphabet including zero and u32::MAX.
async function enumerate(stacks) {
  const requests = new Set([0, 1, 2, U32]);
  let sum = 0;
  for (const n of stacks) {
    sum += n;
    for (const d of [-1, 0, 1]) requests.add(sum + d);
  }
  await test(stacks, requests);
  if (stacks.length < 6) {
    for (const n of [0, 1, 2, 7, U32]) await enumerate([...stacks, n]);
  }
}
await enumerate([]);

let state = 20261222;
function draw(limit) {
  state ^= state << 13;
  state ^= state >>> 17;
  state ^= state << 5;
  return (state >>> 0) % limit;
}
for (let i = 0; i < 4096; i++) {
  const stacks = Array.from({ length: 7 + draw(90) }, () => draw(10001));
  const total = stacks.reduce((a, b) => a + b, 0);
  await test(stacks, [1, draw(total + 1), total - 1, total, total + 1]);
}
await test(Array(4096).fill(1), [1, 4095, 4096, 4097]);
summary.rows = plans.close();
assert.equal(summary.rows, summary.valid + summary.invalid + summary.insufficient);

// Probe caller-only rejection of negative and fractional quantities.
for (const bad of [-1, 0.5]) for (const atomic of [0, 1]) {
  assert.deepEqual(await consume([2, 5], bad, atomic), [1, 0, 0, 0, 0, 0]);
}
summary.shortageExample = {
  stacks: [2, 5], request: 9,
  plain: await consume([2, 5], 9, 0),
  rollback: await consume([2, 5], 9, 1),
};

const slots = grid('capacity');
let full = 0, blocked = 0;
for (const tier of [0, 1, 2, 5, 10, 20, 65535])
for (let rank = 0; rank < 5; rank++)
for (let belt = 0; belt <= 8; belt++)
for (const premium of [0, 1]) {
  const pack = tier === 0 ? 0 : tier * 8 + 2 * rank;
  const cap = 24 + pack + belt + premium * 8;
  const needs = tier === 65535 ? [0, 1, 24] : [0, 1, cap - 1, cap, cap + 1, cap + 10];
  for (const used of needs) {
    const actual = await capacity(tier, rank, belt, premium, used);
    assert.deepEqual(actual, [pack, cap, Math.max(0, cap - used), Number(used > cap)]);
    if (cap === used) full++;
    if (cap === used) example('block-full', [tier, rank, belt, premium, used], 'blocked', actual[3], 1);
    if (!tier && rank) example('phantom-pack', [tier, rank, belt, premium, used], 'backpack', actual[0], 2 * rank);
    blocked += actual[3];
    slots.write([tier, rank, belt, premium, used], actual);
  }
}
assert.equal(Object.keys(witnesses).length, 7);
console.log(JSON.stringify({ fifo: summary, capacity: { rows: slots.close(), full, blocked }, witnesses,
  invalidBoundaryProbes: 4, mismatches: 0 }, null, 2));
