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

// Count observations directly, independently of how a comparison groups packets and broadcasts.
export function recordings() {
  const all = [...suites()];
  const steps = all.flatMap(suite => suite.steps);
  // The server replay also records HTTP deliveries alongside the socket events.
  for (const {messages} of steps) {
    for (const peer of Object.keys(messages)) if (peer.startsWith('outside:')) delete messages[peer];
  }
  const deliveries = steps.reduce((n, step) => n + Object.values(step.messages).flat().length, 0);
  const actions = steps.reduce((n, step) => n + step.requests.filter(request => request.event).length, 0);
  assert(deliveries > 0 && actions > 0, 'missing live recordings');
  return {all, deliveries, actions};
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
