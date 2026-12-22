// One outstanding batch at a time. Time the complete TSV call from Node,
// including encoding, pipe I/O, Rattle computation and parsing the response.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { hrtime } from 'node:process';
import { createInterface } from 'node:readline';
import { plan } from './bench.mjs';

const count = 8192;
const groups = [0, 1, 8, 64, 512, 4096];
const warmups = 6, repeats = 18;
function sample(file) {
  const lines = readFileSync(file, 'utf8').trimEnd().split('\n');
  assert.equal(lines.length, 356294);
  return Array.from({ length: count }, (_, i) => {
    const index = Math.floor((i + 0.5) * lines.length / count);
    const [id, ...fields] = lines[index].split('\t').map(Number);
    assert.equal(id, index + 1);
    return fields;
  });
}
const rows = sample('ordered/inventory/fifo.in').map(([amount, rollback, n, ...stacks]) => {
  assert.equal(stacks.length, n);
  return { amount, rollback, stacks: new Uint32Array(stacks) };
});
const expected = new Uint32Array(sample('ordered/inventory/fifo.expected').flat());
const output = new Uint32Array(count * 6);
const child = spawn(process.argv[2], ['serve'], { stdio: ['pipe', 'pipe', 'inherit'] });
const exited = once(child, 'exit');
const lines = createInterface({ input: child.stdout, crlfDelay: Infinity })[Symbol.asyncIterator]();

async function exchange(offset, size) {
  let text = '';
  for (let i = 0; i < size; i++) {
    const { amount, rollback, stacks } = rows[offset + i];
    text += (i + 1) + '\t' + amount + '\t' + rollback + '\t' + stacks.length;
    if (stacks.length) text += '\t' + stacks.join('\t');
    text += '\n';
  }
  // Drain stdout while stdin may still be flushing a long request.
  const writable = child.stdin.write(text + '\n') ? null : once(child.stdin, 'drain');
  for (let i = 0; i < size; i++) {
    const response = await lines.next();
    if (response.done) throw Error('Unexpected worker exit');
    const values = response.value.split('\t').map(Number);
    if (values.length !== 7 || values[0] !== i + 1) throw Error('Wrong worker response');
    for (let f = 0; f < 6; f++) {
      const v = values[f + 1];
      if (!Number.isInteger(v) || v < 0 || v > 0xffff_ffff) throw Error('Out-of-range response');
      output[6 * (offset + i) + f] = v;
    }
  }
  if ((await lines.next()).value !== '') throw Error('Missing response delimiter');
  if (writable) await writable;
}

async function measure(size) {
  output.fill(0xffff_ffff);
  const start = hrtime.bigint();
  if (size === 0) {
    for (let i = 0; i < rows.length; i++) {
      const { amount, rollback, stacks } = rows[i];
      plan(stacks, amount, rollback, output, 6 * i);
    }
  } else {
    for (let i = 0; i < count; i += size) await exchange(i, size);
  }
  const ns = Number(hrtime.bigint() - start);
  assert.deepEqual(output, expected);
  return ns;
}

const passes = [];
try {
  for (let round = 0; round < warmups + repeats; round++) {
    const ns = [];
    for (const slot of [0, 1, 5, 2, 4, 3]) {
      const size = groups[(round + slot) % groups.length];
      ns.push([size, await measure(size)]);
    }
    if (round >= warmups) passes.push(ns);
  }
  child.stdin.end();
  const [code, signal] = await exited;
  assert.equal(signal, null);
  assert.equal(code, 0);
  const cpu = readFileSync('/proc/self/status', 'utf8').match(/^Cpus_allowed_list:\s*(\d+)$/m);
  assert.ok(cpu, 'Expected a single logical CPU');
  const digest = file => createHash('sha256').update(readFileSync(file)).digest('hex');
  const metadata = {
    cpu: Number(cpu[1]), node: process.version, node_sha256: digest(process.execPath),
    worker_sha256: digest(process.argv[2]),
    transport_sha256: digest(new URL(import.meta.url)),
    plan_sha256: digest(new URL('bench.mjs', import.meta.url)),
    input_sha256: digest('ordered/inventory/fifo.in'),
    expected_sha256: digest('ordered/inventory/fifo.expected'),
  };
  console.log(JSON.stringify({ metadata, count, warmups, repeats, groups, passes }, null, 2));
} finally {
  if (child.exitCode === null && child.signalCode === null) child.kill();
}
