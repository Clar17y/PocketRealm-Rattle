// Offline workshop oracle. Only hash-checked git objects supply game code and
// seed data. One synthetic player, one common stack per template, no stash,
// equipment, guild, buffs, expeditions, concurrent writers or external effects.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { database, errors, pinned, revision, shared, stub } from '../../inventory/pinned.mjs';

const game = process.argv[2] ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const files = {
  shared,
  types: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  recipes: ['packages/database/prisma/seed-data/recipes.ts',
    '7071f7e51ebb8fd5eb2d52c84f255d1687a904cd25862a66f3666fea3d91ecb9'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  turns: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  xp: ['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  capacity: ['packages/game-engine/src/inventory/inventoryCapacity.ts',
    '377ffd2b5a11c7839ccbafb8caadf8a85a453024784b695c42f63c162f55d492'],
  price: ['packages/game-engine/src/inventory/sellPrice.ts',
    '8c03310bb677e95d9f5da342d141928b78b41d6e63d0b8f41b0b88097efc3ccf'],
  routes: ['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  bank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  tax: ['apps/api/src/services/guildTaxService.ts',
    '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  health: ['apps/api/src/services/hpService.ts',
    '0513b3f0226005bf61a483c06ff5e70466e30ef206dd6088a82b36415b158dba'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  grant: ['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
  helpers: ['apps/api/src/services/crafting/helpers.ts',
    '5c97614082087491ea8d793b76fe4d3251c7e165d7142de89d7e35b1ab9726fc'],
  crafting: ['apps/api/src/services/crafting/craftRouteService.ts',
    '47cfe749203abaa8ce4b6452e4aa60fea7da4384dd7c30c17eee71a39f6c05f5'],
  sale: ['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
  use: ['apps/api/src/services/consumableService.ts',
    'f54b29d148224722505fa418feb0dcc8b72fa34637dedb30e88df1dbe70e8b51'],
};

const url = key => JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href);
const exportsFrom = (...keys) => keys.map(k => 'export * from ' + url(k) + ';').join('\n');
// Seed UUIDs become deterministic join keys. Zod is bypassed for valid typed
// inputs and seeded effects. Keep the grant intact to observe skill points.
const local = stub(`
  import { prisma } from '${database}';
  const chain = () => z;
  export const z = { string: chain, uuid: chain, number: chain, int: chain, positive: chain,
    min: chain, max: chain, default: chain, array: chain, object: chain, parse: value => value };
  z.coerce = z;
  export const consumableEffectSchema = {safeParse: data => ({success: true, data})};
  export const normalizePlayerAttributes = a => a;
  export const getEquipmentStats = async () => ({health: 0});
  export const getSkillLevel = (id, type) => prisma.level(id, type);
  export const getPlayerGuildId = async () => null;
  export const getPlayerGuildModifiers = async () => ({xpBoost: 0});
  export const getBuffValue = async () => 0;
  export const consumeBuffIfActive = async () => 0;
  export const logger = {info() {}};
  export const routeJson = x => x;
  export const createActivityLog = async () => ({id: 'log'});
  const empty = async () => [];
  export {empty as checkActivityLockout, empty as trackProgress,
    empty as fetchItemDTOs, empty as fetchSkillDTOs, empty as fetchCharacterProgression,
    empty as fetchInventoryMeta, empty as fetchMaterialTotals};
  export const buildInventoryStateUpdates = x => x;
  const excluded = () => {throw Error('Unexpected workshop dependency');};
  export {excluded as calculateTreasuryCap, excluded as addGuildXp, excluded as consumeBuffStandalone,
    excluded as broadcastCraftActivity, excluded as getResourceState, excluded as incrementStats,
    excluded as checkAchievements, excluded as emitAchievementNotifications, excluded as respawnToHomeTown};
`);
const aliases = {
  '@pocketrealm/database': database,
  '@pocketrealm/shared': stub(exportsFrom('shared', 'types') + `
    export const SkillType = undefined, SkillXpResult = undefined;
    export function isRarityAtLeast(){ throw Error('Unexpected rarity roll'); }`),
  '@pocketrealm/game-engine': stub(exportsFrom('hp', 'turns', 'xp', 'capacity', 'price') + `
    const excluded = () => {throw Error('Unexpected equipment, combat or pool action');};
    export {excluded as calculateCraftingCrit, excluded as rollBonusStatsForRarity,
      excluded as calculateCraftingTurnDiscount, excluded as calculateFleeResult,
      excluded as calculateStaminaRestHealing, excluded as calculateManaRestHealing};`),
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids': 'ids', zod: local, '../utils/jsonColumnSchemas': local,
  '../middleware/errorHandler': errors, '../middleware/errorHandler.js': errors,
  '../../middleware/errorHandler': errors, '../../logger': local,
  './turnBankService': 'bank', './guildTaxService': 'tax', './premiumEntitlement': 'premium',
  './hpService': 'health', './helpers': 'helpers', '../services/hpService.js': 'health',
  '../services/inventoryService.js': 'inventory', '../../services/inventoryService': 'inventory',
  '../../services/xpService': 'grant', '../../services/guildTaxService': 'tax',
  '../../services/premiumEntitlement': 'premium',
  '../../utils/routeHelpers.js': stub(`
    export {assertCanAct} from ${url('routes')};
    export const serializeXpGrant = x => x, trackAchievements = async () => {};`),
  '../../utils/routeServiceResponse': local,
  '../services/statsService.js': local, '../services/achievementService.js': local,
  '../services/zoneDiscoveryService.js': local, './attributesService': local, './resourceService': local,
};
for (const name of ['guildService', 'guildUpgradeService', 'buffService', 'equipmentService']) {
  aliases['./' + name] = local;
}
for (const name of ['guildService', 'guildUpgradeService', 'buffService', 'equipmentService',
  'activityLogService', 'chatActivityService', 'stateUpdateHelpers', 'progressService',
  'expeditionLockoutService', 'combatStatsService.js']) aliases['../../services/' + name] = local;

const { urls, close } = pinned(game, files, aliases);
const { getAllItemTemplates } = await import(urls.items);
const { getAllRecipes } = await import(urls.recipes);
const { craftItem } = await import(urls.crafting);
const { sellItem } = await import(urls.sale);
const { useConsumable } = await import(urls.use);
const { assertInTown } = await import(urls.routes);
const { recover } = await import(urls.health);
const { levelFromXp, characterLevelFromXp } = await import(urls.xp);
const { prisma } = await import(database);
const { AppError } = await import(errors);
close();

const epoch = Date.parse('2028-03-01T00:00:00.123Z');
const playerId = 'fixture';
// seed.ts sets Millbrook's limit. Forest Edge inherits schema.prisma's zero.
const zones = [
  { id: 'town', name: 'Millbrook', zoneType: 'town', maxCraftingLevel: 20 },
  { id: 'forest', name: 'Forest Edge', zoneType: 'wild', maxCraftingLevel: 0 },
];
const skills = ['refining', 'alchemy'];
const templates = getAllItemTemplates();
const byName = name => templates.find(t => t.name === name);
const raw = ['Copper Ore', 'Oak Log', 'Forest Sage', 'Rough Ruby', 'Tree Resin', 'Raw Amber'].map(byName);
const goods = ['Copper Ingot', 'Oak Plank', 'Minor Health Potion', 'Minor Stamina Potion',
  'Cut Ruby', 'Cut Resin', 'Cut Amber'].map(byName);
const available = getAllRecipes().filter(r => r.requiredLevel === 1 && !r.isAdvanced &&
  r.materials.every(m => raw.some(t => t.id === m.templateId)) &&
  templates.some(t => t.id === r.resultTemplateId && t.stackable));
assert.equal(available.length, goods.length);
const recipes = goods.map((resultTemplate, i) => {
  const r = available.find(row => row.resultTemplateId === resultTemplate.id);
  assert.deepEqual(r.materials, [{ templateId: raw[[0, 1, 2, 2, 3, 4, 5][i]].id, quantity: 2 }]);
  assert.deepEqual([r.turnCost, r.xpReward, r.skillType, resultTemplate.sellPrice],
    [5, i < 2 ? 8 : 6, i === 2 || i === 3 ? 'alchemy' : 'refining', [1, 1, 2, 2, 1, 1, 1][i]]);
  return { ...r, resultTemplate };
});

// A request owns a private draft across both original transactions. These
// mocks check the optimistic predicates but make no claim about live locks.
function fixture(s) {
  const writes = { bank: 0, skill: 0 };
  const bank = () => ({ playerId, currentTurns: s.turns, regenProgress: s.carry, lastRegenAt: new Date(s.turn_at) });
  function readPlayer({ where }) {
    assert.deepEqual(where, { id: playerId });
    return {
      id: playerId, currentZoneId: zones[s.zone].id, attributes: { vitality: 5 },
      currentHp: s.hp, lastHpRegenAt: new Date(s.hp_at), isRecovering: !!s.recovery,
      recoveryCost: s.recovery || null, characterXp: BigInt(s.character_xp),
      characterLevel: characterLevelFromXp(s.character_xp), attributePoints: s.attributes,
      account: { isPremium: !!s.champion_until, premiumExpiresAt: s.champion_until ? new Date(s.champion_until) : null },
    };
  }
  function skill({ playerId_skillType: key }) {
    assert.equal(key.playerId, playerId);
    const row = s.work[skills.indexOf(key.skillType)];
    assert.ok(row);
    return row;
  }
  // One stack per template lets us reuse template IDs as synthetic item IDs.
  const stacks = new Map();
  for (const [templates, counts] of [[raw, s.stock], [goods, s.goods]]) {
    templates.forEach((template, i) => stacks.set(template.id, { template, counts, i }));
  }
  function item(id) {
    const { template, counts, i } = stacks.get(id);
    const quantity = counts?.[i] ?? 0;
    return quantity ? { id, template, templateId: id, ownerId: playerId, quantity,
      inStash: false, equipment: [], isSoulbound: false, rarity: 'common',
      currentDurability: null, maxDurability: null } : null;
  }
  function set(id, quantity) {
    const { counts, i } = stacks.get(id);
    assert.ok(Number.isSafeInteger(quantity) && quantity >= 0);
    counts[i] = quantity;
    return item(id);
  }
  Object.assign(prisma, {
    $transaction: callback => callback(prisma),
    $queryRaw(query, id) {
      assert.match((query.strings ?? query).join('?'), /FOR UPDATE/);
      if (query.strings) {
        assert.equal(query.values[0], playerId);
        assert.ok(item(query.values[1]));
      } else assert.equal(id, playerId);
      return [];
    },
    guildMember: { findUnique: async () => null },
    playerEquipment: { findMany: async () => [] },
    zone: { findUnique: ({ where }) => zones.find(z => z.id === where.id) },
    craftingRecipe: { findUnique: ({ where }) => recipes.find(r => r.id === where.id) },
    turnBank: {
      findUnique: bank,
      updateMany({ where, data }) {
        assert.deepEqual(where, bank());
        writes.bank++;
        s.turns = data.currentTurns;
        s.carry = data.regenProgress;
        s.turn_at = +data.lastRegenAt;
        return { count: 1 };
      },
    },
    player: {
      findUnique: readPlayer,
      updateMany({ where, data }) {
        const row = readPlayer({ where: { id: playerId } });
        for (const key of Object.keys(where)) assert.deepEqual(where[key], row[key]);
        s.hp = data.currentHp;
        s.hp_at = +data.lastHpRegenAt;
        if (data.isRecovering === false) s.recovery = 0;
        return { count: 1 };
      },
      update({ where, data }) {
        assert.equal(where.id, playerId);
        if (data.gold) s.gold += data.gold.increment;
        if (data.characterXp) s.character_xp += Number(data.characterXp.increment);
        if (data.attributePoints) s.attributes += data.attributePoints.increment;
        return { gold: s.gold };
      },
    },
    level(id, type) {
      assert.equal(id, playerId);
      return levelFromXp(s.work[skills.indexOf(type)].xp);
    },
    playerSkill: {
      findUnique({ where }) {
        const row = skill(where);
        return { xp: BigInt(row.xp), level: levelFromXp(row.xp), dailyXpGained: row.window,
          lastXpResetAt: new Date(row.reset_at) };
      },
      update({ where, data }) {
        writes.skill++;
        const row = skill(where);
        row.xp = Number(data.xp);
        row.window = data.dailyXpGained;
        if (data.lastXpResetAt) row.reset_at = +data.lastXpResetAt;
      },
    },
    item: {
      findUnique: ({ where }) => item(where.id),
      findFirst({ where }) {
        assert.deepEqual(where, { ownerId: playerId, templateId: where.templateId, inStash: false });
        return item(where.templateId);
      },
      findMany({ where }) {
        assert.equal(where.ownerId, playerId);
        const ids = where.templateId ? [where.templateId] : [...stacks.keys()];
        return ids.map(item).filter(Boolean);
      },
      create({ data }) {
        assert.equal(data.ownerId, playerId);
        assert.equal(data.rarity, 'common');
        assert.equal(item(data.templateId), null);
        return set(data.templateId, data.quantity);
      },
      update({ where, data }) {
        assert.ok(item(where.id) && data.quantity > 0);
        return set(where.id, data.quantity);
      },
      delete({ where }) {
        assert.ok(item(where.id));
        set(where.id, 0);
      },
    },
  });
  return writes;
}

async function apply(s, action, form) {
  const { quantity } = form;
  if (action === 'craft') {
    const recipe = recipes[form.recipe];
    const { crafted, turns, xp, craftedItemDetails } = await craftItem({
      player: { playerId }, body: { recipeId: recipe.id, quantity },
    });
    assert.deepEqual(crafted.craftedItemIds, [recipe.resultTemplateId]);
    assert.deepEqual(craftedItemDetails, []);
    assert.equal(turns.spent, recipe.turnCost * quantity);
    assert.equal(turns.previousTurns - turns.spent, s.turns);
    assert.equal(xp.skillType, recipe.skillType);
    assert.equal(xp.xpResult.xpGained, recipe.xpReward * quantity);
    const row = s.work[skills.indexOf(xp.skillType)];
    assert.equal(row.xp, xp.newTotalXp);
    assert.equal(row.window, xp.newDailyXpGained);
    assert.equal(s.character_xp, xp.characterXpAfter);
    assert.equal(s.attributes, xp.attributePointsAfter);
    // The original grant returns the points separately from the skill write.
    row.points += xp.skillPointsGained;
    return { spent: turns.spent, skill: xp.skillType, gained: xp.boostedXpAfterEfficiency,
      character: xp.characterXpGain, points: xp.skillPointsGained };
  }
  if (action === 'recover') {
    const result = await recover(playerId);
    return { spent: result.turnsSpent };
  }
  if (action === 'use') {
    const result = await useConsumable(playerId, goods[form.item].id);
    assert.equal(result.currentHp, s.hp);
    assert.equal(s.hp_at, epoch);
    assert.equal(result.remainingQuantity ?? 0, s.goods[form.item]);
    return { spent: 0, before: result.previousHp, healed: result.healedAmount };
  }
  assert.ok(action === 'sell-goods' || action === 'sell');
  await assertInTown(playerId);
  const template = (action === 'sell' ? raw : goods)[form.item];
  const result = await sellItem(playerId, template.id, quantity);
  assert.equal(result.goldEarned, template.sellPrice * quantity);
  assert.equal(result.newGold, s.gold);
  return { spent: 0, earned: result.goldEarned };
}

const emptySkill = () => ({ xp: 0, window: 0, reset_at: epoch, points: 0 });
const craft = (recipe, quantity, code = null) => ['craft', { recipe, quantity }, code];
const use = (item, code = null) => ['use', { item }, code];
const sell = (item, quantity, code = null) => ['sell-goods', { item, quantity }, code];
const recoverForm = ['recover', {}, null];
const games = [];

async function observe(group, initial, requests, format = initial.goods ? 'PR3' : 'PR2') {
  let stored = initial;
  const steps = [];
  for (const [action, fields, expected] of requests) {
    const form = { rev: stored.rev - Number(expected === 'STALE_FORM'), ...fields };
    const draft = structuredClone(stored);
    // Only a successful craft publishes these new fields. A failed first
    // attempt leaves both previously absent clocks uninitialized on disk.
    if (action === 'craft' && !draft.goods) {
      draft.goods = goods.map(() => 0);
      draft.work = skills.map(emptySkill);
    }
    const before = structuredClone(draft);
    const writes = fixture(draft);
    let code = null, status = 200, outcome = null;
    try {
      // Revisions, the signed wallet and stack limits are local save rules.
      if (form.rev !== stored.rev) throw new AppError(409, 'Stale', 'STALE_FORM');
      if (form.rev === 4294967295) throw new AppError(409, 'Exhausted', 'REVISION_LIMIT');
      const result = await apply(draft, action, form);
      if (draft.gold > 2147483647) throw new AppError(400, 'Overflow', 'GOLD_LIMIT');
      if (draft.goods?.some(n => n > 1000000)) throw new AppError(400, 'Overflow', 'STOCK_LIMIT');
      outcome = result;
      assert.equal(draft.turn_at, outcome.spent ? epoch : stored.turn_at);
      draft.rev++;
      stored = draft;
    } catch (err) {
      if (!(err instanceof AppError)) throw err;
      ({ code, status } = err);
      // Local storage limits discard a successful original operation.
      if (code !== 'GOLD_LIMIT' && code !== 'STOCK_LIMIT') assert.deepEqual(draft, before);
    }
    assert.equal(code, expected, group + ' ' + action + ' ' + code);
    const crafted = action === 'craft' && (!code || code === 'STOCK_LIMIT');
    assert.equal(writes.bank, Number(crafted || (!code && action === 'recover')));
    assert.equal(writes.skill, Number(crafted));
    steps.push({ action, form, code, status, outcome, stored });
  }
  games.push({ group, format, initial, steps });
  return steps;
}

// Synthetic snapshots, not a claim to have replayed earlier gathering or
// training. No turns are charged for setup or for the saved simulated bout.
function start(overrides = {}) {
  return {
    rev: 37, turns: 500, carry: 51, turn_at: epoch - 2999, champion_until: 0,
    hp: 35, hp_at: epoch - 27, stamina: 18, stamina_at: epoch - 28, mana: 5, mana_at: epoch - 29,
    recovery: 0, bout: [epoch - 500, 0, 6, 11, 14],
    zone: 0, previous: 1, discovered_at: epoch - 60000, seed: 1976948425, gold: 7,
    character_xp: 72, attributes: 0, nodes: [0, 1, 2].map(() => ({ remaining: 64, decayed: 0 })),
    skills: [1, 2, 3].map(i => ({ xp: 80, window: 80, reset_at: epoch - i * 60000, points: 1 })),
    stock: [7, 6, 12, 6, 6, 6], ...overrides,
  };
}

async function scenarios() {
  const legacy = start({ hp: 0, recovery: 125, previous: 0, discovered_at: 0, seed: 12345,
    character_xp: 0, attributes: 0, gold: 0, nodes: [0, 1, 2].map(() => ({ remaining: 0, decayed: 0 })),
    skills: [0, 1, 2].map(emptySkill), stock: raw.map(() => 0) });
  await observe('legacy-empty', { ...legacy, hp: 35, recovery: 0 }, [
    craft(2, 1, 'INSUFFICIENT_ITEMS'), use(2, 'NOT_FOUND'), sell(2, 1, 'NOT_FOUND'),
  ], 'PR1');
  await observe('legacy', legacy, [craft(0, 1, 'IS_RECOVERING'), use(2, 'NOT_FOUND'),
    recoverForm, craft(0, 1, 'INSUFFICIENT_ITEMS'), sell(0, 1, 'NOT_FOUND')], 'PR1');

  const all = await observe('all-recipes', start(), [
    use(2, 'NOT_FOUND'), sell(0, 1, 'NOT_FOUND'), craft(1, 4, 'INSUFFICIENT_ITEMS'),
    ['sell', { item: 0, quantity: 1 }, null],
    ...recipes.flatMap((_, i) => [craft(i, 2), craft(i, 2, 'STALE_FORM'), craft(i, 1)]),
    craft(2, 1, 'INSUFFICIENT_ITEMS'), craft(3, 1, 'INSUFFICIENT_ITEMS'),
  ]);
  const stocked = all.at(-1).stored;
  assert.deepEqual(stocked.stock, raw.map(() => 0));
  assert.deepEqual(stocked.goods, goods.map(() => 3));
  assert.equal(stocked.turns, 502 - 7 * 15);
  assert.equal(stocked.attributes, 1);
  assert.equal(stocked.work[0].points, 1);

  const sales = await observe('stack-sales', { ...stocked, stock: [2, 1, 3, 1, 1, 1] }, [
    use(0, 'INVALID_ITEM_TYPE'), sell(2, 4, 'INVALID_QUANTITY'),
    ...goods.flatMap((_, i) => [sell(i, 1), sell(i, 1, 'STALE_FORM'), sell(i, 2), sell(i, 1, 'NOT_FOUND')]),
    ['sell', { item: 2, quantity: 1 }, null],
  ]);
  assert.deepEqual(sales.at(-1).stored.goods, goods.map(() => 0));
  assert.equal(sales.at(-1).stored.gold, stocked.gold + 27 + 1);
  await observe('wallet', { ...stocked, gold: 2147483645 }, [
    sell(2, 2, 'GOLD_LIMIT'), sell(2, 1), sell(0, 1, 'GOLD_LIMIT'), use(2),
  ]);
  const crowded = structuredClone(stocked);
  crowded.goods[4] = 999999;
  crowded.stock[3] = 6;
  await observe('stack-limit', crowded, [
    craft(4, 2, 'STOCK_LIMIT'), craft(4, 1), craft(4, 1, 'STOCK_LIMIT'), sell(4, 1), craft(4, 1),
  ]);

  const sharedSage = await observe('shared-sage', start({ stock: [0, 0, 7, 0, 0, 0] }), [
    craft(3, 1), craft(2, 3, 'INSUFFICIENT_ITEMS'), craft(2, 2), craft(3, 1, 'INSUFFICIENT_ITEMS'),
    use(3, 'COMBAT_ONLY'), use(2), use(2, 'STALE_FORM'), use(2), use(2, 'NOT_FOUND'),
  ]);
  assert.equal(sharedSage[2].stored.stock[2], 1);
  assert.equal(sharedSage[5].outcome.healed, 50);
  assert.equal(sharedSage[7].outcome.healed, 40);
  const [potions] = await observe('alchemy-level', start({ stock: [0, 0, 32, 0, 0, 0] }), [
    craft(2, 14), craft(3, 2), use(2), sell(2, 13),
  ]);
  assert.equal(potions.outcome.points, 1);
  assert.equal(potions.outcome.character, 25);

  await observe('no-turns', start({ turns: 0, turn_at: epoch - 999 }), [
    craft(0, 99999, 'INSUFFICIENT_ITEMS'), craft(0, 1, 'INSUFFICIENT_TURNS'),
  ]);
  for (const [tier, until] of Object.entries({ expired: epoch - 1, boundary: epoch, active: epoch + 1 })) {
    const active = tier === 'active';
    const timed = start({ champion_until: until, turns: 8, carry: 90, turn_at: epoch - 1000 });
    const steps = await observe('bank-' + tier, timed, [
      craft(0, 2, active ? null : 'INSUFFICIENT_TURNS'),
      craft(0, 1, active ? 'INSUFFICIENT_TURNS' : null),
      craft(0, 1, 'INSUFFICIENT_TURNS'),
    ]);
    const last = steps.at(-1).stored;
    assert.deepEqual([last.turns, last.carry], active ? [0, 0] : [4, 90]);
  }
  await observe('last-revision', start({ rev: 4294967294 }), [
    craft(2, 1), craft(2, 1, 'STALE_FORM'), use(2, 'REVISION_LIMIT'),
  ]);

  const forest = { ...stocked, zone: 1, previous: 0, turns: 0, turn_at: epoch - 10000,
    hp: 63, hp_at: epoch - 10000, stamina: 0 };
  const away = await observe('forest', forest, [
    craft(1, 1, 'NO_CRAFTING_FACILITY'), sell(2, 1, 'NOT_IN_TOWN'),
    use(3, 'COMBAT_ONLY'), use(2), use(2), use(2, 'FULL_HP'),
  ]);
  assert.equal(away[3].outcome.before, 69);
  assert.equal(away[4].outcome.healed, 6);
  for (const age of [1666, 1667]) {
    const [step] = await observe('hp-tick-' + age, { ...stocked, hp: 124, hp_at: epoch - age },
      [use(2, age === 1667 ? 'FULL_HP' : null)]);
    if (!step.code) assert.equal(step.outcome.healed, 1);
  }
  await observe('knockout', { ...stocked, hp: 0, recovery: 125, hp_at: epoch - 60000 }, [
    use(2, 'IS_RECOVERING'), use(3, 'COMBAT_ONLY'), craft(4, 1, 'IS_RECOVERING'),
    sell(3, 1), recoverForm, use(2),
  ]);

  const period = 43200000;
  for (const [index, type] of skills.entries()) {
    // Expected awards for a batch of three ingots or health potions.
    for (const [age, xp, gains] of [
      [period - 1, 10000, [0, 0]], [period, 10000, [24, 18]], [period - 1, 5000, [18, 14]],
    ]) {
      const s = structuredClone(stocked);
      const i = index === 0 ? 0 : 2;
      s.stock[i] = 8;
      s.work[index] = { xp, window: xp, reset_at: epoch - age, points: levelFromXp(xp) - 1 };
      s.character_xp = 72 + Math.floor(xp * 0.3) + Math.floor(s.work[1 - index].xp * 0.3);
      s.attributes = characterLevelFromXp(s.character_xp) - 1;
      const [first, second] = await observe(type + '-' + age + '-' + xp, s, [craft(i, 3), craft(i, 1)]);
      assert.equal(first.outcome.gained, gains[index]);
      assert.equal(second.stored.work[index].reset_at, age === period ? epoch : epoch - age);
      assert.deepEqual(second.stored.work[1 - index], s.work[1 - index]);
    }
  }
}

const Clock = Date;
try {
  globalThis.Date = class extends Clock {
    constructor(...args) { super(...(args.length ? args : [epoch])); }
    static now() { return epoch; }
  };
  await scenarios();
} finally {
  globalThis.Date = Clock;
}
const steps = games.flatMap(g => g.steps);
const summary = { games: games.length, submissions: steps.length, accepted: {}, refused: {} };
for (const { action, code } of steps) {
  const counts = code ? summary.refused : summary.accepted;
  counts[code ?? action] = (counts[code ?? action] ?? 0) + 1;
}
console.log(JSON.stringify({ revision, epoch, summary, games }));
