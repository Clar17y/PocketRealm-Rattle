// Node 24, offline. Each call gets a private inventory, clock, turn bank and
// skill. We run the pinned route through both transactions for stackable
// outputs. No live DB, contention, HTTP, guild, expedition, equipment or buffs.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { stripTypeScriptTypes } from 'node:module';
import { compileFunction } from 'node:vm';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { database, errors, pinned, revision, shared, stub } from '../../inventory/pinned.mjs';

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
};

function checked(game, path, hash) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), hash, path);
  return bytes.toString();
}

async function load(game) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const seed = checked(game, 'packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2');
  const schema = checked(game, 'packages/database/prisma/schema.prisma',
    'aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5');
  assert.match(schema, /maxCraftingLevel\s+Int\?\s+@default\(0\)/);

  const url = key => JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href);
  const exportsFrom = (...keys) => keys.map(k => 'export * from ' + url(k) + ';').join('\n');
  // Zod substitute for this route only. Apply the numeric constraints
  // declared by craftSchema. UUIDs are symbolic and seeded materials trusted.
  const local = stub(`
    import { prisma } from '${database}';
    import { AppError } from '${errors}';
    const identity = { uuid() {return this;}, min() {return this;}, max() {return this;}, parse: value => value };
    export const z = {
      string: () => identity, array: () => identity,
      object: shape => ({parse: body => ({...body, quantity: shape.quantity.parse(body.quantity)})}),
      number: () => ({
        int() {return this;}, positive() {return this.min(1);},
        min(n) {this.low = n; return this;}, max(n) {this.high = n; return this;},
        default(n) {this.fallback = n; return this;},
        parse(n = this.fallback) {
          if (!Number.isInteger(n) || n < this.low || n > this.high)
            throw new AppError(400, 'Local quantity validation', 'INVALID_QUANTITY');
          return n;
        },
      }),
    };
    z.coerce = z;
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
    export const fetchItemDTOs = async ids => ids;
    const empty = async () => [];
    export {empty as checkActivityLockout, empty as trackProgress,
      empty as fetchSkillDTOs, empty as fetchCharacterProgression,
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
    '@pocketrealm/game-engine': stub(exportsFrom('hp', 'turns', 'xp', 'capacity') + `
      const excluded = () => {throw Error('Unexpected equipment, combat or pool action');};
      export {excluded as calculateCraftingCrit, excluded as rollBonusStatsForRarity,
        excluded as calculateCraftingTurnDiscount, excluded as calculateFleeResult,
        excluded as calculateStaminaRestHealing, excluded as calculateManaRestHealing};`),
    crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
    './ids': 'ids', zod: local,
    '../middleware/errorHandler': errors, '../middleware/errorHandler.js': errors,
    '../../middleware/errorHandler': errors, '../../logger': local,
    './turnBankService': 'bank', './guildTaxService': 'tax', './premiumEntitlement': 'premium',
    './hpService': 'health', './helpers': 'helpers', '../services/hpService.js': 'health',
    '../services/inventoryService.js': 'inventory', '../../services/inventoryService': 'inventory',
    '../../services/xpService': 'grant', '../../services/guildTaxService': 'tax',
    '../../services/premiumEntitlement': 'premium',
    '../../utils/routeHelpers.js': stub(`
      export {assertCanAct, serializeXpGrant} from ${url('routes')};
      export const trackAchievements = async () => {};`),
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
  try {
    const { IDS } = await import(urls.ids);
    for (const [group, entries] of Object.entries(IDS)) {
      for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
    }
    const start = seed.indexOf('const explorationTiers =');
    const end = seed.indexOf('const zonesWithFlavor', start);
    assert.ok(start >= 0 && end > start);
    const body = stripTypeScriptTypes(seed.slice(start, end));
    const zones = compileFunction(body + '\nreturn zones;', ['IDS'])(IDS)
      .map(z => ({ maxCraftingLevel: 0, ...z }));
    assert.deepEqual(zones.map(z => z.maxCraftingLevel), [20,0,0,0,0,0,0,null,0,0,0]);
    const { getAllItemTemplates } = await import(urls.items);
    const { getAllRecipes } = await import(urls.recipes);
    const templates = new Map(getAllItemTemplates().map(t => [t.id, t]));
    const seedRows = getAllRecipes().map(r => ({ ...r, resultTemplate: templates.get(r.resultTemplateId) }));
    const first = [IDS.proc.copperIngot, IDS.proc.oakPlank, IDS.pots.minorHealthPotion,
      IDS.pots.minorStaminaPotion, IDS.gems.cutRuby, IDS.gems.cutResin, IDS.gems.cutAmber];
    const stacks = seedRows.filter(r => r.resultTemplate.stackable);
    const recipes = [...first.map(id => stacks.find(r => r.resultTemplateId === id)),
      ...stacks.filter(r => !first.includes(r.resultTemplateId)), ...seedRows.filter(r => !r.resultTemplate.stackable)];
    assert.deepEqual([recipes.length, stacks.length, new Set(recipes.map(r => r.id)).size], [196,59,196]);
    for (const r of recipes) {
      assert.ok(r.materials.length >= 1 && r.materials.length <= 3);
      assert.equal(new Set([r.resultTemplateId, ...r.materials.map(m => m.templateId)]).size, r.materials.length + 1);
      assert.ok(r.materials.every(m => templates.get(m.templateId).stackable));
    }
    const { craftItem } = await import(urls.crafting);
    const { assertZoneAllowsRecipeLevel } = await import(urls.helpers);
    const { getInventoryState } = await import(urls.inventory);
    const { xpForLevel } = await import(urls.xp);
    const { TURN_CONSTANTS, INVENTORY_CONSTANTS, CRAFTING_CONSTANTS } = await import(urls.shared);
    const { prisma } = await import(database);
    const { AppError } = await import(errors);
    assert.equal(CRAFTING_CONSTANTS.MAX_CRAFT_QUANTITY_SANITY, 99999);
    // No level 21 seed row is needed to exercise the exact +1 boundary.
    assertZoneAllowsRecipeLevel(zones[0], 20);
    assert.throws(() => assertZoneAllowsRecipeLevel(zones[0], 21), { code: 'FORGE_LEVEL_TOO_LOW' });
    return { zones, recipes, templates, craftItem, getInventoryState, xpForLevel, prisma, AppError,
      capacity: INVENTORY_CONSTANTS.BASE_CAPACITY, bankCap: TURN_CONSTANTS.BANK_CAP };
  } finally {
    close();
  }
}

const playerId = 'fixture';
const epoch = Date.parse('2028-03-01T00:00:00.123Z');
const empty = [0,0,0];
const byAge = (a, b) => a.createdAt - b.createdAt || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

// Physical item IDs and timestamps are separate from template IDs. Insert
// newest first so ignoring the service's orderBy cannot accidentally work.
function fixture(f, s) {
  const { prisma, templates } = f;
  const r = f.recipes[s.id];
  const items = new Map();
  function add(id, templateId, quantity, inStash, age) {
    if (!quantity) return;
    const row = { id, templateId, quantity, inStash, createdAt: new Date(epoch - age),
      template: templates.get(templateId) };
    items.set(id, row);
    return row;
  }
  r?.materials.forEach(({ templateId }, i) => {
    const [carried, stored, older] = s.rows[i];
    assert.ok(older <= carried && (!older || stored));
    add(i + 'c', templateId, carried - older, false, 1);
    add(i + 'b', templateId, stored, true, s.tie ? 1 : 2);
    add(i + 'a', templateId, older, false, s.tie ? 1 : 3);
  });
  if (s.stashed) add('stash', r.resultTemplateId, s.stashed, true, 4);
  if (s.output) add('out', r.resultTemplateId, s.output, false, 5);
  const carried = () => [...items.values()].filter(row => !row.inStash);
  const occupied = new Set(carried().map(row => row.templateId)).size;
  const padding = f.capacity - s.free - occupied;
  assert.ok(padding >= 0);
  for (let i = 0; i < padding; i++) add('pad' + i, f.recipes[59].resultTemplateId, 1, false, 5);

  const bank = { playerId, currentTurns: s.turns, regenProgress: 37, lastRegenAt: new Date(epoch) };
  const skill = { level: s.level, xp: BigInt(f.xpForLevel(s.level)), dailyXpGained: 0, lastXpResetAt: new Date(epoch) };
  const player = { id: playerId, currentZoneId: f.zones[s.zone].id, attributes: { vitality: 5 },
    currentHp: s.recovering ? 0 : 35, isRecovering: s.recovering, lastHpRegenAt: new Date(epoch),
    recoveryCost: s.recovering ? 125 : null, characterXp: 0n, characterLevel: 1, attributePoints: 0,
    account: { isPremium: false, premiumExpiresAt: null } };
  function checkSkill(where) {
    assert.deepEqual(where, { playerId_skillType: { playerId, skillType: r.skillType } });
  }
  const writes = { bank: 0, skill: 0, player: 0, locks: [] };
  Object.assign(prisma, {
    $transaction: run => run(prisma),
    $queryRaw(query, id) {
      assert.match((query.strings ?? query).join('?'), /FOR UPDATE/);
      if (query.strings) {
        assert.equal(query.values[0], playerId);
        writes.locks.push(query.values[1]);
      } else assert.equal(id, playerId);
      return [];
    },
    guildMember: { findUnique: async () => null },
    playerEquipment: { findMany: async () => [] },
    zone: { findUnique: ({ where }) => f.zones.find(z => z.id === where.id) },
    craftingRecipe: { findUnique: ({ where }) => f.recipes.find(row => row.id === where.id) },
    playerRecipe: { findUnique({ where }) {
      assert.deepEqual(where, { playerId_recipeId: { playerId, recipeId: r.id } });
      return s.learned ? { recipeId: r.id } : null;
    } },
    turnBank: {
      findUnique: () => ({ ...bank }),
      updateMany({ where, data }) {
        assert.deepEqual(where, bank);
        writes.bank++;
        Object.assign(bank, data);
        return { count: 1 };
      },
    },
    player: {
      findUnique({ where }) {
        assert.deepEqual(where, { id: playerId });
        return { ...player };
      },
      update({ where, data }) {
        assert.equal(where.id, playerId);
        writes.player++;
        player.characterXp += data.characterXp.increment;
        player.characterLevel = data.characterLevel;
        player.attributePoints += data.attributePoints?.increment ?? 0;
      },
    },
    level(id, type) {
      assert.equal(id, playerId);
      assert.equal(type, r.skillType);
      return skill.level;
    },
    playerSkill: {
      findUnique({ where }) { checkSkill(where); return { ...skill }; },
      update({ where, data }) {
        checkSkill(where);
        writes.skill++;
        Object.assign(skill, data);
      },
    },
    item: {
      findMany({ where, orderBy }) {
        assert.equal(where.ownerId, playerId);
        if (!where.templateId) {
          assert.deepEqual(where, { ownerId: playerId, inStash: false, equipment: { none: {} } });
          return carried();
        }
        assert.deepEqual(where, { ownerId: playerId, templateId: where.templateId });
        const rows = [...items.values()].filter(row => row.templateId === where.templateId);
        if (orderBy) {
          assert.deepEqual(orderBy, [{ createdAt: 'asc' }, { id: 'asc' }]);
          rows.sort(byAge);
        }
        return rows;
      },
      findFirst({ where }) {
        assert.deepEqual(where, { ownerId: playerId, templateId: r.resultTemplateId, inStash: false });
        return carried().find(row => row.templateId === where.templateId);
      },
      update({ where, data }) {
        const row = items.get(where.id);
        assert.ok(row && Number.isSafeInteger(data.quantity) && data.quantity > 0);
        row.quantity = data.quantity;
        return row;
      },
      delete({ where }) { assert.ok(items.delete(where.id)); },
      create({ data }) {
        assert.deepEqual(data, { ownerId: playerId, templateId: r.resultTemplateId, quantity: s.quantity,
          rarity: 'common', currentDurability: null, maxDurability: null });
        assert.ok(!items.has('out'));
        return add('out', data.templateId, data.quantity, false, 0);
      },
    },
  });
  return { bank, skill, player, items, writes };
}

// Project real surviving rows, including any remaining carried prefix before
// the stash. Never infer survivors from demand or the proposed plan.
function balance(items, templateId) {
  const rows = [...items.values()].filter(row => row.templateId === templateId);
  const stash = rows.find(row => row.inStash);
  let carried = 0, older = 0;
  for (const row of rows) {
    if (row.inStash) continue;
    carried += row.quantity;
    if (stash && byAge(row, stash) < 0) older += row.quantity;
  }
  return [carried, stash?.quantity ?? 0, older];
}

function paid(r, s, draft, before, response) {
  const { items, writes, bank, skill, player } = draft;
  const { turns, crafted, xp, stateUpdates } = response;
  assert.ok(r.resultTemplate.stackable);
  assert.deepEqual(crafted, { recipeId: r.id, resultTemplateId: r.resultTemplateId,
    quantity: s.quantity, craftedItemIds: ['out'] });
  assert.deepEqual(response.craftedItemDetails, []);
  assert.deepEqual(writes, { bank: 1, skill: 1, player: 1, locks: r.materials.map(m => m.templateId) });
  assert.deepEqual([turns.previousTurns, turns.spent, turns.currentTurns, bank.currentTurns, bank.regenProgress],
    [s.turns, r.turnCost * s.quantity, s.turns - turns.spent, s.turns - turns.spent, 37]);
  assert.equal(xp.skillType, r.skillType);
  assert.equal(xp.xpGained, r.xpReward * s.quantity);
  assert.equal(xp.xpAfterEfficiency, xp.xpGained);
  assert.equal(skill.xp - before.skill.xp, BigInt(xp.xpGained));
  assert.deepEqual([Number(skill.xp), skill.dailyXpGained, skill.level],
    [xp.newTotalXp, xp.newDailyXpGained, xp.newLevel]);
  assert.deepEqual([Number(player.characterXp), player.characterLevel, player.attributePoints],
    [xp.characterXpAfter, xp.characterLevelAfter, xp.attributePointsAfter]);
  const removed = [], updated = [];
  for (const [id, row] of before.items) {
    if (!items.has(id)) removed.push(id);
    else if (items.get(id).quantity !== row.quantity) updated.push(id);
  }
  assert.deepEqual(stateUpdates.removed.sort(), removed.sort());
  assert.deepEqual(stateUpdates.updated.sort(), updated.sort());
  assert.deepEqual(stateUpdates.added, s.output ? [] : ['out']);
  assert.deepEqual(balance(items, r.resultTemplateId), [s.output + crafted.quantity, s.stashed, 0]);
  const left = r.materials.map((m, i) => {
    const row = balance(items, m.templateId);
    const [carried, stored] = s.rows[i];
    assert.equal(carried + stored - row[0] - row[1], m.quantity * s.quantity);
    return row;
  });
  while (left.length < 3) left.push(empty);
  // A local save would discard the whole draft after this original success.
  if (items.get('out').quantity > 1_000_000) return 'STOCK_LIMIT';
  return ['OK', turns.spent, xp.xpGained, crafted.quantity, ...left.flat()];
}

function metadata(id, r) {
  const parts = r.materials.map(m => [m.templateId, m.quantity]);
  while (parts.length < 3) parts.push(['-', 0]);
  return [id, r.skillType, r.requiredLevel, +r.isAdvanced, r.turnCost, r.xpReward,
    r.resultTemplate.stackable ? r.resultTemplateId : '-', ...parts.flat()];
}

function request(s) {
  return [s.zone, +s.recovering, +(s.free < 0), s.id, s.level, +s.learned, s.quantity,
    s.output, Math.max(0, s.free), s.turns, ...s.rows.flat()].join(' ');
}

const planErrors = new Set(['INSUFFICIENT_ITEMS', 'INSUFFICIENT_TURNS', 'BACKPACK_FULL', 'STOCK_LIMIT', 'INVALID_STATE']);

function record(s, r, result, source) {
  const code = typeof result === 'string' ? result : 'OK';
  const fields = code === 'OK' ? result : [planErrors.has(code) ? 'PLAN' : 'GATE', code];
  if (fields[0] !== 'GATE') fields.push(...metadata(s.id, r));
  return { input: request(s), expected: fields.join('\t'), code, source };
}

async function observe(f, s, wanted) {
  const r = f.recipes[s.id];
  const draft = fixture(f, s);
  const before = structuredClone(draft);
  const inventory = await f.getInventoryState(playerId);
  assert.equal(inventory.capacity - inventory.usedSlots, s.free);
  for (const [i,m] of (r?.materials ?? []).entries()) {
    assert.deepEqual(balance(before.items, m.templateId), s.rows[i]);
  }
  let result;
  try {
    const response = await f.craftItem({ player: { playerId }, body: {
      recipeId: r?.id ?? 'missing', quantity: s.quantity,
    } });
    result = paid(r, s, draft, before, response);
  } catch (err) {
    if (!(err instanceof f.AppError)) throw err;
    assert.deepEqual(structuredClone(draft), before, 'Refusal mutated the fixture: ' + err.code);
    assert.equal(err.status, err.code === 'RECIPE_NOT_UNLOCKED' ? 403 : err.code === 'NOT_FOUND' ? 404 : 400);
    result = err.code;
  }
  const source = result === 'INVALID_QUANTITY' ? 'schemaStub' :
    result === 'STOCK_LIMIT' ? 'saveLimit' : 'service';
  const row = record(s, r, result, source);
  assert.equal(row.code, wanted, row.input + ' got ' + row.code);
  return row;
}

function scenario(f, id, overrides) {
  const r = f.recipes[id];
  const { quantity = 1 } = overrides;
  const rows = (r?.materials ?? []).map(m => [m.quantity * quantity, 0, 0]);
  while (rows.length < 3) rows.push(empty);
  return { id, quantity, rows, output: 0, stashed: 0, free: 1, zone: 7,
    recovering: false, learned: r?.isAdvanced ?? false, level: r?.requiredLevel ?? 1,
    turns: Math.min(f.bankCap, (r?.turnCost ?? 0) * quantity), ...overrides };
}

async function cases(f) {
  const results = [];
  async function run(id, overrides, wanted = 'OK') {
    const s = scenario(f, id, overrides);
    results.push(await observe(f, s, wanted));
  }
  for (const [id, r] of f.recipes.entries()) {
    const gear = !r.resultTemplate.stackable;
    // All equipment calls stop before RNG, even when the recipe is learned.
    await run(id, { quantity: 2 }, gear ? 'BACKPACK_FULL' : 'OK');
    await run(id, { zone: 0, learned: false, level: r.requiredLevel - 1 }, 'INSUFFICIENT_LEVEL');
    await run(id, { zone: 0, learned: false, free: 0, turns: 0 },
      r.requiredLevel > 20 ? 'FORGE_LEVEL_TOO_LOW' : r.isAdvanced ? 'RECIPE_NOT_UNLOCKED' : 'BACKPACK_FULL');
    if (r.isAdvanced) await run(id, { learned: false }, 'RECIPE_NOT_UNLOCKED');
    for (const [i,m] of r.materials.entries()) {
      const { rows } = scenario(f, id, { quantity: 3 });
      rows[i] = [m.quantity * 3 - 1, 0, 0];
      await run(id, { quantity: 3, rows, free: 0, turns: 0 }, 'INSUFFICIENT_ITEMS');
    }
    if (gear) continue;
    await run(id, { turns: r.turnCost - 1 }, 'INSUFFICIENT_TURNS');
    await run(id, { free: 0, stashed: 8 }, 'BACKPACK_FULL');
    await run(id, { stashed: 8, zone: r.requiredLevel <= 20 ? 0 : 7 });
    const rows = r.materials.map(m => [m.quantity * 3, m.quantity * 2, 1]);
    while (rows.length < 3) rows.push(empty);
    await run(id, { quantity: 3, rows, output: 9, free: 0, turns: 1000 });
  }

  // Two crafts need four units. Stop within or exactly at each segment,
  // include a tie on createdAt, a stash-only supply and exact exhaustion.
  for (const [carried, stored, older] of [
    [7,3,6], [7,3,4], [7,3,2], [7,2,2], [7,1,2], [7,3,0], [0,4,0],
    [2,2,2], [2,2,0], [4,3,4], [0,6,0], [1_000_000,1_000_000,1],
  ]) {
    await run(0, { quantity: 2, rows: [[carried, stored, older], empty, empty], tie: older === 2 });
  }
  await run(0, { quantity: 2, rows: [empty, empty, empty] }, 'INSUFFICIENT_ITEMS');
  await run(0, { quantity: 2, output: 999998 });
  await run(0, { quantity: 2, output: 999999 }, 'STOCK_LIMIT');
  await run(0, { output: 1000000 }, 'STOCK_LIMIT');
  await run(0, { output: 1000000, turns: 0 }, 'INSUFFICIENT_TURNS');
  await run(0, { quantity: 99999 }, 'INSUFFICIENT_TURNS');
  await run(0, { quantity: Math.floor(f.bankCap / f.recipes[0].turnCost) });
  for (const quantity of [0, 100000, 0xffffffff]) {
    await run(196, { quantity, zone: 1, recovering: true, free: -1 }, 'INVALID_QUANTITY');
  }
  await run(196, { zone: 1, recovering: true }, 'IS_RECOVERING');
  await run(196, { zone: 1, recovering: true, free: -1 }, 'IS_RECOVERING');
  await run(196, { zone: 1, free: -1 }, 'OVER_ENCUMBERED');
  await run(0, { output: 1, free: -1 }, 'OVER_ENCUMBERED');
  await run(196, { zone: 1 }, 'NO_CRAFTING_FACILITY');
  await run(196, {}, 'NOT_FOUND');
  await run(0xffffffff, {}, 'NOT_FOUND');
  for (const [zone,z] of f.zones.entries()) {
    results.push({ input: 'station ' + zone, expected: String(z.maxCraftingLevel ?? 100),
      code: 'STATION', source: 'seed' });
    if (z.maxCraftingLevel === 0) await run(0, { zone }, 'NO_CRAFTING_FACILITY');
  }

  // These states have no valid Prisma representation in this fixture.
  for (const overrides of [
    { rows: [[2,1,3], empty, empty] }, { rows: [[2,0,1], empty, empty] },
    { rows: [[1000001,0,0], empty, empty] }, { rows: [[0,1000001,0], empty, empty] },
    { rows: [[2,0,0], empty, [1,0,0]] }, { output: 1000001 },
  ]) {
    results.push(record(scenario(f, 0, overrides), f.recipes[0], 'INVALID_STATE', 'localState'));
  }
  const valid = request(scenario(f, 0, {}));
  const change = (index, value) => valid.split(' ').with(index, value).join(' ');
  for (const input of ['', 'station', 'station 0 x', '0 0', valid + ' 1', change(1, '2'),
    change(0, '4294967296'), change(9, '18446744073709551616'), ...['-1','1.5','x'].map(q => change(6, q))]) {
    results.push({ input, expected: 'ERR\tINVALID_REQUEST', code: 'INVALID_REQUEST', source: 'wire' });
  }
  return results;
}

export async function produce(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const f = await load(game);
  const Clock = Date;
  try {
    globalThis.Date = class extends Clock {
      constructor(...args) { super(...(args.length ? args : [epoch])); }
      static now() { return epoch; }
    };
    return await cases(f);
  } finally {
    globalThis.Date = Clock;
  }
}
