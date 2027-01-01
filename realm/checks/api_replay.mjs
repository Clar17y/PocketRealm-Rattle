// Node 24. node realm/checks/api_replay.mjs PROBE RECORDINGS [GAME]
// RECORDINGS holds what the original answered. Send each of those requests through the probe and compare every answer
// that is given before the rules of the game: no such route, not signed in, no administrator, wrong fields.
import assert from 'node:assert/strict';
import {isDeepStrictEqual} from 'node:util';
import {routes} from './api_schemas.mjs';
import {boundaries} from './api_boundaries.mjs';
import {spawnSync} from 'node:child_process';
import {readFileSync, readdirSync} from 'node:fs';
import {join} from 'node:path';
import {gunzipSync} from 'node:zlib';

const [probe, folder] = process.argv.slice(2);
const table = new Map();
const handlers = new Map();
const heads = new Set();
for (const [, method, path, guards, head] of readFileSync(new URL('../api/src/routes.rt', import.meta.url), 'utf8')
  .matchAll(/^ {4}row\((\w+), "([^"]+)", &\[(.*)\], heads::(\w+::\w+)\),$/gm)) {
  heads.add(head);
  handlers.set(method.toUpperCase() + ' ' + path, head);
  table.set(`${method.toUpperCase()} ${path}`, guards.replace(/Limit\(\w+\)/g, '').match(/\w+/g) ?? []);
}
assert.equal(heads.size, table.size);
// The original has these only since January 2027. The recordings and the pinned source are older.
for (const route of ['GET /api/v1/raids', 'POST /api/v1/raids', 'POST /api/v1/raids/abandon', 'POST /api/v1/raids/fight']) {
  assert(table.delete(route), route);
}
const known = JSON.parse(readFileSync(join(folder, 'routes.json')));
const names = {authenticate: 'SignedIn', requireActiveSeason: 'Season', requireAdmin: 'Admin'};
const inventory = [...known.included, ...Object.keys(known.excluded)].sort();
// Road scenes (realm/online/ROADS.md) and the endless dungeon belong to later originals.
const laterRoutes = ['GET /api/v1/road-scenes/current', 'POST /api/v1/road-scenes/choose', 'GET /api/v1/dungeon',
  ...['bonus', 'enter', 'fight', 'leave', 'round', 'start'].map(name => 'POST /api/v1/dungeon/' + name)];
assert.deepEqual([...table.keys()].sort(), [...inventory, ...laterRoutes].sort());
for (const [route, guards] of Object.entries(known.guards)) assert.deepEqual(table.get(route), guards.map(name => names[name]), route);

const plan = routes();
const wrong = [], codes = {};
assert.equal(plan.length, 278);
assert.deepEqual(plan.map(r => r.method + ' ' + r.path).sort(), inventory);
for (const route of Object.keys(known.excluded)) {
  const expected = route === 'DELETE /api/v1/discord/link' ? ['SignedIn']
    : route === 'GET /api/v1/admin/premium/purchases/:playerId' ? ['SignedIn', 'Admin']
    : route === 'POST /api/v1/premium/webhook/stripe' ? [] : ['Bot'];
  assert.deepEqual(table.get(route), expected, route);
}
for (const {method, path, head} of plan) {
  if (handlers.get(method + ' ' + path) !== head) wrong.push([method + ' ' + path, 'wrong handler']);
}
function match(method, path) {
  const parts = path.split('/');
  return plan.find(r => {
    if (r.method !== method) return false;
    const form = r.path.split('/');
    return parts.length === form.length && form.every((p, i) => p.startsWith(':') ? !!parts[i] : p === parts[i]);
  });
}

function* cases(value) {
  if (Array.isArray(value)) for (const item of value) yield* cases(item);
  else if (value && typeof value === 'object') {
    if (value.requests && value.responses) yield value;
    else for (const item of Object.values(value)) yield* cases(item);
  }
}

// The server reads an address (realm/online/app/src/entry.rt) and the start of a body (realm/online/door/src/policy.rt)
// before the library gets them. This reads the address with Node's decoder. The first 1,000 pairs of a query count,
// those without a name or with `__proto__` don't, and what can't be decoded stays as it is.
function plain(text) {
  const spaced = text.replaceAll('+', ' ');
  try { return decodeURIComponent(spaced); } catch { return spaced; }
}
function address(url) {
  const [path, query] = url.split(/\?(.*)/s);
  if (query === undefined) return path;
  const pairs = query.split('&').slice(0, 1000).map(pair => pair.split(/=(.*)/s).slice(0, 2).map(plain));
  return path + '?' + pairs.filter(([name]) => name && name !== '__proto__').map(pair => pair.map(encodeURIComponent).join('=')).join('&');
}
function isDecodable(path) {
  try { decodeURIComponent(path); return true; } catch { return false; }
}

// Supply the account role at the time of the request. Two fixtures change it with the token still valid.
const senders = {invalid: 'unknown', expired: 'unknown', d: 'admin', retired: 'admin'};
function senderFor(suite, name, request, route, headers) {
  if (route?.bot && headers['x-pocketrealm-bot-key']?.trim() === 'local-fixture-key-between-bot-and-server') return 'bot';
  if (headers.authorization !== undefined) return headers.authorization.startsWith('Bearer ') ? 'unknown' : 'nobody';
  const {who} = request;
  if (!who) return 'nobody';
  if (suite === 'pay-access' && who === 'd' && name.startsWith('revoked-')) return 'player';
  if (suite === 'pay-access' && who === 'b' && name.startsWith('promoted-')) return 'admin';
  if (suite === 'push-spawn' && who === 'd' && name === 'demoted') return 'player';
  return senders[who] ?? 'player';
}
const count = {requests: 0, compared: 0, rules: 0, deferred: 0, needsState: 0, unreadable: 0};
const lines = [], answers = [];
// In the original, due boss rounds, guild membership or an activity lockout
// are checked before parsing fields. A failed guard still returns immediately.
const stateFirst = new Set([
  'GET /api/v1/boss/:id', 'POST /api/v1/boss/:id/signup',
  'GET /api/v1/expedition/history', 'GET /api/v1/guild/:id/log',
  'POST /api/v1/combat/start', 'POST /api/v1/exploration/start',
  'POST /api/v1/pvp/challenge', 'POST /api/v1/pvp/scout', 'POST /api/v1/training/fight',
]);
function marked(route, fieldError) {
  return Boolean(fieldError && route && stateFirst.has(route.method + ' ' + route.path));
}
// The attributes that came after the recordings pass. The part answers like the original while the shared numbers don't offer them.
const later = ['spirit', 'speed', 'perception'];
const fieldErrors = new Set([
  'VALIDATION_ERROR', 'UNKNOWN_NPC', 'INVALID_QUERY', 'BOSS_SIGNUP_FAILED',
  'WEAK_PASSWORD', 'INVALID_NAME', 'INVALID_TAG', 'INVALID_PROJECT', 'INVALID_UPGRADE', 'INVALID_EXCHANGE',
]);
for (const file of readdirSync(folder).filter(name => name.endsWith('.json.gz')).sort()) {
  const suite = file.split('.')[0];
  for (const {name, requests, responses} of cases(JSON.parse(gunzipSync(readFileSync(join(folder, file)))))) {
    requests.forEach((request, i) => {
      const response = responses[i];
      if (!request.method || !response) return;
      count.requests++;
      const headers = request.headers ?? {};
      let body = request.raw ?? (request.body === undefined ? undefined : JSON.stringify(request.body));
      const type = (headers['content-type'] ?? 'application/json').split(';')[0].trim().toLowerCase();
      if (type !== 'application/json') body = undefined;
      const path = request.url.split('?')[0];
      const route = match(request.method, path);
      const raw = route?.head === 'payments::stripe_hook';
      if (!raw && body?.startsWith('\ufeff')) body = body.slice(1);
      const sender = senderFor(suite, name, request, route, headers);
      const id = headers['x-request-id'] ?? '';
      const error = response.json?.error ?? {};
      if (!raw && error.code === 'INTERNAL_ERROR' &&
          (request.raw !== undefined || headers.origin || !isDecodable(path))) return void count.unreadable++;
      if (['SEASON_ENDED', 'SEASON_STATE_UNAVAILABLE', 'RATE_LIMITED'].includes(response.json?.code ?? error.code)) return void count.needsState++;
      // A round at an encounter site passes with any move. Without the tables for them the game refuses it like the original.
      const isLater = path === '/api/v1/admin/player/attributes' && later.some(key => Object.hasOwn(request.body?.attributes ?? {}, key))
        || route?.variant === 'SiteRound' && error.message?.startsWith("action: Invalid enum value. Expected 'template', received ");
      const byFields = (fieldErrors.has(error.code) && !isLater)
        || (error.code === 'INVALID_CATEGORY' && route?.variant !== 'DiscordRank')
        || (error.code === 'INVALID_TEMPLATE' && path === '/api/v1/admin/events/spawn')
        || (error.code === 'INVALID_ITEM' && path === '/api/v1/expedition/shop/purchase')
        || (error.code === 'INVALID_TIER' && path.endsWith('/upgrades/activate'))
        || (error.code === 'INVALID_TURNS' && path === '/api/v1/exploration/estimate');
      const isEarly = byFields || error.code === 'UNAUTHORIZED' || error.code === 'BOT_UNAUTHORIZED'
        || error.message === 'Invalid or expired token' || error.message === 'Admin access required';
      lines.push([request.method, address(request.url), sender, body === undefined ? '-' : Buffer.from(body).toString('hex'), id].join('\t'));
      // A locked player with an empty target gets a state refusal before the deferred field error.
      const deferred = ['/api/v1/pvp/scout', '/api/v1/pvp/challenge'].includes(path)
        && ['ENCOUNTER_SITE_LOCKED', 'EXPEDITION_LOCKED'].includes(error.code) && request.body?.targetId === undefined;
      answers.push({name: `${suite}/${name}`, error, route, deferred,
        marked: marked(route, byFields || deferred),
        isRoute: response.json !== undefined || response.status !== 404,
        // The history can also show the floors of the dungeon alone.
        early: isEarly ? `${response.status}\t${JSON.stringify(response.json)}`.replace("'encounter_site_room' | ", "$&'dungeon_floor' | ") : null});
    });
  }
}

const generated = plan.flatMap(route => boundaries(route).map(row => ({
  ...row, marked: marked(route, row.error && row.error !== 'NO ROUTE' && row.error !== 'BOT_UNAUTHORIZED'),
})));
const coverage = {
  bounds: generated.filter(row => row.label.endsWith(' inside')).length,
  omitted: generated.filter(row => row.label.endsWith(' omitted')).length,
  objectDefaults: plan.flatMap(route => Object.values(route.groups)).filter(spec => spec.defaultEmpty).length,
  defaults: plan.flatMap(route => Object.values(route.groups)).flatMap(group => Object.values(group.fields))
    .filter(field => Object.hasOwn(field, 'default')).length,
};
for (const row of generated) lines.push(row.line);
const run = spawnSync(probe, {input: lines.join('\n') + '\n', maxBuffer: 2 ** 30});
if (run.error) throw run.error;
assert.equal(run.status, 0, String(run.stderr));
const got = run.stdout.toString().trimEnd().split('\n');
assert.equal(got.length, lines.length);
function checkGenerated(line, row) {
  const [kind, data, variant, text] = line.split('\t');
  if (row.error) {
    if (row.error === 'NO ROUTE') return line === 'NO ROUTE';
    const status = {BOSS_SIGNUP_FAILED: '500', BOT_UNAUTHORIZED: '401'}[row.error] ?? '400';
    return kind === status && JSON.parse(data).error.code === row.error;
  }
  return kind === 'RULES' && data === row.path && variant === row.variant && isDeepStrictEqual(JSON.parse(text), row.value);
}

got.forEach((reply, i) => {
  const line = reply.replace(/^DEFERRED\t/, '');
  const expected = answers[i] ?? generated[i - answers.length];
  if ((reply !== line) !== expected.marked) {
    wrong.push([expected.name ?? expected.label, expected.marked ? 'missing DEFERRED' : 'unexpected DEFERRED']);
    return;
  }
  if (i >= answers.length) {
    const row = expected;
    if (!checkGenerated(line, row)) {
      const [kind, data, variant, text] = line.split('\t');
      const fields = text ? JSON.parse(text) : {};
      const changed = Object.keys({...row.value, ...fields}).filter(k => !isDeepStrictEqual(fields[k], row.value?.[k]));
      wrong.push([row.label, 'expected ' + (row.error ?? row.variant), 'got ' + (variant ?? (data ? JSON.parse(data).error.code : kind)),
        'different fields ' + changed.join(',')]);
    }
    return;
  }
  const {name, error, early, route, isRoute, deferred} = answers[i];
  const [kind, data, variant] = line.split('\t');
  if (deferred) {
    if (kind === '400' && JSON.parse(data).error.code === 'VALIDATION_ERROR') {
      count.deferred++;
      count.needsState++;
    } else wrong.push([name, 'expected deferred target validation']);
  } else if (early === null) {
    if (route ? kind !== 'RULES' || data !== route.path || variant !== route.variant : line !== 'NO ROUTE' || isRoute)
      wrong.push([name, 'unexpected refusal, missing or different route']);
    else count.rules++;
  } else if (line === early) {
    count.compared++;
    codes[error.code] = (codes[error.code] ?? 0) + 1;
  } else wrong.push([name, error.code, 'status or JSON differs']);
});
for (const each of wrong.slice(0, 20)) console.error(each.join('\n  '));
console.log(JSON.stringify({node: process.version, routes: table.size, generated: generated.length, ...coverage, ...count, codes, different: wrong.length}));
if (wrong.length) process.exit(1);
