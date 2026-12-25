// Node 24. Original Forge routes, helpers and rolls on a request-local store.
// Only the local wire codes, RNG, and services surrounding Forge are modeled.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, pinned, revision, shared} from '../../inventory/pinned.mjs';
import {fixture as smith, stats} from './smith-reference.mjs';

const modules = {
  shared,
  player: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  math: ['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  crit: ['packages/game-engine/src/crafting/craftingCrit.ts',
    '2ca7e6693d2a3872963c4394725474ff90f82900770620874da6e72f601d2bd4'],
  rarity: ['packages/game-engine/src/items/itemRarity.ts',
    '5868a40c3742ad9b9dfca248032c51a00823d570b7494dd8462555757ebeebb3'],
};
const services = {
  route: ['apps/api/src/routes/crafting/forge.ts',
    'dcc74d14757020e10de184faa6aab47ab7ef2e60f70198d4ef5d363d41f92b7b'],
  helpers: ['apps/api/src/services/crafting/helpers.ts',
    '5c97614082087491ea8d793b76fe4d3251c7e165d7142de89d7e35b1ab9726fc'],
  owned: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const source_sha256 = hash(JSON.stringify({...modules, ...services}));

// Keep both handler bodies intact. Skip middleware registration and Zod.
// The original ownership, town, discount and sacrifice checks run here too.
function handlers(game) {
  function read([path, digest]) {
    const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
    assert.equal(hash(bytes), digest, path);
    return bytes.toString();
  }
  function block(source, start, end) {
    const i = source.indexOf(start), j = end ? source.indexOf(end, i) : source.length;
    assert.ok(i >= 0 && j > i, start);
    return source.slice(i, j).replace(/^export /gm, '');
  }
  const helpers = read(services.helpers), owned = read(services.owned);
  const body = [
    block(owned, 'export async function assertNotRecovering', '/** Combined pre-flight'),
    block(owned, 'export async function getOwnedItem', '// ── Mob template'),
    block(helpers, 'export function isSkillType', 'export { getSkillLevel'),
    block(helpers, 'export async function getZoneCraftingLevel', 'export function assertZoneAllowsRecipeLevel'),
    block(helpers, 'export function normalizeBonusStats', '// ── Zod schemas'),
    block(read(services.route), "forgeRouter.post('/upgrade'"),
  ].join('\n');
  return compileFunction(`
    const {prisma, AppError, ALL_SKILLS, getHpState, getSkillLevel, getEquipmentStats,
      getPlayerProgressionState, getBuffValue, hasActiveBuff, consumeBuffStandalone,
      spendWithTaxTx, createActivityLog, Math, getNextRarity, getForgeUpgradeCost,
      getForgeRerollCost, calculateForgeUpgradeSuccessChance, calculateCraftingTurnDiscount,
      getEligibleBonusStats, rollBonusStat, rollBonusStatsForRarity} = api;
    const routes = {}, forgeRouter = {post(path, fn) { routes[path] = fn; }};
    const identity = x => x, noop = () => {};
    const forgeUpgradeSchema = {parse: identity}, forgeRerollSchema = forgeUpgradeSchema;
    const asyncHandler = identity, checkActivityLockout = noop, trackAchievements = noop;
    const taxInfoFromResult = () => null, fetchInventoryMeta = () => ({}), fetchBuffDTOs = () => [];
    const toInventoryItemDTO = identity, buildInventoryStateUpdates = identity;
    ${stripTypeScriptTypes(body)}
    return {...routes, getValidatedSacrificialItem};
  `, ['api']);
}

// The engine's generated path does not clamp high words like explicit rolls.
// Swap only for a synchronous engine call, never while awaiting the route.
function using(random, call) {
  const saved = Math.random;
  try {
    Math.random = random;
    return call();
  } finally {
    Math.random = saved;
  }
}

function pick({stat, value}) {
  const key = stats.indexOf(stat) + 1;
  const scale = key === 10 || key === 11 ? 100 : 1;
  const points = Math.round(value * scale);
  assert.ok(key && points > 0);
  assert.equal(points / scale, value);
  return [key, points];
}

function totals(picks) {
  if (!picks.length) return null;
  const result = {};
  for (const [key, points] of picks) {
    const stat = stats[key - 1];
    const amount = key === 10 || key === 11 ? points / 100 : points;
    result[stat] = (result[stat] ?? 0) + amount;
  }
  return result;
}

// Determine the ordered alphabet from actual pool order and both ends of
// each monotone single-stat roll on the LCG domain. Zero denotes padding.
function alphabet(template, engine) {
  const {itemType, baseStats, slot} = template;
  const pool = engine.getEligibleBonusStats(itemType, baseStats, slot);
  const pairs = [null];
  for (const stat of pool) {
    const at = draw => pick(using(() => draw, () => engine.rollBonusStat([stat], baseStats)));
    const [key, lo] = at(0), [, hi] = at(0xffffffff / 2 ** 32);
    for (let n = lo; n <= hi; n++) pairs.push([key, n]);
  }
  assert.ok(pairs.length > 1 && pairs.length <= 25, template.id);
  return {pool, pairs};
}

function indexOf(piece, [key, points]) {
  const index = piece.pairs.findIndex(p => p && p[0] === key && p[1] === points);
  assert.ok(index > 0, JSON.stringify([piece.kind, key, points]));
  return index;
}

export function encode(piece, rarity, picks) {
  assert.ok(rarity <= 5 && picks.length > 0 && picks.length < rarity);
  let payload = rarity - 2;
  for (let i = 3; i >= 0; i--) payload = 25 * payload + (picks[i] ? indexOf(piece, picks[i]) : 0);
  return piece.kind + (208 + Math.floor(payload / 65536)) * 256 + (payload % 65536) * 65536;
}

function decode(piece, rarity, code) {
  assert.ok(Number.isInteger(rarity) && rarity >= 1 && rarity <= 5);
  if (code === 0) return [];
  assert.ok(Number.isInteger(code) && code >= 0 && code <= 0xffffffff && code % 256 === piece.kind);
  const marker = (code >>> 8) & 255;
  const picks = [];
  if (marker >= 208 && marker <= 239) {
    let payload = (marker - 208) * 65536 + (code >>> 16);
    for (let i = 0; i < 4; i++) {
      const digit = payload % 25;
      if (digit) {
        assert.equal(i, picks.length);
        assert.ok(piece.pairs[digit]);
        picks.push([...piece.pairs[digit]]);
      }
      payload = Math.floor(payload / 25);
    }
    assert.equal(payload + 2, rarity);
    assert.equal(encode(piece, rarity, picks), code);
  } else {
    assert.ok(piece.recipe && rarity <= 4);
    if (rarity === 1) assert.equal(code >>> 8, 255);
    else {
      let bytes = code >>> 8;
      for (let i = 1; i < rarity; i++, bytes >>>= 8) {
        const key = (bytes & 255) >>> 4;
        const pair = [key, (bytes & 15) + (key === 11 ? 9 : 0)];
        indexOf(piece, pair);
        picks.push(pair);
      }
      assert.equal(bytes, 0);
    }
  }
  return picks;
}

const buffCode = name => {
  if (name == null) return 0;
  if (name === 'forge_luck') return 1;
  assert.equal(name, 'forge_protection');
  return 2;
};

// Campaign entry point. apply({kind, rarity, code, seed, reroll, luck, skill,
// known, buff, protection}) returns the probe fields plus the original totals.
// Recipe level comes from the seed. For advanced recipes known defaults false.
// Vex's two shields join on request, so that the recorded corpus stays as it was.
export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url)), shields = false) {
  assert.equal(revision, '49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31');
  // Smith pins and loads the same seed and engine modules with stable IDs.
  const {recipes, roll} = await smith(game);
  const {urls, close} = pinned(game, modules, {});
  let engine, templates, order, ALL_SKILLS;
  try {
    engine = {...await import(urls.crit), ...await import(urls.rarity)};
    templates = (await import(urls.items)).getAllItemTemplates();
    order = (await import(urls.shared)).ITEM_RARITY_CONSTANTS.ORDER;
    ({ALL_SKILLS} = await import(urls.player));
  } finally {
    close();
  }
  const {AppError} = await import(errors);
  const service = handlers(game);
  const byKind = new Map(recipes.map(r => [r.kind, r]));
  const gear = new Map();
  // Wardrobe starts with the historical 36, then adds remaining seed gear.
  const first = new Set(recipes.filter(r => r.kind <= 36).map(r => r.resultTemplateId));
  const rest = templates.filter(t => ['weapon','armor'].includes(t.itemType) && !first.has(t.id));
  assert.equal(rest.length, 126);
  for (let kind = 1; kind <= 143; kind++) {
    if (!shields && (kind === 137 || kind === 138)) continue;
    const recipe = byKind.get(kind);
    const template = kind <= 36 ? recipe.resultTemplate : rest[kind - 37];
    if (recipe) assert.deepEqual(template, recipe.resultTemplate);
    gear.set(kind, {kind, template, recipe, ...alphabet(template, engine)});
  }
  assert.deepEqual([...gear.keys()].filter(k => !byKind.has(k)), [41,42,43,136,...(shields ? [137,138] : [])]);

  function request(input, options = {}) {
    const {kind, rarity, code = 0, reroll = false, skill = 0, luck = 0,
      buff = 0, protection = false, seed = 0} = input;
    const piece = gear.get(kind), {template, recipe} = piece;
    const known = !!recipe && (!recipe.isAdvanced || !!input.known);
    const before = decode(piece, rarity, code);
    const target = {id: 'target', ownerId: 'player', quantity: 1, template, templateId: template.id,
      rarity: order[rarity - 1], bonusStats: totals(before), currentDurability: 0,
      maxDurability: template.maxDurability, ...options.target};
    const other = gear.get(options.otherKind ?? kind).template;
    const sacrifice = {id: 'sacrifice', ownerId: 'player', quantity: 1, template: other,
      templateId: other.id, rarity: order[(options.otherRarity ?? rarity) - 1], ...options.sacrifice};
    const event = {next: seed, tape: [], consumed: [], paid: false, deleted: false};
    const random = () => {
      event.next = (Math.imul(event.next, 1664525) + 1013904223) >>> 0;
      const value = event.next / 2 ** 32;
      event.tape.push(value);
      return value;
    };
    const prisma = {
      player: {findUnique: () => ({currentZoneId: 'town'})},
      zone: {findUnique: () => ({name: 'town', maxCraftingLevel: options.facility ?? 1})},
      craftingRecipe: {findFirst({where}) {
        assert.equal(where.resultTemplateId, template.id);
        return recipe ?? null;
      }},
      playerRecipe: {findUnique: () => known ? {recipeId: recipe.id} : null},
      playerEquipment: {findFirst: ({where}) => where.itemId === options.equipped ? {slot: template.slot} : null},
      item: {
        findUnique: ({where}) => [target, sacrifice].find(t => t.id === where.id),
        update({where, data}) {
          assert.equal(where.id, target.id);
          assert.ok(event.paid && !event.write);
          event.write = data;
        },
        delete({where}) {
          assert.equal(where.id, target.id);
          assert.ok(event.paid && !event.deleted);
          event.deleted = true;
        },
      },
      async $transaction(run) {
        assert.ok(!event.paid);
        const result = await run({item: {deleteMany({where}) {
          assert.deepEqual(where, {id: 'sacrifice', ownerId: 'player', quantity: 1});
          assert.ok(Number.isInteger(event.cost) && !event.removed);
          event.removed = !options.lost;
          return {count: Number(event.removed)};
        }}});
        assert.ok(event.removed);
        event.paid = true;
        return result;
      },
    };
    const routes = service({
      ...engine, prisma, ALL_SKILLS, AppError, Math: Object.assign(Object.create(Math), {random}),
      rollBonusStat: (...args) => using(random, () => engine.rollBonusStat(...args)),
      rollBonusStatsForRarity: args => using(random, () => engine.rollBonusStatsForRarity(args)),
      getHpState: () => ({isRecovering: !!options.recovering}),
      getEquipmentStats: () => ({luck: options.equipmentLuck ?? 0}),
      getPlayerProgressionState: () => ({attributes: {luck: luck - (options.equipmentLuck ?? 0)}}),
      getBuffValue: () => buff / 100, hasActiveBuff: () => !!protection,
      consumeBuffStandalone: (_, name) => event.consumed.push(name),
      getSkillLevel(_, type) {
        assert.equal(type, recipe.skillType);
        return skill;
      },
      spendWithTaxTx(_, id, cost) {
        assert.equal(id, 'player');
        assert.equal(event.cost, undefined);
        if (cost > (options.turns ?? Infinity)) throw new AppError(400, 'fixture bank', 'FIXTURE_SHORT');
        event.cost = cost;
        return {turnSpend: {spent: cost}, taxResult: null};
      },
      createActivityLog(entry) {
        event.log = entry;
        return {id: 'log'};
      },
    });
    const wire = [+reroll, kind, rarity, code, luck, recipe ? skill : 0,
      recipe?.requiredLevel ?? 0, +known, buff, +protection, seed];
    return {routes, target, sacrifice, before, event, piece, wire};
  }

  async function matches(reroll, kind, rarity, otherKind, otherRarity) {
    const {routes, target, sacrifice} = request({kind, rarity}, {otherKind, otherRarity});
    try {
      await routes.getValidatedSacrificialItem({
        playerId: 'player', targetItemId: target.id, sacrificialItemId: sacrifice.id,
        rarity: target.rarity, action: reroll ? 'reroll' : 'upgrade',
        ...(reroll ? {templateId: target.templateId} : {itemType: target.template.itemType}),
      });
      return true;
    } catch (e) {
      if (e.code !== 'FORGE_INVALID_SACRIFICE') throw e;
      return false;
    }
  }

  async function apply(input, options = {}) {
    const {routes, target, sacrifice, before, event, piece, wire} = request(input, options);
    const {reroll, rarity, code = 0} = input;
    const body = {itemId: target.id, sacrificialItemId: options.same ? target.id : sacrifice.id};
    let response;
    try {
      await routes[reroll ? '/reroll' : '/upgrade']({player: {playerId: 'player'}, body},
        {json: value => { response = value; }});
    } catch (e) {
      if (!(e instanceof AppError)) throw e;
      assert.ok(!event.paid && !event.write && !event.deleted && !event.log && !event.removed);
      assert.equal(event.tape.length + event.consumed.length, 0);
      return {wire, error: e.code};
    }
    const {forge, stateUpdates} = response;
    const {tape, next, cost, consumed, log, write, deleted} = event;
    assert.ok(event.paid);
    assert.equal(log.turnsSpent, cost);
    assert.equal(response.turns.spent, cost);
    assert.equal(log.result.sacrificialItem.templateId, sacrifice.templateId);
    assert.deepEqual(stateUpdates.removed, deleted ? ['sacrifice','target'] : ['sacrifice']);
    assert.equal(!!write, forge.success);
    assert.equal(deleted, !!forge.destroyed);
    assert.equal(new Set(consumed).size, consumed.length);
    const status = reroll ? 4 : forge.success ? 1 : forge.protected ? 2 : 3;
    const after = deleted ? 0 : order.indexOf(write?.rarity ?? target.rarity) + 1;
    assert.equal(after, deleted ? 0 : rarity + Number(status === 1));
    const picks = deleted || reroll ? [] : before.slice();
    if (!reroll) {
      assert.equal(forge.roll, tape[0]);
      assert.equal(log.result.luckStat, wire[4]);
      assert.equal(log.result.buffUsed, forge.buffUsed);
      assert.equal(+forge.success + +forge.protected + +forge.destroyed, 1);
    }
    if (write) {
      assert.deepEqual(log.result.previousBonusStats, target.bonusStats);
      assert.deepEqual(stateUpdates.updated, [{...target, ...write}]);
      // Recover reroll order from the actual tape, not object key order.
      let i = reroll ? 0 : 1;
      const count = reroll ? engine.getBonusSlotCount(target.rarity) : 1;
      for (let n = 0; n < count; n++) {
        const rolled = using(() => tape[i++], () => engine.rollBonusStat(piece.pool, piece.template.baseStats));
        if (!reroll) assert.deepEqual(rolled, {stat: forge.addedBonusStat, value: forge.addedBonusValue});
        picks.push(pick(rolled));
      }
      assert.equal(i, tape.length);
      assert.deepEqual(write.bonusStats, forge.bonusStats);
      assert.deepEqual(write.bonusStats, log.result.bonusStats);
    } else {
      assert.equal(tape.length, 1);
      if (deleted) assert.deepEqual(log.result.destroyedItem.bonusStats, target.bonusStats);
    }
    const bonusStats = deleted ? null : (write ?? target).bonusStats;
    assert.deepEqual(totals(picks), bonusStats);
    const result = write ? encode(piece, after, picks) : deleted ? 0 : code;
    if (after) assert.deepEqual(decode(piece, after, result), picks);
    return {wire, cost, chance: reroll ? 1 : forge.adjustedChance, status, kind: piece.kind,
      rarity: after, code: result, next, draws: tape.length,
      consumed: consumed.reduce((mask, key) => mask | buffCode(key), 0),
      reported: buffCode(forge.buffUsed), picks, bonusStats};
  }
  return {gear, request, apply, matches, roll, decode: (kind, rarity, code) => decode(gear.get(kind), rarity, code)};
}
