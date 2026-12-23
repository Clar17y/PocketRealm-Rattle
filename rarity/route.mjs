// Invoke the pinned request handlers in a serial fixture. Middleware, request
// validation, spending and storage are simulated. No server or database.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, errors, pinned, shared, stub } from '../inventory/pinned.mjs';
import { rarity, tiers } from './game.mjs';

const game = fileURLToPath(new URL('../game/', import.meta.url));
const player = ['packages/shared/src/types/player.types.ts',
  'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'];
const url = path => JSON.stringify(new URL(path, import.meta.url).href);
const engine = stub(`import { rarity, craft } from ${url('./game.mjs')};
  export const { getNextRarity, getForgeUpgradeCost, getForgeRerollCost, calculateForgeUpgradeSuccessChance,
    calculateCraftingTurnDiscount, rollBonusStatsForRarity } = rarity;
  export const { getEligibleBonusStats, rollBonusStat } = craft;`);
const types = stub(`export * from ${url('../game/' + shared[0])}; export * from ${url('../game/' + player[0])};`);
const mock = stub(`
  export const state = {};
  export const Router = () => ({ use() {}, post(path, fn) { this[path] = fn; } });
  export const asyncHandler = fn => fn;
  export const requireActiveSeason = () => {};
  export const createEndpointLimiter = () => {};
  export const checkActivityLockout = () => {};
  export const assertNotRecovering = () => {};
  export const getOwnedItem = async () => state.item;
  export const getEquipmentStats = async () => ({ luck: state.luck });
  export const getPlayerProgressionState = async () => ({ attributes: { luck: 0 } });
  export const getBuffValue = async () => state.buff / 100;
  export const hasActiveBuff = async () => Boolean(state.protection);
  export const consumeBuffStandalone = async (_, key) => state.consumed.push(key);
  export const consumeBuff = () => { throw Error('Unexpected buff path'); };
  export const getSkillLevel = async () => state.skill;
  export const spendWithTaxTx = async (tx, id, price) => tx.spend(id, price);
  export const taxInfoFromResult = () => null;
  export const trackAchievements = () => {};
  export const createActivityLog = async entry => { state.log = entry; return { id: 'log' }; };
  export const fetchInventoryMeta = async () => ({ inventoryUsedSlots: 1 });
  export const fetchBuffDTOs = async () => [];
  export const buildInventoryStateUpdates = x => x;
  export const toInventoryItemDTO = x => x;
  const chain = () => z;
  export const z = { array: chain, number: chain, string: chain, int: chain, positive: chain,
    min: chain, max: chain, default: chain, uuid: chain, object: chain, parse: x => x };
`);
const aliases = {
  '@pocketrealm/database': database, '@pocketrealm/game-engine': engine, '@pocketrealm/shared': types,
  '../../middleware/errorHandler': errors, '../../services/crafting/helpers': 'helpers', zod: mock, express: mock,
};
for (const path of ['services/activityLogService', 'services/attributesService', 'services/buffService',
  'utils/asyncHandler', 'services/equipmentService', 'services/guildTaxService', 'utils/routeHelpers.js',
  'services/stateUpdateHelpers', 'services/combatStatsService.js', 'services/expeditionLockoutService',
  'middleware/rateLimiter', 'middleware/seasonGuard']) aliases['../../' + path] = mock;
const source = pinned(game, {
  shared, player,
  route: ['apps/api/src/routes/crafting/forge.ts',
    'dcc74d14757020e10de184faa6aab47ab7ef2e60f70198d4ef5d363d41f92b7b'],
  helpers: ['apps/api/src/services/crafting/helpers.ts',
    '5c97614082087491ea8d793b76fe4d3251c7e165d7142de89d7e35b1ab9726fc'],
}, aliases);
const { forgeRouter } = await import(source.urls.route);
const { prisma } = await import(database);
const { state } = await import(mock);
source.close();

const template = { itemType: 'weapon', slot: 'main_hand', baseStats: { attack: 42 } };
const playerId = 'player';
function buffCode(name) {
  if (name === null) return 0;
  if (name === 'forge_luck') return 1;
  if (name === 'forge_protection') return 2;
  throw Error('Unknown buff');
}
prisma.player = { findUnique: async () => ({ currentZoneId: 'zone' }) };
prisma.zone = { findUnique: async () => ({ name: 'zone', maxCraftingLevel: 100 }) };
prisma.craftingRecipe = {
  findFirst: async () => state.missing ? null : {
    id: 'recipe', skillType: 'weaponsmithing', requiredLevel: state.need, isAdvanced: !state.standard,
  },
};
prisma.playerRecipe = { findUnique: async () => state.known ? { recipeId: 'recipe' } : null };
prisma.playerEquipment = { findFirst: async () => null };
prisma.item = {
  findUnique: async () => ({ ...state.item, id: 'sacrifice', ownerId: playerId, quantity: 1 }),
  async update({ where, data }) {
    assert.equal(where.id, 'target');
    assert.ok(state.paid);
    if (state.failWrite) throw Error('fixture write failed');
    state.write = data;
  },
  async delete({ where }) {
    assert.equal(where.id, 'target');
    assert.ok(state.paid);
    state.deleted = true;
  },
};
prisma.$transaction = async body => {
  assert.ok(!state.paid);
  const result = await body({
    async spend(id, price) {
      assert.equal(id, playerId);
      assert.equal(state.price, null);
      state.price = price;
      return { turnSpend: { spent: price }, taxResult: null };
    },
    item: {
      async deleteMany({ where }) {
        assert.deepEqual(where, { id: 'sacrifice', ownerId: playerId, quantity: 1 });
        assert.notEqual(state.price, null);
        return { count: state.lost ? 0 : 1 };
      },
    },
  });
  state.paid = true;
  return result;
};

export async function invoke(row, options = {}) {
  const [k, luck, skill, need, known, buff, protection, draw] = row;
  Object.assign(state, { luck, skill, need, known, buff, protection,
    item: { id: 'target', templateId: 'sword', rarity: tiers[k], template, bonusStats: null },
    standard: false, missing: false, lost: false, failWrite: false, ...options,
    paid: false, price: null, write: null, deleted: false, log: null, consumed: [], draws: 0 });
  const original = Math.random;
  let response, error;
  try {
    Math.random = () => state.draws++ === 0 ? draw : 0.25;
    await forgeRouter[options.reroll ? '/reroll' : '/upgrade']({
      player: { playerId }, body: { itemId: 'target', sacrificialItemId: 'sacrifice' },
    }, { json: value => { response = value; } });
  } catch (e) {
    const expected = ['MAX_RARITY', 'MIN_RARITY_REQUIRED', 'FORGE_SACRIFICE_UNAVAILABLE'];
    if (!expected.includes(e.code) && e.message !== 'fixture write failed') throw e;
    error = e.code ?? e.message;
  } finally {
    Math.random = original;
  }
  return { response, error, paid: state.paid, price: state.price, write: state.write,
    deleted: state.deleted, log: state.log, consumed: state.consumed, draws: state.draws };
}

export async function upgrade(row) {
  const k = row[0], name = tiers[k];
  const event = await invoke(row);
  const slots = rarity.getBonusSlotCount(name);
  const reroll = rarity.getForgeRerollCost(name) ?? 0;
  if (k === 4) {
    assert.equal(event.error, 'MAX_RARITY');
    assert.ok(!event.paid && !event.write && !event.deleted && !event.draws && !event.consumed.length);
    return [slots, 5, 0, reroll, 0, 0, 0, 0, k, 0, 0, 0, 0];
  }
  assert.equal(event.error, undefined);
  const { forge, stateUpdates } = event.response;
  assert.ok(event.paid);
  assert.equal(forge.roll, row[7]);
  assert.equal(forge.fromRarity, name);
  assert.equal(event.log.result.buffUsed, forge.buffUsed);
  assert.equal(event.log.turnsSpent, event.price);
  assert.equal(event.deleted, forge.destroyed);
  assert.equal(Number(forge.success) + Number(forge.protected) + Number(forge.destroyed), 1);
  assert.equal(event.consumed.length, new Set(event.consumed).size);
  assert.equal(Boolean(event.write), forge.success);
  assert.deepEqual(stateUpdates.removed, event.deleted ? ['sacrifice', 'target'] : ['sacrifice']);
  const status = forge.success ? 1 : forge.protected ? 2 : 3;
  const after = event.deleted ? 5 : tiers.indexOf(event.write?.rarity ?? name);
  const consumed = event.consumed.reduce((n, key) => n | buffCode(key), 0);
  return [slots, tiers.indexOf(forge.toRarity), rarity.getForgeUpgradeCost(name), reroll, event.price,
    forge.successChance, forge.adjustedChance, status, after, Number(event.paid), event.draws,
    consumed, buffCode(forge.buffUsed)];
}
