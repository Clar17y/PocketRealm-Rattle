// Node 24. Compare the file of descriptions with the texts that the pinned
// TypeScript holds when it runs. Then look up every item, creature and place
// that the native game names.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {revision} from '../../inventory/pinned.mjs';
import {original} from './wiki-original.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const [file, game = resolve(root, 'game')] = process.argv.slice(2);
if (!file || process.argv.length > 4) throw Error('Usage: node realm/checks/lore_compare.mjs ASSETS/texts.tsv [GAME]');

const seeds = 'packages/database/prisma/seed-data/';
const pinned = original(game);
const {ITEM_FLAVOR_TEXT:items} = await pinned.open(seeds + 'flavorText.ts');
const {MOB_FLAVOR_TEXT:creatures} = await pinned.open(seeds + 'mobFlavorText.ts');
const {ZONE_FLAVOR_TEXT:places} = await pinned.open(seeds + 'zoneFlavorText.ts');
pinned.close();
const lines = [
  ...Object.entries(items).map(([name, text]) => ['item', name, text]),
  ...Object.entries(creatures).flatMap(([name, c]) => ['appearance', 'behavior', 'lore'].map(part => [part, name, c[part]])),
  ...Object.entries(places).flatMap(([name, p]) => [['arrival', name, p.arrivalText],
    ...Object.values(p.ambientTexts).map(text => ['mood', name, text])]),
];
for (const line of lines) assert.ok(line.every(part => part && !/[\t\r\n]/.test(part)), 'One line cannot hold ' + line[1]);
const text = readFileSync(file, 'utf8');
assert.equal(text, lines.map(line => line.join('\t') + '\n').join(''));

// All names in the native tables, and how many rows they come from.
function names(path, table, count) {
  const source = readFileSync(resolve(root, path), 'utf8').split('fn ' + table + '(')[1].split('\n}')[0];
  const found = [...source.matchAll(/=> \((?:"[^"]*", )?"([^"]*)", "[a-z0-9_]+"/g)].map(m => m[1]);
  assert.equal(found.length, count, path + ' ' + table);
  return found;
}
const page = [...readFileSync(resolve(root, 'realm/app/src/page.rt'), 'utf8')
  .matchAll(/^fn (?:item|goods|drop_item)\(index[\s\S]*?\n}/gm)].flatMap(m => [...m[0].matchAll(/=> \("[a-z0-9_]+", "([^"]+)"\)/g)].map(n => n[1]));
assert.equal(page.length, 18);
const atlas = readFileSync(resolve(root, 'realm/atlas/src/lib.rt'), 'utf8').split('fn name(')[1].split('}')[0];
const native = {
  item:[...page, ...names('realm/roster/src/data.rt', 'item', 88), ...names('realm/relics/src/data.rt', 'gem', 15),
    ...names('realm/relics/src/data.rt', 'piece', 36), ...names('realm/wardrobe/src/data.rt', 'piece', 126),
    ...names('realm/artisan/src/data.rt', 'part', 141)],
  appearance:names('realm/roster/src/data.rt', 'mob', 107),
  arrival:[...atlas.matchAll(/=> "([^"]+)"/g)].map(m => m[1]),
};
const described = kind => new Set(lines.filter(l => l[0] === kind).map(l => l[1]));
const counts = {}, without = [], unused = [];
for (const [kind, list] of Object.entries(native)) {
  const [known, own] = [described(kind), new Set(list)];
  counts[kind] = {described:known.size, native:own.size};
  without.push(...[...own].filter(name => !known.has(name)));
  unused.push(...[...known].filter(name => !own.has(name)));
}
console.log(JSON.stringify({revision, sha256:createHash('sha256').update(text).digest('hex'), bytes:Buffer.byteLength(text),
  lines:lines.length, items:counts.item, creatures:counts.appearance, places:counts.arrival, without, unused}));
