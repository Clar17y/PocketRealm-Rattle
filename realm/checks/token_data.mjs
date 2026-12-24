// Offline check by default. Regenerate with --write --game ../turns-lab.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';

const revision = '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31';
const {values} = parseArgs({options: {game: {type: 'string'}, write: {type: 'boolean'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/', import.meta.url));
function original(file) {
  return execFileSync('git', ['-C', game, 'show', revision + ':packages/database/prisma/' + file], {
    encoding: 'utf8', env: {...process.env, GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: 'none'},
  });
}

// The seeded objects have no enabled override. Read literals only, without
// loading the database client or running the seeder's main function.
const schema = original('schema.prisma').match(/model ShopItem \{([^}]+)\}/);
assert.match(schema[1], /\benabled\s+Boolean\s+@default\(true\)/);
const block = original('seed.ts').match(/async function seedShopItems\(\) \{[^]*?const items = \[([^]*?)\];/);
assert.ok(block);
const fields = 'key name description cost category weeklyLimit lifetimeLimit buffType buffValue buffUses sortOrder';
const items = block[1].split('\n').map(s => s.trim()).filter(s => s && !s.startsWith('//')).map(line => {
  assert.match(line, /^\{ [^{}\\]+ \},$/);
  const json = line.slice(0, -1).replace(/([{,] )(\w+): /g, '$1"$2": ').replaceAll("'", '"');
  const item = JSON.parse(json);
  assert.equal(Object.keys(item).join(' '), fields);
  return item;
});
assert.equal(items.length, 18);
assert.equal(new Set(items.map(p => p.key)).size, items.length);

function uint(n) {
  assert.ok(Number.isInteger(n) && n >= 0 && n <= 0xffffffff);
  return n;
}
function literal(s) {
  assert.equal(typeof s, 'string');
  assert.doesNotMatch(s, /[\x00-\x1f]/);
  return JSON.stringify(s);
}

const rows = items.map((p, id) => {
  assert.ok(p.cost > 0 && p.sortOrder > (items[id - 1]?.sortOrder ?? 0));
  for (const limit of [p.weeklyLimit, p.lifetimeLimit]) assert.ok(limit === null || limit > 0);
  assert.equal(p.buffType !== null, p.buffUses > 0);
  const amount = Math.round((p.buffValue ?? 0) * 100);
  assert.equal(amount / 100, p.buffValue ?? 0);
  const values = [literal(p.key), literal(p.name), literal(p.description), literal(p.category),
    uint(p.cost), uint(p.weeklyLimit ?? 0), uint(p.lifetimeLimit ?? 0), literal(p.buffType ?? ''),
    uint(amount), uint(p.buffUses ?? 0), uint(p.sortOrder)];
  return '        ' + id + ' => (' + values.join(', ') + '),';
});

// Pin the prices in the ledger equation and the effects delivered locally.
assert.deepEqual([1, 3, 4].map(i => {
  const p = items[i];
  return [p.key, p.cost, p.weeklyLimit, p.lifetimeLimit, p.buffType, p.buffValue, p.buffUses];
}), [
  ['talent_reset_scroll', 40, 1, null, null, null, null],
  ['forge_luck_scroll', 35, 2, null, 'forge_luck', 2, 3],
  ['forge_protection_scroll', 75, 2, null, 'forge_protection', 1, 1],
]);

const names = 'key, name, description, category, cost, weekly, lifetime, buff, amount, uses, order';
const source = [
  '// Generated from ' + revision + ' by node realm/checks/token_data.mjs --write',
  'use super::Product;',
  '',
  'pub const COUNT: u32 = ' + items.length + ';',
  '',
  '#[total]',
  'pub fn product(id: u32) -> Option<Product>',
  '    ensures outside { 18 ≤ id → result ≡ None }',
  '{',
  '    if id >= COUNT { return None; }',
  '    let (' + names + ') = match id {',
  ...rows,
  '        _ => return None,',
  '    };',
  '    Some(Product { ' + names + ' })',
  '}',
  '',
].join('\n');
const path = new URL('../tokens/src/data.rt', import.meta.url);
if (values.write) writeFileSync(path, source);
assert.ok(readFileSync(path, 'utf8').replaceAll('\r\n', '\n') === source,
  'Shop data differs from the pinned seed. Regenerate with --write.');
console.log(revision, items.length, 'enabled shop products match', createHash('sha256').update(source).digest('hex'));
