// Node 24. node realm/checks/api_replay.mjs PROBE RECORDINGS
// RECORDINGS holds what the original answered. Send each of those requests through the probe and compare every answer
// that is given before the rules of the game: no such route, not signed in, no administrator, wrong fields.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {readFileSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import {gunzipSync} from 'node:zlib';

const [probe, folder] = process.argv.slice(2);
const table = new Map();
const heads = new Set();
for (const [, method, path, guards, head] of readFileSync(new URL('../api/src/routes.rt', import.meta.url), 'utf8')
  .matchAll(/^ {4}row\((\w+), "([^"]+)", &\[(.*)\], heads::(\w+::\w+)\),$/gm)) {
  heads.add(head);
  table.set(`${method.toUpperCase()} ${path}`, guards.replace(/Limit\(\w+\)/g, '').match(/\w+/g) ?? []);
}
assert.equal(heads.size, table.size);
const known = JSON.parse(readFileSync(join(folder, 'routes.json')));
const names = {authenticate: 'SignedIn', requireActiveSeason: 'Season', requireAdmin: 'Admin'};
assert.deepEqual([...table.keys()].sort(), [...known.included].sort());
for (const [route, guards] of Object.entries(known.guards)) assert.deepEqual(table.get(route), guards.map(name => names[name]), route);

function* cases(value) {
  if (Array.isArray(value)) for (const item of value) yield* cases(item);
  else if (value && typeof value === 'object') {
    if (value.requests && value.responses) yield value;
    else for (const item of Object.values(value)) yield* cases(item);
  }
}

// The fixtures give user d the role of an administrator.
const senders = {invalid: 'unknown', expired: 'unknown', d: 'admin', retired: 'admin'};
const count = {requests: 0, compared: 0, rules: 0, needsState: 0, unreadable: 0};
const lines = [], answers = [];
const fieldErrors = new Set([
  'VALIDATION_ERROR', 'UNKNOWN_NPC', 'INVALID_QUERY', 'INVALID_CATEGORY', 'BOSS_SIGNUP_FAILED',
  'WEAK_PASSWORD', 'INVALID_NAME', 'INVALID_TAG', 'INVALID_PROJECT', 'INVALID_UPGRADE', 'INVALID_EXCHANGE',
]);
for (const file of readdirSync(folder).filter(name => name.endsWith('.json.gz')).sort()) {
  for (const {name, requests, responses} of cases(JSON.parse(gunzipSync(readFileSync(join(folder, file)))))) {
    requests.forEach((request, i) => {
      const response = responses[i];
      if (!request.method || !response) return;
      count.requests++;
      const headers = request.headers ?? {};
      let body = request.raw ?? (request.body === undefined ? undefined : JSON.stringify(request.body));
      if (body !== undefined && !/json/.test(headers['content-type'] ?? 'json')) body = undefined;
      const isOwn = headers.authorization !== undefined;
      const sender = isOwn || !request.who ? 'nobody' : senders[request.who] ?? 'player';
      const id = headers['x-request-id'] ?? '';
      const error = response.json?.error ?? {};
      if (error.code === 'INTERNAL_ERROR' && (request.raw !== undefined || headers.origin)) return void count.unreadable++;
      if (['SEASON_ENDED', 'SEASON_STATE_UNAVAILABLE', 'RATE_LIMITED'].includes(response.json?.code ?? error.code)) return void count.needsState++;
      const path = request.url.split('?')[0];
      const byFields = fieldErrors.has(error.code)
        || (error.code === 'INVALID_TEMPLATE' && path === '/api/v1/admin/events/spawn')
        || (error.code === 'INVALID_ITEM' && path === '/api/v1/expedition/shop/purchase')
        || (error.code === 'INVALID_TIER' && path.endsWith('/upgrades/activate'))
        || (error.code === 'INVALID_TURNS' && path === '/api/v1/exploration/estimate');
      const isEarly = byFields || error.code === 'UNAUTHORIZED'
        || error.message === 'Invalid or expired token' || error.message === 'Admin access required';
      lines.push([request.method, request.url, sender, body === undefined ? '-' : Buffer.from(body).toString('hex'), id].join('\t'));
      answers.push({name: `${file.split('.')[0]}/${name}`, error, isRoute: response.json !== undefined || response.status !== 404,
        early: isEarly ? `${response.status}\t${JSON.stringify(response.json)}` : null});
    });
  }
}

const run = spawnSync(probe, {input: lines.join('\n') + '\n', maxBuffer: 2 ** 30});
assert.equal(run.status, 0, String(run.stderr));
const got = run.stdout.toString().trimEnd().split('\n');
assert.equal(got.length, lines.length);
const wrong = [], codes = {};
got.forEach((line, i) => {
  const {name, error, early, isRoute} = answers[i];
  const path = line.startsWith('RULES\t') ? line.slice(6) : null;
  if (early === null) {
    if (path === null && !(line === 'NO ROUTE' && !isRoute)) wrong.push([name, 'unexpected refusal or missing route']);
    else count.rules++;
  } else if (line === early) {
    count.compared++;
    codes[error.code] = (codes[error.code] ?? 0) + 1;
  } else wrong.push([name, error.code, 'status or JSON differs']);
});
for (const each of wrong.slice(0, 20)) console.error(each.join('\n  '));
console.log(JSON.stringify({node: process.version, routes: table.size, ...count, codes, different: wrong.length}));
if (wrong.length) process.exit(1);
