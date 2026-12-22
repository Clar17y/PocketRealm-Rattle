// Replay the unchanged calculator and service using in-memory item snapshots.
import assert from 'node:assert/strict';
import { closeSync, openSync, writeSync } from 'node:fs';
import { bulk, item, quote, single, INT_MAX } from './game.mjs';

const root = 'ordered/sales/';
function grid(name) {
  const a = openSync(root + name + '.in', 'w');
  const b = openSync(root + name + '.expected', 'w');
  let id = 0, rows = '', answers = '';
  function flush() {
    if (writeSync(a, rows) !== rows.length || writeSync(b, answers) !== answers.length) throw Error('Short write');
    rows = answers = '';
  }
  return {
    write(input, output) {
      id++;
      rows += id + '\t' + input.join('\t') + '\n';
      answers += id + '\t' + output.join('\t') + '\n';
      if (rows.length >= 262144) flush();
      return id;
    },
    close() { flush(); closeSync(a); closeSync(b); return id; },
  };
}

const prices = grid('quote');
let priceChanges = 0, firstPriceChange;
function recordPrice(base, rank, current, maximum) {
  const unit = quote(base, rank, current, maximum);
  const scaled = base * (2 ** rank);
  const rational = 2 * current < maximum ? Math.max(1, Math.floor(scaled * current / maximum)) : scaled;
  if (base && unit !== rational) {
    priceChanges++;
    firstPriceChange ??= { base, rank, current, maximum, unit, rational };
  }
  prices.write([base, rank, current, maximum], [unit]);
}
for (const base of [0, 1, 2, 3, 7, 10, 25, 50, 100, 101, 9999, 1_000_000])
for (let rank = 0; rank <= 4; rank++) {
  for (let maximum = 0; maximum <= 128; maximum++) {
    for (let current = 0; current <= maximum + 1; current++) recordPrice(base, rank, current, maximum);
    recordPrice(base, rank, 65536, maximum);
  }
  for (const maximum of [255, 1000, 65534, 65535]) {
    const half = Math.floor(maximum / 2);
    for (const current of [0, 1, half - 1, half, half + 1, 65535, 65536]) {
      recordPrice(base, rank, current, maximum);
    }
  }
}
assert.equal(quote(null, 4, 100, 200), 0);
assert.equal(quote(100, 1, 0, null), 200);
assert.equal(quote(100, 0, 29, 100), 28);

const sales = grid('sale');
const statuses = Array(7).fill(0);
let updates = 0, deletes = 0, overflows = 0, exactLimit = 0, rejectedWrites = 0;
let seed = 20261222;
function draw(n) {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return (seed >>> 0) % n;
}
async function record(row) {
  const answer = await single(row);
  const [status, , , , after, action, fits] = answer;
  statuses[status]++;
  if (action === 1) updates++;
  if (action === 2) deletes++;
  if (!status && after === INT_MAX) exactLimit++;
  if (!status && !fits) {
    overflows++;
    if (row[11] <= INT_MAX) {
      assert.equal(await single(row, { enforceInt: true }), null);
      rejectedWrites++;
    }
  }
  sales.write(row, answer);
}

// Include overlapping exclusion flags to check the service's error precedence.
for (let flags = 0; flags < 16; flags++)
for (const base of [0, 1, 100, 1_000_000])
for (let rank = 0; rank <= 4; rank++)
for (const [current, maximum] of [[0, 0], [0, 100], [29, 100], [49, 100], [50, 100],
  [51, 100], [65535, 65535], [65536, 1]])
for (const stock of [1, 7, 1_000_000])
for (const quantity of new Set([0, 1, stock - 1, stock, stock + 1, null]))
for (const gold of [0, INT_MAX]) {
  await record([flags & 1, (flags >> 1) & 1, (flags >> 2) & 1, (flags >> 3) & 1,
    base, rank, current, maximum, stock, quantity ?? 0, Number(quantity === null), gold]);
}
for (const gold of [0, INT_MAX - 201, INT_MAX - 200, INT_MAX - 199, 1_000_000_000_000_000]) {
  await record([1, 0, 0, 0, 100, 2, 25, 100, 5, 2, 0, gold]);
}
await record([1, 0, 0, 0, 1_000_000, 4, 65536, 65535, 1_000_000, 1_000_001, 1, 1_000_000_000_000_000]);
const absent = [0, 1, 1, 1, 100, 2, 0, 0, 1, 1, 0, 100];
assert.deepEqual(await single(absent, { absent: true }), [1, 0, 1, 0, 100, 0, 1]);
for (let i = 0; i < 100_000; i++) {
  const stock = 1 + draw(10000), maximum = 1 + draw(65535);
  await record([1, 0, 0, 0, 1 + draw(100000), draw(5), draw(maximum + 1), maximum, stock,
    1 + draw(stock), draw(2), draw(INT_MAX + 1)]);
}

// Fold one successful full-stack quote per first eligible ID, and compare
// the projected sequence with one call to the real bulk implementation.
const lines = grid('bulk');
const batches = [];
let repeated = 0, skipped = 0, sold = 0, rejectedBatches = 0;
async function recordBatch(catalogue, ids, gold) {
  const key = n => '00000000-0000-4000-8000-' + n.toString().padStart(12, '0');
  const items = catalogue.map((f, id) => [key(id), { ...item(f), id: key(id) }]);
  const result = await bulk(items, ids.map(key), gold);
  const remaining = new Map(catalogue.map((fields, id) => [id, fields]));
  let balance = gold;
  const removed = [];
  for (const id of ids) {
    const entry = remaining.get(id);
    const fields = [...(entry ?? [0, 0, 0, 0, 0, 0, 65536, 0, 1]), 0, 1, balance];
    const line = await single(fields, { absent: !entry });
    lines.write(fields, line);
    if (line[0] === 0) {
      remaining.delete(id);
      removed.push(key(id));
      balance += line[3];
    } else {
      skipped++;
    }
  }
  assert.deepEqual(result, { totalGoldEarned: balance - gold, newGold: balance,
    soldCount: removed.length, removed });
  if (balance > INT_MAX) {
    assert.equal(await bulk(items, ids.map(key), gold, true), null);
    rejectedBatches++;
  }
  repeated += ids.length - new Set(ids).size;
  sold += removed.length;
  batches.push([ids.length, gold, balance, removed.length]);
}

const normal = [1, 0, 0, 0, 100, 0, 29, 100, 10];
await recordBatch([normal, [1, 1, 0, 0, 100, 0, 0, 0, 1]], [1, 0, 0, 2], 0);
await recordBatch(Array.from({ length: 50 }, () => [1, 0, 0, 0, 1_000_000, 4, 65536, 0, 1_000_000]),
  Array.from({ length: 50 }, (_, i) => i), INT_MAX);
for (let i = 0; i < 4096; i++) {
  const catalogue = Array.from({ length: 12 }, () => [Number(draw(5) !== 0), Number(draw(8) === 0),
    Number(draw(8) === 0), Number(draw(8) === 0), draw(1001), draw(5), draw(101), 100, 1 + draw(500)]);
  await recordBatch(catalogue, Array.from({ length: 1 + draw(50) }, () => draw(15)), draw(INT_MAX + 1));
}
const groups = openSync(root + 'batches.tsv', 'w');
for (const batch of batches) {
  const text = batch.join('\t') + '\n';
  assert.equal(writeSync(groups, text), text.length);
}
closeSync(groups);
console.log(JSON.stringify({
  quotes: { rows: prices.close(), priceChanges, firstPriceChange },
  single: { rows: sales.close(), statuses, updates, deletes, overflows, exactLimit, rejectedWrites },
  bulk: { batches: batches.length, lines: lines.close(), repeated, skipped, sold, rejectedBatches },
}, null, 2));
