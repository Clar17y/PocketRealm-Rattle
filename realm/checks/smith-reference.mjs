// Offline Node 24 reference. Only git objects at the pinned revision supply
// the recipes, equipment, engine and service. No database or generated tables.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const files = {
  shared,
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  recipes: ['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  math: ['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  crit: ['packages/game-engine/src/crafting/craftingCrit.ts',
    '2ca7e6693d2a3872963c4394725474ff90f82900770620874da6e72f601d2bd4'],
  rarity: ['packages/game-engine/src/items/itemRarity.ts',
    '5868a40c3742ad9b9dfca248032c51a00823d570b7494dd8462555757ebeebb3'],
};

export const stats = ['attack','magicPower','rangedPower','armor','health','dodge',
  'accuracy','luck','magicDefence','critChance','critDamage','inventorySlots'];
const slots = ['main_hand','off_hand','head','chest','legs','boots','gloves',
  'belt','ring','neck','charm','backpack'];

function range(n, low, high) {
  assert.ok(Number.isInteger(n) && low <= n && n <= high, `Expected ${low}..${high}, got ${n}`);
  return n;
}

function project(IDS, templates, rows, getEligibleBonusStats) {
  const items = new Map(templates.map(t => [t.id, t]));
  assert.deepEqual([items.size, rows.length, new Set(rows.map(r => r.resultTemplateId)).size],
    [303, 196, 196]);
  // Recipe IDs follow the 59 stackables. Wardrobe kinds independently start
  // with the four historical unlocks, then other bound recipes, then seed gear.
  const individual = rows.filter(r => !items.get(r.resultTemplateId).stackable);
  const bound = individual.filter(r => r.soulbound);
  const gear = new Set([IDS.adv.ratHideGloves, IDS.adv.spiderSilkBelt,
    IDS.adv.boarHideBoots, IDS.wep.boarTuskMace]);
  for (const r of bound) gear.add(r.resultTemplateId);
  assert.deepEqual([individual.length, bound.length, gear.size], [137, 36, 36]);
  for (const t of templates) if (['weapon','armor'].includes(t.itemType)) gear.add(t.id);
  assert.equal(gear.size, 162);
  const keys = [...gear];
  return individual.map((r, i) => {
    const t = items.get(r.resultTemplateId);
    const kind = range(keys.indexOf(t.id) + 1, 1, 162);
    assert.equal(r.isAdvanced, kind <= 36);
    assert.equal(r.soulbound, r.isAdvanced);
    range(r.requiredLevel, 1, 100);
    assert.equal(t.itemType, t.slot === 'main_hand' ? 'weapon' : 'armor');
    assert.equal(range(t.maxDurability, 0, 0xffffffff) === 0, t.slot === 'backpack');
    assert.equal(t.baseStats.inventorySlots ?? 0, t.slot === 'backpack' ? t.tier * 8 : 0);
    const slot = range(slots.indexOf(t.slot) + 1, 1, 12);
    const pool = getEligibleBonusStats(t.itemType, t.baseStats, t.slot);
    assert.ok(pool.length && pool.every(key => stats.includes(key)));
    return {...r, id: 59 + i, kind, slot, pool, resultTemplate: t};
  });
}

// Run the original pre-transaction block verbatim, including craftedMax and
// the quantity loop. Only admitted equipment enters here. Guild/shop buffs
// are zero and the caller supplies pre-award skill, luck and entitlement.
function service(game, constants) {
  const path = 'apps/api/src/services/crafting/craftRouteService.ts';
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),
    '47cfe749203abaa8ce4b6452e4aa60fea7da4384dd7c30c17eee71a39f6c05f5', path);
  const source = bytes.toString();
  const start = source.indexOf('const needsDurability =');
  const end = source.indexOf('// Single transaction:', start);
  assert.ok(start >= 0 && end > start);
  const body = stripTypeScriptTypes(`async function preRoll(recipe, skillLevel, quantity,
      luck, champion, calculateCraftingCrit, rollBonusStatsForRarity) {
    const playerId = 'fixture', prisma = {}, shopCraftingCrit = 0;
    const isItemType = type => type === 'weapon' || type === 'armor';
    const getEquipmentStats = () => ({luck});
    const getPlayerGuildModifiers = () => ({craftingCrit: 0});
    const getHasActivePremiumEntitlement = () => champion;
    ${source.slice(start, end)}
    return {craftedMax, preRolledItems};
  }`);
  return compileFunction(body + '\nreturn preRoll;', ['CRAFTING_CONSTANTS', 'PREMIUM_CONSTANTS'])(
    constants.CRAFTING_CONSTANTS, constants.PREMIUM_CONSTANTS);
}

// Never leave Math.random replaced across an await. Replaying recorded draws
// through randomUnit's generated path also avoids the supplied-value clamp.
function using(random, call) {
  const saved = Math.random;
  try {
    Math.random = random;
    return call();
  } finally {
    Math.random = saved;
  }
}

function encode(kind, picks) {
  let code = kind;
  if (!picks.length) code += 255 * 256;
  for (const [i, [key, points]] of picks.entries()) {
    if (key === 10) range(points, 3, 5);
    else if (key === 11) range(points, 10, 20);
    else range(points, 1, 12);
    const byte = 16 * key + points - (key === 11 ? 9 : 0);
    code += byte * 256 ** (i + 1);
  }
  return range(code, 0, 0xffffffff);
}

// The service exposes totals only. Recover the ordered picks using the real
// single-pick helper on the second part of the tape and check all sums exactly.
function details(r, trace, item, maximum, engine, order) {
  const {kind, pool, resultTemplate} = r;
  const {initial, tape, seed, next} = trace;
  const rarity = range(order.indexOf(item.rarity) + 1, 1, 4);
  assert.equal(initial.rarity, item.rarity);
  assert.equal(item.isCrit, rarity > 1);
  assert.equal(tape.length, item.isCrit ? 3 + 2 * (rarity - 1) : 1);
  const picks = [], totals = {};
  let cursor = 1;
  const pick = () => engine.rollBonusStat(pool, resultTemplate.baseStats);
  using(() => tape[cursor++], () => {
    if (item.isCrit) {
      assert.deepEqual(pick(), {stat: initial.bonusStat, value: initial.bonusValue});
    }
    while (picks.length < rarity - 1) {
      const {stat, value} = pick();
      const key = range(stats.indexOf(stat) + 1, 1, 12);
      const scale = key === 10 || key === 11 ? 100 : 1;
      const points = Math.round(value * scale);
      assert.equal(points / scale, value);
      picks.push([key, points]);
      totals[stat] = (totals[stat] ?? 0) + points / scale;
    }
  });
  assert.equal(cursor, tape.length);
  assert.deepEqual(item.bonusStats, picks.length ? totals : undefined);
  const code = encode(kind, picks);
  while (picks.length < 3) picks.push([0, 0]);
  return {kind, rarity, maximum, next, draws: tape.length, code, picks, seed,
    initial, bonusStats: item.bonusStats ?? null};
}

// Campaign callers can await fixture(game), look up recipe(id), and await
// roll(id, level, luck, champion, seed) or batch(..., quantity) on the same API.
export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const {urls, close} = pinned(game, files, {
    crypto: stub('let n = 0; export const randomUUID = () => "seed-" + ++n;'),
    './ids': 'ids', '@pocketrealm/shared': 'shared', '../utils/math': 'math',
    '../crafting/craftingCrit': 'crit',
  });
  try {
    const {IDS} = await import(urls.ids);
    for (const [group, entries] of Object.entries(IDS)) {
      for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
    }
    const {getAllItemTemplates} = await import(urls.items);
    const {getAllRecipes} = await import(urls.recipes);
    const engine = await import(urls.crit);
    const {rollBonusStatsForRarity} = await import(urls.rarity);
    const constants = await import(urls.shared);
    const order = constants.ITEM_RARITY_CONSTANTS.ORDER;
    assert.deepEqual(order, ['common','uncommon','rare','epic','legendary']);
    assert.equal(constants.PREMIUM_CONSTANTS.BONUS_MULTIPLIER, 1.1);
    const preRoll = service(game, constants);
    const recipes = project(IDS, getAllItemTemplates(), getAllRecipes(), engine.getEligibleBonusStats);
    const recipe = id => recipes[range(id, 59, 195) - 59];

    async function batch(id, level, luck, champion, seed, quantity) {
      const r = recipe(id);
      range(level, r.requiredLevel, 100);
      range(luck, 0, 1_000_000);
      assert.ok([true, false, 0, 1].includes(champion));
      range(seed, 0, 0xffffffff);
      range(quantity, 1, constants.CRAFTING_CONSTANTS.MAX_CRAFT_QUANTITY_SANITY);
      const traces = [];
      function random() {
        seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
        const draw = seed / 2 ** 32;
        traces.at(-1).tape.push(draw);
        return draw;
      }
      function crit(input) {
        const trace = {seed, tape: []};
        traces.push(trace);
        trace.initial = using(random, () => engine.calculateCraftingCrit(input));
        assert.equal(trace.tape.length, trace.initial.isCrit ? 3 : 1);
        return trace.initial;
      }
      function bonuses(input) {
        const result = using(random, () => rollBonusStatsForRarity(input));
        traces.at(-1).next = seed;
        return result;
      }
      const {craftedMax, preRolledItems} = await preRoll(r, level, quantity, luck, !!champion, crit, bonuses);
      assert.equal(preRolledItems.length, quantity);
      assert.equal(traces.length, quantity);
      return preRolledItems.map((item, i) => details(r, traces[i], item, craftedMax, engine, order));
    }
    const roll = async (id, level, luck, champion, seed) =>
      (await batch(id, level, luck, champion, seed, 1))[0];
    return {recipes, recipe, roll, batch};
  } finally {
    close();
  }
}
