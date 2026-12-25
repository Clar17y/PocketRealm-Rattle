// Node 24. Gathering with a guild's tax and extra yield, also during events,
// against the pinned gathering route. PROBE|--reference-only [GAME]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {gather, resources, zones} from './harvest-reference.mjs';

const probe = process.argv[2];
if (!probe) throw Error('Usage: node realm/checks/guild_gather_replay.mjs PROBE|--reference-only [GAME]');
const at = Date.UTC(2028, 2, 1) + 123;
const cell = new DataView(new ArrayBuffer(8));
const bits = x => { cell.setFloat64(0, x); return cell.getBigUint64(0); };
// A step of the upgrade scaled by one to ten active members, the best project
// and a specialization on top.
const shares = [...new Set([0, 0.1, 0.2, 0.3].flatMap(step => [1, 2, 3, 7, 9, 10].flatMap(active =>
  [0, 0.05, 0.1, 0.15, 0.3].map(more => step * Math.min(active * 0.1, 1) + more))))];
const taxes = [0, 1, 3, 5, 6, 7, 10, 13, 17, 19, 20];
// One event of a zone, one of the world, and both.
const events = [1, 1.25, 1.5, 1 - 0.25, 1 - 0.3, 1.25 * (1 + 0.35), (1 - 0.25) * (1 - 0.3), 1.25 * (1 - 0.3)];
const offers = [29, 30, 31, 32, 33, 35, 37, 38, 59, 60, 64, 75, 76, 100, 329, 1000, 9999, 95040, 95041];
const pick = (list, i) => list[i % list.length];
const rows = [], answers = [];
const counts = {gathered:0, refusedByTax:0, dearer:0, moreYield:0, fewerActions:0, emptied:0, dearEvent:0, richEvent:0};
async function run(base, luck, tax, share, event) {
  const expected = await gather(...base, luck, event, tax, share);
  rows.push([6, ...base, luck, tax, bits(share), bits(event)].join(' '));
  answers.push((Array.isArray(expected) ? ['OK', ...expected] : ['ERR', expected]).join('\t'));
  const plain = await gather(...base, luck, event);
  if (!Array.isArray(expected)) {
    if (expected === 'TAXED_OFFER') { counts.refusedByTax += Array.isArray(plain); assert.ok(tax); }
    else assert.equal(expected, plain);
    return;
  }
  counts.gathered++;
  // Nobody pays more than the offer.
  const cost = plain[3] / plain[2];
  assert.ok(expected[3] <= base[6] && expected[3] >= expected[2] * cost && cost >= 30);
  counts.dearer += expected[3] > expected[2] * cost;
  counts.dearEvent += tax && share && cost > 30;
  counts.richEvent += tax && share && event > 1;
  counts.moreYield += expected[2] === plain[2] && expected[4] > plain[4];
  counts.fewerActions += expected[2] < plain[2];
  counts.emptied += !expected[0];
}
let i = 0;
for (const [id, node] of resources.entries()) {
  const need = node.levelRequired, zone = zones.findIndex(z => z.id === node.zoneId);
  assert.equal(zones[zone].zoneType, 'wild');
  for (const tax of taxes) for (const offer of offers) for (const level of new Set([need, Math.min(need + 3, 100), 100])) {
    const size = pick([node.maxCapacity, node.minCapacity, 7, 1], i);
    const base = [id, size, 0, at, at + pick([0, 3600000, 86400000], i), zone, offer, level, i % 2, Math.imul(i + 1, 0x9e3779b1) >>> 0];
    await run(base, pick([0, 3, 10], i), tax, pick(shares, i * 7 + 1), pick(events, i * 3 + (i >> 3)));
    i++;
  }
}
// Every share alone, where one more unit shows.
for (const share of shares) for (const offer of [30, 90, 300, 3000]) for (const id of [0, 7, resources.length - 1]) {
  const node = resources[id], zone = zones.findIndex(z => z.id === node.zoneId);
  await run([id, node.maxCapacity, 0, at, at, zone, offer, node.levelRequired, 0, i++], 0, 0, share, 1);
}
for (const [key, count] of Object.entries(counts)) assert.ok(count > 0, 'Missing ' + key);

const input = rows.join('\n') + '\n', output = answers.join('\n') + '\n';
if (probe !== '--reference-only') {
  const ask = text => execFileSync(probe, [], {input:text, encoding:'utf8', env:{}, timeout:120000, maxBuffer:64 * 1024 ** 2}).split('\n');
  const actual = ask(input);
  assert.equal(actual.pop(), '');
  assert.equal(actual.length, rows.length);
  for (const [i, row] of rows.entries()) assert.equal(actual[i], answers[i], row);
  // The same rows without tax, yield or events must not agree.
  for (const cut of [{12:'0'}, {13:'0'}, {14:bits(1)}]) {
    const changed = ask(rows.map(row => row.split(' ').map((x, k) => cut[k] ?? x).join(' ')).join('\n') + '\n');
    assert.ok(changed.some((line, i) => line !== answers[i]) && changed.length === rows.length + 1);
  }
  assert.deepEqual(ask('6 0 80 0 ' + [at, at, 1, 30, 1, 0, 1, 0, 21, 0, bits(1)].join(' ') + '\n'), ['ERR\tbad terms', '']);
}
const hash = data => createHash('sha256').update(data).digest('hex');
console.log(JSON.stringify({revision, compared:probe !== '--reference-only', nodes:resources.length, taxes, offers,
  shares:shares.length, events:events.length, rows:rows.length, counts, input_sha256:hash(input), output_sha256:hash(output)}));
