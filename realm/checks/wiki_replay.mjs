// Node 24. Compare every page of the native wiki with the pinned game: the list
// of pages, the links, every table and every number in the text.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync, readFileSync} from 'node:fs';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {revision} from '../../inventory/pinned.mjs';
import {reference} from './wiki-reference.mjs';
import {compare, numbers, tokens} from './wiki-pages.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const [probe, game = resolve(root, 'game')] = process.argv.slice(2);
if (!probe || process.argv.length > 4) throw Error('Usage: node realm/checks/wiki_replay.mjs PROBE|--reference-only [GAME]');
const hash = value => createHash('sha256').update(value).digest('hex');

// A rule may be typed on a page only while no kernel for it exists.
const missing = [...readFileSync(resolve(root, 'realm/wiki/src/missing.rt'), 'utf8').matchAll(/^pub mod (\w+)/gm)].map(m => m[1]);
for (const name of missing) assert.ok(!existsSync(resolve(root, 'realm', name, 'BUILD.bazel')), 'The kernel ' + name + ' is here. Remove its stand-in.');

// Everything that is expected is ready before the native program starts.
const {digest, pages, navigation} = await reference(game);
const expected_sha256 = hash(JSON.stringify([navigation, [...pages]]));
assert.equal(expected_sha256, '2c988f3601c8626be88d64a6a3de16b56cac0e624de9c9f18ea48c96f5f5b854', 'The expected pages have changed.');
const addresses = navigation.flatMap(s => s.pages.map(p => p.address));
assert.deepEqual([...pages.keys()].sort(), ['', ...addresses].sort());
const total = {lines:0, tables:0, rows:0, numbers:0};
const found = {};
let controls = 0;

if (probe !== '--reference-only') {
  const wrong = ['/wiki/', '/wiki/combat', '/wiki/combat/damage/', '/wiki/Combat/damage', '/wiki/combat/damage?x=1', '/wiki/damage', '/', ''];
  const asked = ['/wiki', ...addresses.map(a => '/wiki/' + a), ...wrong];
  const replies = execFileSync(probe, [], {input:asked.join('\n') + '\n', encoding:'utf8', env:{}, timeout:60000, maxBuffer:1 << 26}).split('\n');
  assert.equal(replies.pop(), '');
  assert.equal(replies.length, asked.length);
  assert.deepEqual(replies.slice(1 + addresses.length), wrong.map(() => '-'));
  const text = html => html.replaceAll('&amp;', '&');
  const links = html => [...html.matchAll(/<a href="\/wiki\/?([^"]*)"[^>]*>(.*?)<\/a>/g)].map(m => [m[1], text(m[2])]);
  const names = new Map(navigation.flatMap(s => s.pages.map(p => [p.address, p.name])));

  const [title, index] = replies[0].split(/\t(.*)/s);
  assert.equal(title, 'Game Wiki');
  assert.deepEqual([...index.matchAll(/<section[^>]*><h2>(.*?)<\/h2><p>.*?<\/p><ul>(.*?)<\/ul>/g)].map(m => ({name:text(m[1]), pages:links(m[2])})),
    navigation.map(s => ({name:s.name, pages:s.pages.map(p => [p.address, p.name])})));

  for (const [i, address] of ['', ...addresses].entries()) {
    const [name, page] = replies[i].split(/\t(.*)/s);
    assert.ok(!page.includes('?<') && !page.includes('{}'), address + ' has a gap');
    for (const [to] of links(page)) assert.ok(to === '' || names.has(to), address + ' leads to ' + to);
    if (address) {
      assert.equal(name, names.get(address));
      const [before, article] = page.split('<article');
      assert.deepEqual(links(before), [...names]);
      const {related} = navigation.flatMap(s => s.pages).find(p => p.address === address);
      assert.deepEqual(links(article.slice(article.lastIndexOf('<h2>'))), related.map(a => [a, names.get(a)]), address);
    }
    const {problems, counts} = compare(pages.get(address), page);
    assert.deepEqual(problems, [], address);
    for (const [key, value] of Object.entries(counts)) total[key] += value;
    found[address || 'index'] = {...counts, sha256:hash(page.replaceAll('\t', '\n'))};
    // Changing any number anywhere on the page must be noticed.
    for (const {at, word} of tokens(page)) {
      const other = /\d/.test(word) ? word.replace(/\d/, d => (Number(d) + 1) % 10) : word === '½' ? '¼' : word.toLowerCase() === 'two' ? 'three' : 'two';
      const changed = page.slice(0, at) + other + page.slice(at + word.length);
      assert.notDeepEqual(numbers(other), numbers(word));
      assert.ok(compare(pages.get(address), changed).problems.length, address + ': ' + word + ' is not compared');
      controls++;
    }
  }
}

console.log(JSON.stringify({revision, compared:probe !== '--reference-only', source_sha256:digest, expected_sha256,
  missing, changed_numbers_noticed:controls, total, pages:found}));
