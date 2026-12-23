// Independent, single-operation requests. Finish the original-game transcript
// before starting the probe so its answers cannot influence case selection.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {revision} from '../../inventory/pinned.mjs';
import {cache, event, eventCount} from './finds-reference.mjs';

const probe = process.argv[2] ?? 'bazel-bin/realm/trail/probe/probe';
const fields = {
  8: ['status', 'rubyCount', 'resinCount', 'amberCount', 'gearCode', 'rarityCode', 'endSeed'],
  9: ['status', 'code', 'endSeed'],
};
const u32 = x => (x >>> 0) === x;
const previous = x => Math.imul(x - 1013904223, 4276115653) >>> 0;

// Invert only to place inputs. The service determines which draws are reached.
function edges(draw, cuts, radius = 1) {
  const seeds = [];
  for (const cut of cuts) {
    const first = Math.ceil(cut * 2**32);
    for (let word = first-radius; word < first+radius; word++) {
      if (!u32(word)) continue;
      let seed = word;
      for (let i = 0; i < draw; i++) seed = previous(seed);
      seeds.push(seed);
    }
  }
  return seeds;
}

const common = [0, 1, 42, 0x7fffffff, 0x80000000, 0xffffffff,
  ...Array.from({length:1024}, (_, i) => Math.imul(i+1, 0x9e3779b1) >>> 0)];
const thirds = [0, 1/3, 2/3, 1];
const cacheSeeds = new Set([...common, ...edges(1, thirds), ...edges(2, thirds)]);
// The soulbound check follows the count and 2..5 gem picks. A recipe
// or rarity edge is useful only when the earlier 15% check succeeded.
// Sweep nearby words since the immediate neighbors can both miss that roll.
for (let draw = 4; draw <= 7; draw++) {
  for (const seed of [
    ...edges(draw, [0, 0.15, 1]),
    ...edges(draw+1, [0.5], 120),
    ...edges(draw+2, [50/101, 80/101, 95/101, 100/101], 10),
  ]) cacheSeeds.add(seed);
}
const eventSeeds = new Set([...common, ...edges(1, [0, 0.05, 1]),
  ...edges(2, Array.from({length:eventCount+1}, (_, i) => i/eventCount))]);

const input = [], expected = [];
function record(row, words) {
  assert.ok(row.length <= 9 && row.every(u32) && words.every(u32));
  assert.equal(words.length + 1, fields[row[0]].length);
  input.push(row.join(' '));
  expected.push(['OK', ...words].join('\t'));
}

const gear = Array(5).fill(0), rarity = Array(6).fill(0);
const familyGear = [[0,1], [0,2], [0,3,4]];
const gems = [Array(3).fill(0), Array(3).fill(0)];
for (const family of [0,1,2]) {
  for (const champion of [0,1]) {
    for (const seed of cacheSeeds) {
      const words = await cache(family, champion, seed);
      record([8, family, champion, seed], words);
      const [ruby, resin, amber, item, rank] = words;
      assert.ok(familyGear[family].includes(item));
      assert.ok(rank <= 5 && !!rank === !!item);
      gear[item]++;
      rarity[rank]++;
      gems[champion][ruby + resin + amber - 2 - champion]++;
      if (seed === 42) assert.deepEqual(await cache(family, champion, seed), words);
    }
  }
}
const events = Array(eventCount).fill(0);
for (const seed of eventSeeds) {
  const words = event(seed);
  record([9, seed], words);
  const [code, endSeed] = words;
  assert.ok(code >= 1 && code <= eventCount);
  assert.equal(previous(previous(endSeed)), seed);
  events[code-1]++;
  if (seed === 42) assert.deepEqual(event(seed), words);
}
for (const counts of [gear, rarity, ...gems, events]) assert.ok(counts.every(n => n > 0));

const requests = input.join('\n') + '\n';
const responses = expected.join('\n') + '\n';
function mismatch(i, field, want, got) {
  const show = value => value === undefined ? '<missing>' : JSON.stringify(value);
  throw Error(`row ${i+1} [${input[i] ?? 'no input'}] ${field} expected ${show(want)} actual ${show(got)}`);
}
if (probe !== '--reference-only') {
  const actual = execFileSync(probe, [], {
    input:requests, env:{}, encoding:'utf8', timeout:60000, maxBuffer:4*1024**2,
  }).split('\n');
  for (const [i, line] of expected.entries()) {
    if (actual[i] === line) continue;
    const want = line.split('\t'), got = actual[i]?.split('\t') ?? [];
    let j = 0;
    while (want[j] === got[j]) j++;
    mismatch(i, fields[input[i][0]][j] ?? 'extra field ' + j, want[j], got[j]);
  }
  if (actual.length === input.length) mismatch(input.length-1, 'line ending', '\n', undefined);
  if (actual.length !== input.length+1 || actual.at(-1) !== '') {
    mismatch(input.length, 'extra row', '<EOF>', actual[input.length]);
  }
}
const sha256 = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({revision, rows:input.length, caches:input.length-eventSeeds.size,
  gems, gear, rarity, events, input_sha256:sha256(requests), output_sha256:sha256(responses)}));
