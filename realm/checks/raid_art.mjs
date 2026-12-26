// Node 24. Compare the pictures of the expeditions with the original's own names for them.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision} from '../../inventory/pinned.mjs';
import {themes as load} from './raidfight-themes.mjs';

const {values} = parseArgs({options:{game:{type:'string'}}});
const root = fileURLToPath(new URL('../../', import.meta.url));
const game = values.game ?? root + 'game';
const {themes, rows} = await load(game);
const {urls, close} = pinned(game, {assets:['apps/web/src/lib/assets.ts',
  'fbeda3a8e62054e2c2e8260c8e14f055f8cdfdd7dae175b18e7dc08d9a9e2d35']}, {});
const {monsterImageSrc, screenBackgroundSrc} = await import(urls.assets).finally(close);

const git = (...args) => execFileSync('git', ['-C', game, ...args], {encoding:'utf8', maxBuffer:1 << 26});
const files = new Set(git('ls-tree', '-r', '--name-only', revision, 'apps/web/public/assets').split('\n'));
const staged = JSON.parse(execFileSync('python3', ['-B', '-c',
  'import json, sys; sys.path.insert(0, sys.argv[1]); from realm.assets import ALL_IMAGES; print(json.dumps(ALL_IMAGES))', root], {encoding:'utf8'}));
const paths = new Map(Object.entries(staged).map(([key, path]) => [`apps/web/public/assets/${path}.webp`, key]));

// The native page finds a picture under the last part of its name.
const expected = new Map(), unseen = [];
function look(url, key) {
  const path = 'apps/web/public' + url;
  if (files.has(path)) expected.set(key, path);
  else unseen.push(key);
}
for (const theme of themes) {
  for (const isBossRoom of [false, true]) {
    const url = screenBackgroundSrc('guild', undefined, {theme:theme.id, isBossRoom});
    look(url, url.match(/screen_(\w+)\.webp$/)[1]);
  }
  for (const mob of rows(theme)) {
    const url = monsterImageSrc(mob.name);
    look(url, url.match(/monster_(\w+)-pixelated-128\.webp$/)[1]);
  }
}
for (const [key, path] of expected) assert.equal(paths.get(path), key);
assert.ok(unseen.every(key => !Object.hasOwn(staged, key)));
const lines = [...expected].map(pair => pair.join(' ')).sort().join('\n');
console.log(JSON.stringify({revision, pictures:expected.size, unseen:unseen.sort(),
  sha256:createHash('sha256').update(lines).digest('hex')}));
