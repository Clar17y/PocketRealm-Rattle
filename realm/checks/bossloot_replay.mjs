// Node 24. Run with [--game PATH] (--reference-only | PROBE).
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {reference} from './bossloot-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals: true, options: {
  game: {type: 'string'}, 'reference-only': {type: 'boolean'},
}});
const compared = !values['reference-only'];
assert.equal(positionals.length, Number(compared),
  'usage: node realm/checks/bossloot_replay.mjs [--game PATH] (--reference-only | PROBE)');

const {share, drops, pool} = await reference(values.game);
const WOLF = 14, SPIRIT = 26, LIMIT = 1_000_000_000, MAX = 2 ** 32 - 1;
// Recipes 5 to 17 need level 5 to 12. Equal levels keep their seed order.
assert.deepEqual([pool(WOLF), pool(SPIRIT)], [[5, 33, 34, 17], [12, 35, 36]]);

const effort = extra => ({damage: 0, healed: 0, lost: 0, absorbed: 0, rounds: 0, champion: false, known: 0n, ...extra});
const hits = (...damage) => damage.map(n => effort({damage: n}));
const encode = (boss, tier, efforts, seed) => [boss, tier, seed, efforts.length, ...efforts.flatMap(e =>
  [e.damage, e.healed, e.lost, e.absorbed, e.rounds, Number(e.champion), e.known])].join('\t');
const reply = ({word, shares}) => ['OK', word, ...shares.flatMap(s =>
  [s.trophies, s.xp, s.recipe, s.items.length, ...s.items.flat()])].join('\t');

const requests = [], answers = [], seen = new Set();
let members = 0;
async function record(boss, tier, efforts, seed) {
  const out = await share(boss, tier, efforts, seed);
  requests.push(encode(boss, tier, efforts, seed));
  answers.push(reply(out));
  members += efforts.length;
  seen.add(`tier ${Math.min(Math.max(tier, 1), 5)}`).add(`size ${efforts.length}`);
  for (const s of out.shares) {
    seen.add(`trophies ${s.trophies}`);
    for (const [name] of drops(boss)) {
      const won = s.items.find(([item]) => item === name);
      seen.add(`${name} ${won?.[1] ?? 'missed'}`);
    }
  }
  return out.shares;
}

// Every set of known recipes, with every remaining choice. Someone who knows
// them all can still pass the chance and must not make a second draw.
let seed = 1, lessons = 0;
for (const boss of [WOLF, SPIRIT]) {
  const codes = pool(boss);
  for (let mask = 0; mask < 1 << codes.length; mask++) {
    // Recipes of other families never matter.
    let known = 1n | 1n << 20n;
    codes.forEach((code, i) => { if (mask >> i & 1) known |= 1n << BigInt(code - 1); });
    const party = [effort({damage: 1, known})], picks = new Set();
    for (const wanted = codes.filter((_, i) => !(mask >> i & 1)).length || 1; picks.size < wanted; seed++) {
      const [{taught, pick}] = (await share(boss, 3, party, seed)).shares;
      if (!taught || picks.has(pick)) continue;
      picks.add(pick);
      await record(boss, 3, party, seed);
      lessons++;
    }
  }
}

// Shares: exact halves in the experience, both limits, nothing done by anyone,
// a healer whose lost health outweighs everything, and the largest totals.
const parties = {
  halves: hits(1, 3, 5, 7), solo: hits(9), idle: hits(0), idlePair: hits(0, 0), floor: hits(1, 999), ceiling: hits(0, 5),
  weights: [effort({damage: 10}), effort({healed: 10}), effort({absorbed: 10}), effort({rounds: 1})],
  negative: [effort({damage: 100}), effort({lost: 50})],
  allNegative: [effort({damage: 1, lost: 90}), effort({healed: 3, lost: 4}), effort({rounds: 1})],
  cancelled: [effort({damage: 40, lost: 40}), effort({healed: 7, lost: 7})],
  uneven: Array.from({length: 49}, () => effort()),
  largest: [effort({damage: LIMIT, healed: LIMIT, absorbed: MAX, rounds: MAX}), effort({lost: MAX}), effort({damage: LIMIT})],
};
for (const [name, party] of Object.entries(parties)) {
  for (const boss of [WOLF, SPIRIT]) {
    for (const tier of [0, 1, 2, 3, 4, 5, 6, MAX]) {
      for (const champions of [0, 1, 2]) {
        const list = party.map((e, i) => ({...e, champion: champions === 2 || champions === 1 && i % 2 === 0}));
        const shares = await record(boss, tier, list, seed++);
        const base = [100, 250, 500, 1000, 2000][Math.min(Math.max(tier, 1), 5) - 1];
        shares.forEach((s, i) => seen.add(`${name} ${s.xp / base / (list[i].champion ? 1.1 : 1) >= 1.99 ? 'ceiling'
          : s.xp / base / (list[i].champion ? 1.1 : 1) <= 0.255 ? 'floor' : 'between'}`));
      }
    }
  }
}

// An empty party earns nothing and draws nothing. The rest is a fixed mixture.
for (const boss of [WOLF, SPIRIT]) await record(boss, 2, [], seed++);
let state = 0x5eed;
const roll = n => (state = (Math.imul(state, 1103515245) + 12345) >>> 0, Math.floor(state / 2 ** 32 * n));
for (const size of [1, 2, 3, 5, 8, 33, 64, ...Array.from({length: 393}, () => 1 + roll(8))]) {
  const party = Array.from({length: size}, () => effort({
    damage: roll(4) ? roll(900) : 0, healed: roll(3) ? 0 : roll(400), lost: roll(8) ? 0 : roll(60),
    absorbed: roll(2) ? 0 : roll(300), rounds: roll(12), champion: !roll(3),
    known: BigInt(roll(2 ** 18)) | BigInt(roll(2 ** 18)) << 18n,
  }));
  await record(roll(2) ? WOLF : SPIRIT, roll(7), party, roll(2 ** 32));
}
for (const boss of [WOLF, SPIRIT]) {
  for (const [name, low, high] of drops(boss)) {
    for (const n of ['missed', ...Array.from({length: high - low + 1}, (_, i) => low + i)]) assert.ok(seen.has(`${name} ${n}`), `${name} ${n}`);
  }
}
for (const key of ['trophies 2', 'trophies 3', 'trophies 4', 'halves floor', 'halves between', 'ceiling ceiling', 'ceiling floor',
  'negative ceiling', 'negative floor', 'allNegative between', 'uneven between', 'size 0', 'size 64',
  ...[1, 2, 3, 4, 5].map(n => 'tier ' + n)]) assert.ok(seen.has(key), key);

const sample = encode(WOLF, 1, hits(1), 1).split('\t');
const change = (i, value) => sample.with(i, String(value)).join('\t');
const refused = [
  change(0, 0), change(0, 13), change(0, 107), encode(WOLF, 1, hits(...Array(65).fill(1)), 1),
  change(4, LIMIT + 1), change(5, LIMIT + 1), change(4, 2 ** 32), change(9, 2), change(10, 2n ** 64n), change(4, -1),
  change(4, '1.5'), change(4, ''), change(3, 2), sample.slice(0, -1).join('\t'), sample.join('\t') + '\t0', '',
];
const input = [...requests, ...refused].join('\n') + '\n';

function compare(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(), '', 'missing final LF');
  assert.equal(lines.length, requests.length + refused.length, 'reply count');
  for (const [i, line] of lines.entries()) {
    const wanted = answers[i];
    if (wanted === undefined ? /^ERR\t./.test(line) : line === wanted) continue;
    const row = wanted === undefined ? refused[i - answers.length] : requests[i];
    throw Error(`row ${i + 1} expected ${(wanted ?? 'ERR').slice(0, 200)} got ${line.slice(0, 200)} for ${row.slice(0, 120)}`);
  }
}
if (compared) compare(execFileSync(positionals[0], [], {input, encoding: 'utf8', env: {}, timeout: 60000, maxBuffer: 2 ** 26}));

// The comparison itself must notice every kind of wrong reply.
const good = [...answers, ...refused.map(() => 'ERR\trefused')];
const text = lines => lines.join('\n') + '\n';
compare(text(good));
const row = answers.findIndex(a => { const f = a.split('\t'); return f[4] !== '0' && f[5] === '2'; });
const alter = (i, value) => text(good.with(row, good[row].split('\t').with(i, value).join('\t')));
const fields = good[row].split('\t');
const wrong = {
  noLastLine: text(good).slice(0, -1), missingRow: text(good.slice(1)), extraRow: text([...good, good[0]]),
  reordered: text([good[1], good[0], ...good.slice(2)]), status: alter(0, 'ERR'), word: alter(1, '0'), trophies: alter(2, '9'),
  experience: alter(3, String(+fields[3] + 1)), recipe: alter(4, '0'), itemCount: alter(5, '1'), item: alter(6, fields[8]),
  quantity: alter(7, String(+fields[7] + 1)), accepted: text(good.with(-1, good[0])), silent: text(good.with(-1, 'ERR')),
};
for (const [name, output] of Object.entries(wrong)) assert.throws(() => compare(output), undefined, name);

const hash = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({
  revision, compared, rows: requests.length, members, lessons, refusals: refused.length,
  controls: Object.keys(wrong), input_sha256: hash(input), output_sha256: hash(text(answers)),
}));
