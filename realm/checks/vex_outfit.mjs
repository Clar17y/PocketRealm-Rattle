// Node 24. node realm/checks/vex_outfit.mjs (PROBE | --reference-only) [--game PATH]
// What worn pieces give after a purchase, through the original's purchase,
// Forge and equipment code.
import assert from 'node:assert/strict';
import {encode, fixture as forges} from './forge-reference.mjs';
import {bits, replay, seedFor} from './forge_replay.mjs';
import {bonuses, engine, maximum} from './gift-bounds.mjs';
import {fixture as gifts} from './gift-reference.mjs';
import {TROPHIES, fixture, source_sha256, world} from './vex-reference.mjs';

const STONED = [33, 34, 35, 36], SHIELDS = [137, 138];
// Above these the native fights would refuse the equipment.
const LIMITS = {armor: 254, health: 137};

export async function corpus(game) {
  const v = await fixture(game), g = await gifts(game), f = await forges(game, true), e = await engine(g.game);
  const rows = [], counts = {plain: 0, forged: 0, stoned: 0, shields: 0, broken: 0, sets: 0, forge: 0};
  const slot = kind => g.slots.indexOf(g.templates[kind - 1].slot);
  // A common piece that only a workshop makes is recorded as a craft without bonuses.
  const plain = kind => kind >= 37 && kind <= 40 || kind >= 44 && kind <= 135 ? 0xff00 + kind : kind;

  // The bonuses of a piece after the original has set a stone in it.
  async function set(kind, bonusStats) {
    const offer = kind < 35 ? 4 : 5;
    const target = v.piece(kind, {bonusStats});
    const store = world(9999, [target, ...v.trophies(TROPHIES[offer % 2], [9, 0, 0])]);
    assert.ok((await v.buy(store, v.keys[offer], target.id)).result);
    return store.items.find(i => i.id === target.id).bonusStats;
  }

  // rarity 1 is a plain template. The Forge itself rolls all other bonuses.
  async function make(kind, rarity, seed, stoned) {
    let code = plain(kind), bonusStats = null;
    if (rarity > 1) ({code, bonusStats} = await f.apply({kind, rarity, seed, reroll: true}));
    if (stoned) [code, bonusStats] = [code + 130, await set(kind, bonusStats)];
    counts[rarity > 1 ? 'forged' : 'plain']++;
    counts.stoned += +stoned;
    counts.shields += +SHIELDS.includes(kind);
    return {kind, code, bonusStats, template: g.templates[kind - 1]};
  }

  // A broken piece keeps its place in the original and is absent here.
  async function wear(vitality, pieces, broken = []) {
    const order = pieces.toSorted((a, b) => slot(a.kind) - slot(b.kind));
    const stats = await g.totals(order.map(p => ({template: p.template, bonusStats: p.bonusStats,
      currentDurability: broken.includes(p) ? 0 : p.template.maxDurability})));
    const codes = Array(12).fill(0);
    let kit = 0;
    for (const p of pieces) {
      if (broken.includes(p)) continue;
      if (p.code < 5) kit |= 1 << (p.code - 1);
      else codes[slot(p.kind)] = p.code;
    }
    const hand = pieces.find(p => slot(p.kind) === 0 && !broken.includes(p))?.kind ?? 0;
    const cap = e.calculateMaxHp({vitalityLevel: vitality, equipmentHealthBonus: stats.health});
    const {critChance, critDamage, ...whole} = stats;
    const names = ['attack', 'rangedPower', 'magicPower', 'accuracy', 'armor', 'magicDefence', 'health', 'dodge', 'luck', 'inventorySlots'];
    assert.deepEqual(Object.keys(whole).sort(), names.toSorted());
    rows.push({input: ['WEAR', vitality, kit, ...codes].join('\t'),
      expected: ['OK', ...names.map(n => whole[n]), bits(critChance), bits(critDamage), hand, cap].join('\t')});
    counts.broken += broken.length;
    return stats;
  }

  // Each trade alone, plain and with one to four bonuses, working and broken.
  for (const kind of [...STONED, ...SHIELDS]) for (const stoned of STONED.includes(kind) ? [false, true] : [false]) {
    for (let rarity = 1; rarity <= 5; rarity++) for (let seed = 1; seed <= (rarity > 1 ? 12 : 1); seed++) {
      const piece = await make(kind, rarity, seedFor(seed * 0x0f1e2d3c >>> 0), stoned);
      await wear(5, [piece]);
      if (seed === 1) await wear(5, [piece], [piece]);
    }
  }

  // Whole sets with a trade in some places and anything else in the others.
  const bySlot = Array.from({length: 12}, () => []);
  g.templates.forEach((t, i) => bySlot[g.slots.indexOf(t.slot)].push(i + 1));
  const given = new Set(g.gifts.values());
  let word = 20261224;
  const draw = n => (word = (Math.imul(word, 1664525) + 1013904223) >>> 0) % 65521 % n;
  for (let n = 0; n < 400; n++) {
    const pieces = [];
    for (const [i, kinds] of bySlot.entries()) {
      if (draw(5) === 0) continue;
      const trades = kinds.filter(k => STONED.includes(k) || SHIELDS.includes(k));
      const kind = trades.length && draw(2) ? trades[draw(trades.length)] : kinds[draw(kinds.length)];
      // An unforged backpack never reaches a fight.
      const rarity = given.has(kind) ? 1 : i === 11 ? 2 + draw(4) : 1 + draw(5);
      pieces.push(await make(kind, rarity, word, STONED.includes(kind) && draw(2) === 1));
    }
    await wear(draw(161), pieces, pieces.filter(() => draw(9) === 0));
    counts.sets++;
  }

  // The largest sum of each stat, from every template, bonus and stone.
  const candidates = [];
  for (const [i, template] of g.templates.entries()) {
    const kind = i + 1, best = given.has(kind) ? {} : {...bonuses(e, template, f.gear.get(kind))};
    if (STONED.includes(kind)) for (const [key, n] of Object.entries(await set(kind, null))) best[key] = (best[key] ?? 0) + n;
    candidates.push({kind, template, bonuses: best});
  }
  const largest = {};
  let healthiest;
  for (const key of g.statNames) {
    const {total, choices} = await maximum(g, candidates, key);
    largest[key] = total;
    if (key === 'health') healthiest = choices;
    if (!key.startsWith('crit')) assert.ok(total <= (LIMITS[key] ?? 200), key);
  }
  assert.equal(largest.health, LIMITS.health);
  const pieces = [];
  for (const {kind} of healthiest) {
    const piece = f.gear.get(kind), template = g.templates[kind - 1];
    const points = piece ? Math.max(0, ...piece.pairs.filter(p => p?.[0] === 5).map(p => p[1])) : 0;
    let code = points ? encode(piece, 5, Array(4).fill([5, points])) : plain(kind);
    let bonusStats = points ? {health: 4 * points} : null;
    if (STONED.includes(kind)) [code, bonusStats] = [code + 130, await set(kind, bonusStats)];
    pieces.push({kind, code, bonusStats, template});
  }
  for (const vitality of [0, 104, 160]) assert.equal((await wear(vitality, pieces)).health, LIMITS.health);

  // The Forge does not know stones. Compare the same action with and without one.
  for (const kind of STONED) for (const reroll of [false, true]) {
    const stone = await set(kind, null);
    async function run(bonusStats) {
      const {routes, target, sacrifice, event} = f.request({kind, rarity: 3, reroll, seed: seedFor(0)}, {target: {bonusStats}});
      await routes[reroll ? '/reroll' : '/upgrade']({player: {playerId: 'player'},
        body: {itemId: target.id, sacrificialItemId: sacrifice.id}}, {json() {}});
      return event.write.bonusStats;
    }
    const bare = await run(null), kept = await run(stone);
    const extra = Object.fromEntries(Object.keys({...bare, ...kept}).map(k => [k, (kept[k] ?? 0) - (bare[k] ?? 0)]).filter(([, n]) => n));
    assert.deepEqual(extra, reroll ? {} : stone);
    rows.push({input: ['FORGE', +reroll, 1].join('\t'), expected: 'OK\t' + (Object.keys(extra).length ? 1 : 2)});
    counts.forge++;
  }

  const unique = [...new Map(rows.map(r => [r.input, r])).values()];
  return {rows: unique, summary: {counts, largest, healthiest: healthiest.map(c => c.kind), limits: LIMITS, source_sha256}};
}

if (import.meta.main) await replay('vex_outfit', corpus,
  'Synthetic pieces, player and stock. Largest sums are per stat, not one reachable set.', {
    source_sha256: 'c1f58948323cd79b06337c6c077e5f2695ce971a6bb306ec4fff505dfbe1cd80',
    input_sha256: 'be283c7ffb68326213790ebbd5b178fdad29cfb6bc4659f2c684e6894d053f9a',
    output_sha256: 'ee8b468ccc748872a22dc56f3e051916c309e67964828caaac02b296ba827b9f',
  });
