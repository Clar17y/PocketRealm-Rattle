// Freeze expected rows from the original services before starting the probe.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {pack, packScenarios} from './pack-reference.mjs';

const max = 0xffffffff, end = 0xffffffffffffffffn;
const flags = [0,1];
const quantities = [0,1,2,7,29,999999,1000000,max];
const range = n => Array.from({length:n}, (_,i) => i);
const neighbors = (...edges) => new Set(edges.flatMap(x => [x-1,x,x+1]).filter(x => x >= 0 && x <= max));

export function* requests() {
  for (const used of [...range(35),40,65]) {
    for (const champion of flags) for (const action of range(7)) for (const carried of flags) {
      if (used >= carried) yield [0, used, champion, action, carried];
    }
  }
  for (const carried of quantities) for (const stored of quantities) for (const first of flags) {
    for (const amount of neighbors(0, carried, stored, carried+stored, max)) {
      yield [1, carried, stored, first, amount];
    }
  }
  const sizes = [...quantities,1000001];
  for (const from of sizes) for (const to of sizes) {
    for (const amount of neighbors(0, from, 1000000-to, max)) yield [2, from, to, amount];
  }
  for (const created of [0n,1n,4294967295n,1800000000000n,2n**53n,end-600000n,end-599999n,end]) {
    for (const delta of [-1n,0n,1n,1000n,599998n,599999n,600000n,600001n,end]) {
      const now = created+delta;
      if (now >= 0n && now <= end) yield [3,created,now];
    }
  }
  for (const count of [0,1,2,3,4,5,12,32]) {
    const choices = new Set([0,1,2,Math.max(0,count-1),count,max]);
    const scripts = [[], [max,1,1,0,2,3,0,4], [count,0,count,0,1,max,3,2]];
    for (const a of choices) {
      scripts.push([a]);
      for (const b of choices) scripts.push([a,b]);
    }
    if (count >= 4) scripts.push(range(count).reverse());
    for (const free of [0,1,2,3,4,5,24,32]) {
      for (const picks of scripts) yield [4,count,free,picks.length,...picks];
    }
  }
  for (const free of [...range(34),max]) for (const carried of flags) yield [5,free,carried];
}

const sha256 = data => createHash('sha256').update(data).digest('hex');
const lines = rows => rows.join('\n') + '\n';
const operations = ['admission','consume','transfer','active','selection','grant'];

export function compare(input, expected, output) {
  const actual = output.split('\n');
  assert.equal(actual.pop(), '', 'Missing final probe newline');
  assert.equal(actual.length, input.length, 'Probe response count');
  for (const [i,want] of expected.entries()) {
    if (actual[i].replace(/[ \t]+/g,' ') !== want) {
      throw Error(`row ${i+1} [${input[i]}] expected ${want} actual ${JSON.stringify(actual[i])}`);
    }
  }
}

async function replay(probe) {
  const input = [], expected = [];
  const counts = Object.fromEntries(operations.map(name => [name,0]));
  const admissions = [0,0,0,0];
  let claims = 0, selected = 0, consumeErrors = 0, transferErrors = 0;
  for (const row of requests()) {
    const [op] = row;
    const result = await pack(...row);
    const request = row.join(' ');
    assert.ok(result.every(x => x === (x >>> 0)), request);
    assert.equal(result.length, [4,3,3,1,1+result[0],2][op], request);
    counts[operations[op]]++;
    if (op === 0) admissions[result[3]]++;
    if (op === 1) consumeErrors += result[0];
    if (op === 2) transferErrors += result[0];
    if (op === 4) {
      claims += Number(result[0] > 0);
      selected += result[0];
    }
    input.push(request);
    expected.push(result.join(' '));
  }
  assert.equal(new Set(input).size, input.length);
  assert.ok(admissions.every(n => n > 0) && claims && selected > claims && consumeErrors && transferErrors);
  const scenarios = await packScenarios();
  const transcript = lines(input);
  if (probe !== '--reference-only') {
    const output = execFileSync(probe, [], {
      input:transcript, encoding:'utf8', env:{}, timeout:60000, maxBuffer:4*1024**2,
    });
    compare(input, expected, output);
  }
  console.log(JSON.stringify({revision, rows:input.length, counts, admissions, consumeErrors,
    transferErrors, claims, selected, scenarios,
    modeled:['synthetic rows and rollback','Redis EX and GETDEL','typed inputs without Zod or HTTP',
      'neutral ancillary services','cache path for normal loot','unknown action','local stack bounds',
      'before creation'],
    input_sha256:sha256(transcript), output_sha256:sha256(lines(expected))}));
}

if (import.meta.main) {
  if (process.argv.length !== 3) throw Error('Usage: node realm/checks/pack_replay.mjs PROBE|--reference-only');
  await replay(process.argv[2]);
}
