// Node 24. Answers vex_restart.py, one JSON line for each question. A question
// holds a supplied player. Only the pinned original decides what comes back.
import assert from 'node:assert/strict';
import {createInterface} from 'node:readline';
import {parseArgs} from 'node:util';
import {database, revision} from '../../inventory/pinned.mjs';
import {fixture as forges} from './forge-reference.mjs';
import {fixture as equipment} from './outfit-reference.mjs';
import {fixture as ranks} from './rank-reference.mjs';
import {reference as fights} from './tactics-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';
import {TRADER, TROPHIES, fixture, source_sha256, world} from './vex-reference.mjs';

const {values: {game}} = parseArgs({options: {game: {type: 'string'}}});
const v = await fixture(game), forge = await forges(game, true), worn = await equipment(game);
const shop = await upkeep(game), arena = await fights(game);
const MARKS = {tempered: 'durability_reinforcement', stone: 'boss_stone'};
const next = seed => (Math.imul(seed, 1664525) + 1013904223) >>> 0;
const kinds = new Map(Array.from({length: 162}, (_, i) => [v.gear(i + 1).id, i + 1]));

// Durability is in hundredths on the other side, like in a save.
function store({gold, stock, pieces, full = false}) {
  const items = pieces.map(p => v.piece(p.kind, {id: 'piece-' + p.id, rarity: worn.rarities[p.rarity - 1],
    currentDurability: p.current / 100, maxDurability: p.maximum, bonusStats: p.bonus, inStash: p.stored,
    isSoulbound: p.kind === 137 || p.kind === 138}));
  const trophies = TROPHIES.flatMap((name, i) => v.trophies(name, stock[i]).map(r => ({...r, id: r.id + '-' + i})));
  const filler = full ? Array.from({length: 40}, () => v.piece(1)) : [];
  return world(gold, [...items, ...trophies, ...filler],
    pieces.flatMap(p => Object.keys(MARKS).filter(key => p[key])
      .map(key => ({itemId: 'piece-' + p.id, augmentType: MARKS[key], sourceKey: 'earlier', metadata: {}}))),
    pieces.filter(p => p.worn).map(p => ({itemId: 'piece-' + p.id, playerId: TRADER, slot: v.gear(p.kind).slot})));
}

function left(rows, name) {
  const found = rows.filter(r => r.templateId === v.named(name).id).sort((a, b) => a.createdAt - b.createdAt);
  const sum = list => list.reduce((n, r) => n + r.quantity, 0), stash = found.findIndex(r => r.inStash);
  return [sum(found.filter(r => !r.inStash)), sum(found.filter(r => r.inStash)), stash < 0 ? 0 : sum(found.slice(0, stash))];
}

async function kit(pieces) {
  const slot = p => worn.slots.indexOf(v.gear(p.kind).slot);
  const order = pieces.toSorted((a, b) => slot(a) - slot(b));
  const base = await arena.kit(order.map(p => p.kind), order.filter(p => !p.current).map(p => p.kind));
  const rows = order.map(p => [p.kind, p.rarity, +(p.current > 0),
    ...worn.statNames.map(k => Math.round((p.bonus?.[k] ?? 0) * (k.startsWith('crit') ? 100 : 1)))]);
  const {totals} = await worn.stats(0, 0, rows);
  return {...base, equipment: {...base.equipment, ...totals}};
}

const answers = {
  async offers(player) {
    return (await v.list(store(player))).map(o => ({name: o.name, category: o.category, description: o.description,
      summary: o.preview.summary, details: o.preview.details, gold: o.goldCost,
      trophy: o.requiredItems[0].itemTemplateName, needed: o.requiredItems[0].quantity,
      owned: o.requiredItems[0].ownedQuantity, reason: o.blockedReason,
      targets: o.targetOptions.map(t => ({id: +t.itemId.slice(6), done: t.alreadyApplied}))}));
  },
  // Every piece as the purchase left it. A new one has no number here.
  async buy({offer, item, ...player}) {
    const rows = store(player);
    const {error} = await v.buy(rows, v.keys[offer] ?? 'another', item ? 'piece-' + item : undefined);
    if (error) return {error};
    const pieces = rows.items.filter(r => r.id.startsWith('piece-') || r.id.startsWith('made-')).map(r => ({
      id: r.id.startsWith('made-') ? 0 : +r.id.slice(6), kind: kinds.get(r.templateId), rarity: worn.rarities.indexOf(r.rarity) + 1,
      current: Math.round(r.currentDurability * 100), maximum: r.maxDurability, bonus: r.bonusStats, stored: r.inStash,
      ...Object.fromEntries(Object.entries(MARKS).map(([key, type]) =>
        [key, rows.augments.some(a => a.itemId === r.id && a.augmentType === type)]))}));
    return {gold: rows.gold, stock: TROPHIES.map(name => left(rows.items, name)), pieces};
  },
  stats: async ({pieces}) => (await kit(pieces)).equipment,
  craft: ({recipe, skill, seed}) => forge.roll(recipe, skill, 0, false, seed),
  upgrade: ({kind, rarity, seed}) => forge.apply({kind, rarity, seed, skill: 1}),
  reroll: ({kind, rarity, seed}) => forge.apply({kind, rarity, seed, reroll: true, skill: 1}),
  async repair({piece, seed}) {
    const [cost, , current, maximum] = await shop.repair(piece.kind, piece.current, piece.maximum, piece.rarity, next(seed), false, 145);
    return {cost, current, maximum};
  },
  // The two draws before a direct hunt choose the prefix and the first strike.
  async hunt({pieces, profile, levels, mob, seed, pools: [hp, stamina, mana]}) {
    const start = next(seed);
    assert.ok(start / 2 ** 32 < 100 / 156, 'an ordinary monster');
    const r = await arena.hunt({gear: await kit(pieces), profile, levels, mob, prefix: 0, seed: start, hp, stamina, mana});
    const [dealt, taken] = r.words.slice(11, 13);
    const wear = [];
    for (const p of pieces) wear.push((await shop.wear(p.kind, p.current, p.maximum, dealt, taken, 0))[0]);
    return {outcome: r.outcome, rounds: r.rounds.map(row => [row.player, row.mob, row.end[0], row.end[1]]), wear, xp: r.shares};
  },
  async bosses({wins}) {
    const fought = wins.flatMap((n, i) => Array(n).fill({mobTemplateId: v.monsters[i].id, status: 'defeated', baseHp: v.monsters[i].bossBaseHp}));
    return (await v.bosses(fought)).map(b => ({name: b.name, wins: b.defeatCount, health: b.hpPerParticipant ?? null,
      stats: b.stats ?? null, rotation: b.rotation?.length ?? 0, counters: v.counters(b.defeatCount)}));
  },
  // The ranking reference fills the shared client, so it must leave it empty.
  async board({damage, actor}) {
    const members = damage.map((n, i) => ({id: i + 1, level: 1, xp: 0, levels: Array(15).fill(1), kills: [],
      damage: n === null ? [] : [n]}));
    const board = await ranks(members, game);
    const {count, mine, rows} = await board.read('boss_damage', actor, false);
    const {prisma} = await import(database);
    for (const key of Object.keys(prisma)) delete prisma[key];
    const plain = ([rank, id, score]) => [rank, id, Number(score)];
    return {count, mine: mine && plain(mine), rows: rows.map(plain)};
  },
  about: () => ({revision, source_sha256}),
};

for await (const line of createInterface({input: process.stdin})) {
  const {ask, ...question} = JSON.parse(line);
  console.log(JSON.stringify(await answers[ask](question)));
}
