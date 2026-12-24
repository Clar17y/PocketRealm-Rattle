// Freeze both byte streams before starting the binary. The reference has
// no dependency on the generated catalogue, the probe or its output.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { parseArgs } from 'node:util';
import { revision } from '../../inventory/pinned.mjs';
import { produce } from './produce-reference.mjs';

const stream = (rows, key) => Buffer.from(rows.map(row => row[key]).join('\n') + '\n');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');

export function compare(rows, actual) {
  const expected = stream(rows, 'expected');
  if (expected.equals(actual)) return;
  let byte = 0, index = 0;
  while (byte < expected.length && expected[byte] === actual[byte]) {
    if (expected[byte++] === 10) index++;
  }
  const row = rows[index];
  throw Error('Probe mismatch at byte ' + byte + ', row ' + (index + 1) +
    ' input ' + JSON.stringify(row?.input) + ' expected ' + JSON.stringify(row?.expected ?? '<EOF>') +
    ' actual bytes from mismatch ' + actual.subarray(byte, byte + 32).toString('hex'));
}

async function replay() {
  const { values, positionals } = parseArgs({ allowPositionals: true,
    options: { game: { type: 'string' }, 'reference-only': { type: 'boolean' } } });
  const referenceOnly = values['reference-only'] ?? false;
  if (positionals.length !== (referenceOnly ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/produce_replay.mjs BINARY|--reference-only [--game PATH]');
  }

  const rows = await produce(values.game);
  const input = stream(rows, 'input'), expected = stream(rows, 'expected');
  const input_sha256 = hash(input), output_sha256 = hash(expected);
  // Pin the independently observed corpus, including case order and final LF.
  assert.equal(input_sha256, '3730ce040624084b12ff487b7e3ac4a0fdbe3988dd152ed1f4289590fc7f6970');
  assert.equal(output_sha256, '575b22588fcfa8f16b2f1ff61fb40c2fcee2e8da94afdc3a68c294abaee2e8ca');
  assert.equal(new Set(rows.map(row => row.input)).size, rows.length);
  const sources = {}, outcomes = {}, paid = new Set(), gear = new Set();
  for (const { input, code, source } of rows) {
    sources[source] = (sources[source] ?? 0) + 1;
    outcomes[code] = (outcomes[code] ?? 0) + 1;
    const id = Number(input.split(' ')[3]);
    if (code === 'OK') {
      assert.equal(source, 'service');
      paid.add(id);
    }
    if (id >= 59 && code === 'BACKPACK_FULL') gear.add(id);
  }
  assert.deepEqual([...paid], Array.from({ length: 59 }, (_, i) => i));
  assert.deepEqual([...gear], Array.from({ length: 137 }, (_, i) => i + 59));
  if (!referenceOnly) {
    const output = execFileSync(positionals[0], [], {
      input, env: {}, timeout: 60000, maxBuffer: 4 * 1024 ** 2,
    });
    compare(rows, output);
  }
  console.log(JSON.stringify({ revision, referenceOnly, rows: rows.length, sources, outcomes,
    stackableRecipesPaid: paid.size, equipmentPreflights: gear.size,
    input_sha256, output_sha256,
    modeled: ['synthetic levels, inventories and bank', 'quantity schema without Zod or HTTP',
      'no external effects, real locks or gear rolls', 'local stack bounds and malformed requests'] }));
}

if (import.meta.main) await replay();
