// An isolated clock and an ordered tape of up to three observed snapshots.
import assert from 'node:assert/strict';
import { closeSync, openSync, writeSync } from 'node:fs';
import { observe, expiryProbe } from './game.mjs';

function grid(name) {
  const dst = 'ordered/bank/' + name;
  const a = openSync(dst + '.in', 'w'), b = openSync(dst + '.expected', 'w');
  let id = 0;
  return {
    add(input, output) {
      id++;
      const row = id + '\t' + input.join('\t') + '\n';
      const result = id + '\t' + output.join('\t') + '\n';
      if (writeSync(a, row) !== row.length || writeSync(b, result) !== result.length) throw Error('Short write');
    },
    finish() {
      closeSync(a);
      closeSync(b);
      return id;
    },
  };
}

function model(tier, refund, amount, tape) {
  const fail = (code, reads, writes) => [code, reads, writes.length, 0, 0, 0, 0, -1];
  const cap = tier ? 95040 : 64800;
  const speed = tier ? 110 : 100;
  const writes = [];
  if (!Number.isInteger(amount) || amount < 1) return { answer: fail(1, 0, writes), attempts: writes };
  for (let i = 0; i < 3; i++) {
    const [present, stored, fraction, ms, matched] = tape[i];
    if (!present) return { answer: fail(2, i+1, writes), attempts: writes };
    const total = 100 * stored + fraction + Number(BigInt(ms) / 1000n) * speed;
    const previous = Math.min(cap, Math.floor(total / 100));
    if (!refund && previous < amount) return { answer: fail(3, i+1, writes), attempts: writes };
    const after = refund ? Math.min(cap, previous + amount) : previous - amount;
    const saved = after === cap ? 0 : total % 100;
    writes.push([after, saved, matched]);
    if (matched) {
      const gap = (cap - after) * 100 - saved;
      const ticks = gap ? 1 + Math.floor((gap - 1) / speed) : 0;
      if (ticks) assert.ok((ticks - 1) * speed < gap && gap <= ticks * speed);
      return { answer: [0, i+1, writes.length, previous, after, saved, amount, ticks ? ticks*1000 : -1],
        attempts: writes };
    }
  }
  return { answer: fail(4, 3, writes), attempts: writes };
}

const calls = grid('calls'), proposals = grid('proposals'), choices = grid('choices');
const distinct = new Set();
const witnesses = {};
let caseId = 0;
function witness(fault, field, original, changed) {
  if (original !== changed && !witnesses[fault]) witnesses[fault] = { row: caseId, field, original, changed };
}
const counts = { statuses: [0, 0, 0, 0, 0], reads: [0, 0, 0, 0], updates: [0, 0, 0, 0],
  lostComparisons: 0, successAfterRetry: 0, insufficientAfterConflict: 0, missingAfterConflict: 0,
  nonzeroAfterFullSpend: 0, refundsAboveNetIncrease: 0, refundsReducingStoredBalance: 0 };
async function check(tier, refund, amount, tape) {
  caseId++;
  const result = await observe(tier, refund, amount, tape);
  assert.deepEqual(result, model(tier, refund, amount, tape));
  const [code, reads, updates, previous, balance, progress, reported] = result.answer;
  const cap = tier ? 95040 : 64800;
  counts.statuses[code]++;
  counts.reads[reads]++;
  counts.updates[updates]++;
  if (!code) {
    counts.successAfterRetry += Number(reads > 1);
    counts.nonzeroAfterFullSpend += Number(!refund && previous === cap && progress > 0);
    counts.refundsAboveNetIncrease += Number(refund && reported > balance - previous);
    counts.refundsReducingStoredBalance += Number(refund && balance < tape[reads - 1][1]);
  }
  counts.insufficientAfterConflict += Number(code === 3 && reads > 1);
  counts.missingAfterConflict += Number(code === 2 && reads > 1);
  // First reference row that distinguishes each fault. The erroneous
  // expression is evaluated here because rejected builds cannot execute.
  if (code === 1) witness('invalid-as-missing', 'code', code, 2);
  if (code === 3 && reads === 3) witness('retry-insufficient', 'code', code, 4);
  if (code === 4) witness('accept-conflict', 'code', code, 0);
  if (!code && !refund && previous === cap) witness('clear-on-read-cap', 'progress', progress, 0);
  if (!code && refund && previous === balance) witness('report-zero-refund', 'reported', reported, 0);
  if (reads === 3) witness('stop-at-two', 'reads', reads, 2);
  if (code === 2) witness('count-missing-write', 'updates', updates, reads);
  if (!code && !tier) witness('drop-free-carry', 'progress', progress, 0);
  const input = [tier, refund, amount, ...tape.flat()];
  distinct.add(input.join('\t'));
  calls.add(input, result.answer);
  result.attempts.forEach(([after, saved, matched], i) => {
    if (!matched) counts.lostComparisons++;
    const [, stored, carry, ms] = tape[i];
    proposals.add([tier, refund, amount, stored, carry, ms], [after, saved]);
  });
}

const absent = [0, 0, 0, 0, 0];
const maxMs = 31_536_000_999;
for (const tier of [0, 1]) {
  const cap = tier ? 95040 : 64800;
  const stores = new Set([0, 1, 2, 100, cap-2, cap-1, cap, cap+1, 86400, 95039, 95040, 95041]);
  for (const refund of [0, 1]) {
    for (const stored of stores) for (let carry = 0; carry < 100; carry++) {
      for (const ms of [0, 1, 499, 500, 999, 1000, 1001, 8999, 9000, 10000, 2**32, maxMs]) {
        const current = [1, stored, carry, ms, 1];
        for (const amount of new Set([1, 2, Math.max(1, stored), cap, cap+1, 95042])) {
          await check(tier, refund, amount, [current, absent, absent]);
        }
      }
    }

    const snapshots = [absent, [1, 0, 0, 999, 1], [1, cap-1, 0, 9000, 0],
      [1, 77, 99, 1000, 1], [1, 10, 55, 999, 0], [1, 95040, 90, 0, 1]];
    for (const amount of [0, 1, 10, 11, cap, 95042]) {
      for (const a of snapshots) for (const b of snapshots) for (const c of snapshots) {
        await check(tier, refund, amount, [a, b, c]);
      }
    }
    for (const invalid of [-1, 0.5]) {
      const s = [snapshots[2], absent, absent];
      assert.deepEqual(await observe(tier, refund, invalid, s), model(tier, refund, invalid, s));
    }
  }
}

let seed = 20261222;
function draw(limit) {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return (seed >>> 0) % limit;
}
for (let i = 0; i < 30000; i++) {
  const tape = Array.from({ length: 3 }, () => [Number(draw(10) > 0), draw(95042), draw(100),
    draw(96000000), draw(2)]);
  await check(draw(2), draw(2), 1 + draw(95042), tape);
}

// Exercise the selector over its full declared numeric domain. Some triples
// (e.g. invalid input after a conflict) cannot arise from a fixed real request.
for (let a = 0; a < 5; a++) for (let b = 0; b < 5; b++) for (let c = 0; c < 5; c++) {
  const tape = [a, b, c];
  let i = 0;
  while (i < 2 && tape[i] === 4) i++;
  choices.add(tape, [tape[i], a === 1 ? 0 : i + 1, i + Number(tape[i] === 0 || tape[i] === 4)]);
}
const expiry = await expiryProbe();
const lapseRefund = await observe(0, 1, 1, [[1, 95040, 0, 0, 1], absent, absent]);
assert.deepEqual(lapseRefund.answer, [0, 1, 1, 64800, 64800, 0, 1, -1]);
assert.deepEqual(lapseRefund.attempts, [[64800, 0, 1]]);
assert.equal(Object.keys(witnesses).length, 8);
console.log(JSON.stringify({ calls: calls.finish(), distinctCalls: distinct.size,
  proposals: proposals.finish(), choices: choices.finish(),
  counts, expiry, lapseRefund, witnesses, additionalInvalidInputs: 8, mismatches: 0 }, null, 2));
