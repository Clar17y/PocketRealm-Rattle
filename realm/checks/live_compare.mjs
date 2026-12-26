import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {readdirSync, readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';

export function* suites() {
  const root = 'online/reference/recordings';
  for (const name of readdirSync(root).sort()) {
    if (!name.endsWith('.json.gz')) continue;
    const data = JSON.parse(gunzipSync(readFileSync(root + '/' + name)));
    if (data.steps) yield data;
  }
}

export function compare(rows) {
  const probe = process.argv[2];
  assert(rows.length > 0 && probe);
  if (probe === '--reference-only') {
    console.log(rows.length, 'reference cases prepared, no native comparison');
    return;
  }
  const run = spawnSync(probe, [], {
    input: rows.map(([line]) => line + '\n').join(''), encoding: 'utf8', maxBuffer: 64 * 1024 * 1024,
  });
  if (run.error) throw run.error;
  assert.equal(run.status, 0, 'probe failed');
  const actual = run.stdout.split('\n');
  assert.equal(actual.pop(), '');
  assert.equal(actual.length, rows.length);
  rows.forEach(([, want], i) => {
    if (actual[i] !== want) throw Error('different output at case ' + (i + 1));
  });
  console.log(rows.length, 'native comparisons passed');
}
