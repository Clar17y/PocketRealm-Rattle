// Offline service observations for one synthetic player at a time. No app,
// real database, Zod validation, concurrent writers or live discoveries.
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
  turns: ['packages/game-engine/src/turns/turnCalculator.ts',
    'd2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a'],
  xp: ['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  gem: ['packages/game-engine/src/gathering/gatheringCrit.ts',
    '754b6fdcb91442dd733065526d816925a3f8b936821bad4af826ba40dee470d7'],
  event: ['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  price: ['packages/game-engine/src/inventory/sellPrice.ts',
    '8c03310bb677e95d9f5da342d141928b78b41d6e63d0b8f41b0b88097efc3ccf'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  bank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  tax: ['apps/api/src/services/guildTaxService.ts',
    '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  world: ['apps/api/src/services/worldEventService.ts',
    '6deeaf7bda9bf3432534243ebcad8691840002b090bd81f24f8be73ee4c24097'],
  details: ['apps/api/src/services/gatheringResult.ts',
    'adf042e569ba22cde61fa261c09362834b3433480065d36eebc39365b5f4f2b3'],
  gathering: ['apps/api/src/services/gatheringRouteService.ts',
    'ae6d3b595659f734318fc3d4af3b4bb275a18afa32261fa58bab176c1e95383a'],
  grant: ['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
  sale: ['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
  travel: ['apps/api/src/services/zoneRoutesService.ts',
    '4c90675d010c408836f0ce16d66592079cfff798f5e05d0f5e48a2f751335369'],
};

// Same pinned loader and module shims as services.mjs and events/service.mjs.
// Keep combat and other unused dependencies fail-closed.
const exportsFrom = (...keys) => keys.map(key =>
  'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';').join('\n');
const local = stub(`
  import {prisma} from '${database}';
  const chain = () => z;
  export const z = { string: chain, uuid: chain, optional: chain, trim: chain, toLowerCase: chain,
    regex: chain, max: chain, refine: chain, number: chain, int: chain, positive: chain,
    object: chain, parse: x => x };
  export const paginationSchema = {};
  export const routeJson = x => x;
  export const serializeXpGrant = x => x;
  export const createActivityLog = async () => ({id: 'log'});
  export const addStackableItemTx = (tx, ...args) => tx.add(...args);
  export const getSkillLevel = (id, skill) => prisma.level(id, skill);
  export const getPlayerGuildModifiers = async () => ({gatheringYield: 0, xpBoost: 0, travelCostReduction: 0});
  export const getBuffValue = async () => 0;
  export const consumeBuffIfActive = async () => 0;
  export const getEquipmentStats = async () => ({luck: 0});
  export const getHpState = () => prisma.hp();
  export const assertNotRecovering = () => prisma.healthy();
  export const getInventoryState = async () => ({availableSlots: 6 - prisma.used()});
  export const fetchInventoryMeta = async () => ({inventoryUsedSlots: prisma.used()});
  export const buildStateUpdates = async () => ({});
  export const logger = {}, roundTimerRegistry = {};
  const empty = async () => [];
  export {empty as fetchItemDTOs, empty as fetchSkillDTOs, empty as fetchCharacterProgression,
    empty as fetchResourceState, empty as fetchMaterialTotals, empty as trackProgress,
    empty as checkActivityLockout, empty as trackAchievements, empty as assertNotOverEncumbered,
    empty as discoverZonesFromTown, empty as invalidateZoneIdCache, empty as mergeLootIntoStateUpdates};
  const excluded = () => {throw Error('Unexpected dependency');};
  export {excluded as buildPagination, excluded as consumeBuffStandalone, excluded as calculateTreasuryCap,
    excluded as withHeaders, excluded as enterRecoveringState, excluded as setHp, excluded as storePendingLoot,
    excluded as toMobTemplate, excluded as calculateFleeWithGold, excluded as buildPveCombatOptions,
    excluded as preparePlayerForCombat, excluded as buildPlayerTemplateCombatant, excluded as applyGuildCombatModifiers,
    excluded as processCombatVictoryRewards, excluded as buildCombatLogResult, excluded as pickWeighted,
    excluded as degradeEquippedDurability, excluded as resolveExplorationDurabilityMultiplier,
    excluded as deductConsumedPotions, excluded as ensureStarterDiscoveries, excluded as getDiscoveredZoneIds,
    excluded as respawnToHomeTown, excluded as setAllResources, excluded as mapTemplateCombatLog,
    excluded as calculateExplorationPercent, excluded as getExplorationPercent, excluded as getCachedZones,
    excluded as getCachedZoneConnections, excluded as getCachedMobTemplatesByZone,
    excluded as buildTrackableMobFamiliesByZone, excluded as buildProspectableResourceNodesByZone,
    excluded as applyEncounterRoleModifiers};
`);
const aliases = {
  '@pocketrealm/database': database,
  '@pocketrealm/shared': stub(exportsFrom('shared', 'types') + `
    export const SkillType = undefined, SkillXpResult = undefined;
    export function formatEncounterMobDisplayName(){ throw Error('Unexpected encounter'); }`),
  '@pocketrealm/game-engine': stub(exportsFrom('turns', 'xp', 'gem', 'event', 'price') + `
    const excluded = () => {throw Error('Unexpected combat');};
    export {excluded as buildPlayerCombatStats, excluded as applyMobPrefix, excluded as rollMobPrefix,
      excluded as rollNormalExplorationMobRole, excluded as simulateTravelAmbushes,
      excluded as mobToTemplateCombatant, excluded as filterAndWeightMobsByTier, excluded as runTemplateCombat};`),
  '../middleware/errorHandler': errors, zod: local, '../logger': local, './roundTimerRegistry': local,
  './gatheringResult': 'details', './guildService': local, './encounterSiteMobRoleService': local,
  './turnBankService': 'bank', './premiumEntitlement': 'premium', './guildUpgradeService': local,
  './buffService': local, '../services/turnBankService': 'bank', '../services/guildTaxService': 'tax',
  '../services/premiumEntitlement': 'premium', '../services/worldEventService': 'world',
  '../services/xpService': 'grant', '../utils/routeHelpers.js': local, '../utils/routeServiceResponse': local,
  '../utils/pickWeighted.js': local,
};
for (const name of ['activityLogService', 'inventoryService', 'combatStatsService.js', 'equipmentService.js',
  'stateUpdateHelpers.js', 'guildUpgradeService', 'buffService', 'progressService', 'expeditionLockoutService',
  'hpService', 'pendingLootService', 'combatOrchestrationService', 'durabilityService', 'potionService',
  'zoneDiscoveryService', 'resourceService', 'combatLogMapper', 'zoneExplorationService', 'stateUpdateHelpers',
  'staticDataCacheService', 'explorationTrackingService', 'resourceProspectingService', 'zoneService']) {
  aliases['../services/' + name] = local;
}
const source = pinned(game, files, aliases);
const { mineResourceNode } = await import(source.urls.gathering);
const { travelToZone } = await import(source.urls.travel);
const { sellItem } = await import(source.urls.sale);
const { levelFromXp, characterLevelFromXp } = await import(source.urls.xp);
const { prisma } = await import(database);
const { AppError } = await import(errors);
source.close();

const epoch = Date.parse('2028-03-01T00:00:00.123Z');
const playerId = 'fixture';
const player = { playerId };
// packages/database/prisma/seed.ts and seed-data/{resources,items}.ts.
// Synthetic names replace UUIDs. Save slots are materials first, then gems.
const zones = [
  { id: 'town', name: 'Millbrook', zoneType: 'town', travelCost: 0 },
  { id: 'forest', name: 'Forest Edge', zoneType: 'wild', travelCost: 50 },
];
const skills = ['mining', 'woodcutting', 'foraging'];
const items = ['Copper Ore', 'Oak Log', 'Forest Sage', 'Rough Ruby', 'Tree Resin', 'Raw Amber'];
const templates = items.map(name => ({ id: name, name, sellPrice: 1 }));
const nodes = skills.map((skillRequired, i) => ({
  id: skills[i], resourceType: items[i], skillRequired, levelRequired: 1, baseYield: 1,
  maxCapacity: 80, zoneId: zones[1].id, zone: zones[1],
}));
const zoneIndex = id => zones.findIndex(zone => zone.id === id);
function slot(name) {
  const index = items.indexOf(name);
  assert.ok(index >= 0, name);
  return index;
}

// Each submission gets a private draft. Observe the service's separate
// transactions in order, then project them into one local save on success.
function fixture(s) {
  const bank = () => ({ playerId, currentTurns: s.turns, regenProgress: s.carry, lastRegenAt: new Date(s.turn_at) });
  function readPlayer({ where }) {
    assert.deepEqual(where, { id: playerId });
    return {
      currentZoneId: zones[s.zone].id, lastTravelledFromZoneId: zones[s.previous].id,
      homeTownId: zones[0].id, characterXp: BigInt(s.character_xp),
      characterLevel: characterLevelFromXp(s.character_xp), attributePoints: s.attributes,
      account: { isPremium: !!s.champion_until, premiumExpiresAt: new Date(s.champion_until) },
    };
  }
  function skillRow({ playerId_skillType: key }) {
    assert.equal(key.playerId, playerId);
    const row = s.skills[skills.indexOf(key.skillType)];
    assert.ok(row);
    return row;
  }
  function nodeRow(id) {
    const i = skills.indexOf(id);
    const row = s.nodes[i];
    // A stored zero represents a deleted node. Decay is calculated after lookup.
    if (!row || !s.discovered_at || !row.remaining) return null;
    return { id, playerId, resourceNode: nodes[i], discoveredAt: new Date(s.discovered_at),
      remainingCapacity: row.remaining, decayedCapacity: row.decayed };
  }
  function writeNode({ where, data }) {
    const { id, remainingCapacity, decayedCapacity } = nodeRow(where.id);
    assert.deepEqual(where, { id, playerId, remainingCapacity, decayedCapacity });
    const row = s.nodes[skills.indexOf(id)];
    row.remaining = data?.remainingCapacity ?? 0;
    if (data) row.decayed = data.decayedCapacity;
    return { count: 1 };
  }
  Object.assign(prisma, {
    $transaction: callback => callback(prisma),
    $queryRaw(strings, id) {
      assert.match(strings.join('?'), /FOR UPDATE/);
      assert.equal(id, playerId);
      return [{ id }];
    },
    guildMember: { findUnique: async () => null },
    worldEvent: { findMany: async () => [] },
    playerZoneDiscovery: { findUnique: () => ({}) },
    zoneConnection: { findUnique: () => ({}) },
    zone: { findUniqueOrThrow: ({ where }) => zones[zoneIndex(where.id)], findMany: () => [] },
    hp: () => ({ isRecovering: !!s.recovery, currentHp: s.hp }),
    healthy() {
      if (s.recovery) throw new AppError(400, 'Recovering', 'IS_RECOVERING');
      return prisma.hp();
    },
    turnBank: {
      findUnique: bank,
      updateMany({ where, data }) {
        assert.deepEqual(where, bank());
        s.turns = data.currentTurns;
        s.carry = data.regenProgress;
        s.turn_at = +data.lastRegenAt;
        return { count: 1 };
      },
    },
    player: {
      findUnique: readPlayer, findUniqueOrThrow: readPlayer,
      update({ where, data }) {
        assert.equal(where.id, playerId);
        if (data.currentZoneId) s.zone = zoneIndex(data.currentZoneId);
        if (data.lastTravelledFromZoneId) s.previous = zoneIndex(data.lastTravelledFromZoneId);
        if (data.characterXp) s.character_xp += Number(data.characterXp.increment);
        if (data.attributePoints) s.attributes += data.attributePoints.increment;
        if (data.gold) s.gold += data.gold.increment;
        return { gold: s.gold };
      },
    },
    level(id, type) {
      assert.equal(id, playerId);
      return levelFromXp(s.skills[skills.indexOf(type)].xp);
    },
    playerSkill: {
      findUnique({ where }) {
        const row = skillRow(where);
        return { xp: BigInt(row.xp), level: levelFromXp(row.xp), dailyXpGained: row.window,
          lastXpResetAt: new Date(row.reset_at) };
      },
      update({ where, data }) {
        const row = skillRow(where);
        row.xp = Number(data.xp);
        row.window = data.dailyXpGained;
        if (data.lastXpResetAt) row.reset_at = +data.lastXpResetAt;
      },
    },
    playerResourceNode: {
      findUnique: ({ where }) => nodeRow(where.id), updateMany: writeNode,
      deleteMany(query) {
        // A weathered-away row is cleaned up before NODE_DEPLETED. The
        // refused local action deliberately drops that cleanup.
        if (!('remainingCapacity' in query.where)) return { count: 1 };
        return writeNode(query);
      },
    },
    used: () => s.stock.filter(Boolean).length,
    itemTemplate: {
      findMany: () => templates, findFirst: ({ where }) => templates[slot(where.name)],
    },
    add(id, name, quantity) {
      assert.equal(id, playerId);
      const i = slot(name);
      const created = !s.stock[i];
      s.stock[i] += quantity;
      return { itemId: name, created };
    },
    item: {
      findFirst({ where }) {
        assert.equal(where.ownerId, playerId);
        return s.stock[slot(where.templateId)] ? { id: where.templateId } : null;
      },
      findUnique({ where }) {
        const i = slot(where.id);
        return s.stock[i] ? { ownerId: playerId, equipment: [], inStash: false, isSoulbound: false,
          rarity: 'common', currentDurability: null, maxDurability: 0,
          template: templates[i], quantity: s.stock[i] } : null;
      },
      update({ where, data }) { s.stock[slot(where.id)] = data.quantity; },
      delete({ where }) { s.stock[slot(where.id)] = 0; },
    },
  });
}

function discover(s) {
  s.discovered_at = epoch;
  s.nodes = nodes.map(node => ({ remaining: node.maxCapacity, decayed: 0 }));
}

async function gather(s, { node: i, turns }) {
  const before = structuredClone(s);
  let draws = 0;
  const random = Math.random;
  let result;
  try {
    Math.random = () => {
      draws++;
      s.seed = (Math.imul(s.seed, 1664525) + 1013904223) >>> 0;
      return s.seed / 4294967296;
    };
    result = await mineResourceNode({ player, body: { playerNodeId: skills[i], turns } });
  } finally {
    Math.random = random;
  }
  const { results: r, xp, gemCrit, node, yieldBreakdown } = result;
  const gems = gemCrit?.gemsFound ?? 0;
  const row = s.nodes[i];
  assert.equal(draws, r.actions);
  assert.equal(yieldBreakdown.eventModifier, 1);
  assert.equal(node.remainingCapacity, row.remaining);
  assert.equal(node.resourceType, items[i]);
  assert.equal(s.stock[i] - before.stock[i], r.totalYield);
  assert.equal(s.stock[i + 3] - before.stock[i + 3], gems);
  if (gems) assert.equal(gemCrit.gemName, items[i + 3]);
  // The service deletes an exhausted node. With no event bonus the
  // unharvested loss is exactly the additional decay, including on delete.
  const old = before.nodes[i];
  const decay = old.decayed + old.remaining - r.totalYield - row.remaining;
  if (node.nodeDepleted) row.decayed = decay;
  assert.equal(row.decayed, decay);
  assert.equal(xp.skillType, skills[i]);
  assert.equal(xp.newTotalXp, s.skills[i].xp);
  assert.equal(xp.newDailyXpGained, s.skills[i].window);
  assert.equal(xp.characterXpAfter, s.character_xp);
  assert.equal(xp.attributePointsAfter, s.attributes);
  // The grant returns points to the caller separately from the skill write.
  s.skills[i].points += xp.skillPointsGained;
  return { spent: result.turns.spent, actions: r.actions, material: items[i], quantity: r.totalYield,
    clipped: r.capacityLimited, gems, level: levelFromXp(before.skills[i].xp),
    gained: xp.boostedXpAfterEfficiency, character: xp.characterXpGain };
}

async function apply(s, action, form) {
  fixture(s);
  if (action === 'travel') {
    const { travelCost, breadcrumbReturn } = await travelToZone({
      player, body: { zoneId: zones[form.destination].id },
    });
    assert.equal(s.zone, form.destination);
    if (s.zone === 1 && !s.discovered_at) discover(s);
    return { spent: travelCost, breadcrumb: breadcrumbReturn };
  }
  if (action === 'gather') return gather(s, form);
  assert.equal(action, 'sell');
  assert.equal(s.zone, 0);
  const { goldEarned, newGold } = await sellItem(playerId, items[form.item], form.quantity);
  assert.equal(newGold, s.gold);
  return { spent: 0, earned: goldEarned };
}

function start(overrides = {}) {
  const s = {
    rev: 7, turns: 3000, carry: 51, turn_at: epoch - 2999, champion_until: 0,
    hp: 35, hp_at: epoch - 27, stamina: 18, stamina_at: epoch - 28, mana: 5, mana_at: epoch - 29,
    recovery: 0, bout: [0, 0, 0, 0, 0],
    zone: 1, previous: 0, discovered_at: 0, seed: 12345, gold: 0, character_xp: 0, attributes: 0,
    nodes: nodes.map(() => ({ remaining: 0, decayed: 0 })),
    skills: skills.map(() => ({ xp: 0, window: 0, reset_at: epoch, points: 0 })),
    stock: items.map(() => 0), ...overrides,
  };
  if (s.zone || s.previous) discover(s);
  return s;
}

const games = [];
const travel = (destination, code = null) => ['travel', { destination }, code];
const mine = (node, turns, code = null) => ['gather', { node, turns }, code];
const sell = (item, quantity, code = null) => ['sell', { item, quantity }, code];
async function observe(group, initial, requests, format = 'PR2') {
  let stored = initial;
  const steps = [];
  for (const [action, form, expected] of requests) {
    const draft = structuredClone(stored);
    const rev = stored.rev - Number(expected === 'STALE_FORM');
    let outcome = null, code = null, status = 200;
    // Match the inventory route's assertInTown guard. Revisions and the
    // explicit refusal of signed storage overflow are local.
    // Zod is bypassed, so zero turns observes the service minimum guard.
    try {
      if (rev !== stored.rev) throw new AppError(409, 'Stale', 'STALE_FORM');
      if (action === 'sell' && stored.zone) throw new AppError(403, 'Town only', 'NOT_IN_TOWN');
      const result = await apply(draft, action, form);
      if (draft.gold > 2147483647) throw new AppError(400, 'Overflow', 'GOLD_LIMIT');
      outcome = result;
      draft.rev++;
      assert.equal(draft.turn_at, result.spent ? epoch : stored.turn_at);
      stored = draft;
    } catch (err) {
      if (!(err instanceof AppError)) throw err;
      ({ code, status } = err);
    }
    assert.equal(code, expected, group + ' ' + action + ': ' + code);
    steps.push({ action, form: { rev, ...form }, status, code, outcome, stored });
  }
  games.push({ group, format, initial, steps });
  return steps;
}

async function scenarios() {
  // A synthetic training log and nonzero revision must survive the PR1 upgrade.
  const journey = await observe('journey', start({ zone: 0, bout: [epoch - 500, 1, 2, 3, 42] }), [
    travel(0, 'ALREADY_IN_ZONE'), travel(1), mine(0, 480), mine(0, 480, 'STALE_FORM'),
    sell(0, 1, 'NOT_IN_TOWN'), travel(0), mine(0, 30, 'WRONG_ZONE'), travel(1),
    mine(0, 319), travel(0), sell(0, 28, 'INVALID_QUANTITY'), sell(0, 7), sell(0, 20), sell(3, 1),
  ], 'PR1');
  const moves = journey.filter(t => t.action === 'travel' && !t.code);
  assert.deepEqual(moves.map(t => t.outcome.spent), [50, 0, 0, 0]);
  assert.deepEqual(moves.map(t => t.outcome.breadcrumb), [false, true, true, true]);
  assert.deepEqual(journey.filter(t => t.outcome?.actions).map(t => t.outcome.level), [1, 2]);
  assert.equal(journey.at(-1).stored.gold, 28);

  await observe('short-departure', start({ zone: 0, turns: 49, turn_at: epoch }),
    [mine(0, 30, 'NOT_FOUND'), travel(1, 'INSUFFICIENT_TURNS')]);
  await observe('recovering', start({ hp: 0, recovery: 125 }),
    [travel(1, 'ALREADY_IN_ZONE'), travel(0, 'IS_RECOVERING'), mine(1, 30, 'IS_RECOVERING')]);
  await observe('free-with-empty-bank', start({ turns: 0, turn_at: epoch - 999 }),
    [travel(0), travel(1), mine(0, 30, 'INSUFFICIENT_TURNS')]);
  await observe('spend-limit', start({ turns: 59, turn_at: epoch }),
    [mine(2, 60, 'INSUFFICIENT_TURNS'), mine(2, 59), mine(2, 30, 'INSUFFICIENT_TURNS')]);
  await observe('accrued-exact', start({ turns: 29, carry: 99, turn_at: epoch - 1000 }), [mine(0, 30)]);
  await observe('shared-backpack', start(), [mine(2, 90), mine(1, 60), mine(0, 30), mine(2, 30)]);

  for (const i of nodes.keys()) {
    const steps = await observe('threshold-' + skills[i], start(), [
      mine(i, 0, 'INVALID_TURNS'), mine(i, 29, 'INVALID_TURNS'), mine(i, 30), mine(i, 59),
      mine(i, 95040), mine(i, 30, 'NOT_FOUND'), travel(0),
      sell(i, 0, 'INVALID_QUANTITY'), sell(i, 80), sell(i, 1, 'NOT_FOUND'), sell(i + 3, 2),
    ]);
    assert.equal(steps[2].outcome.gems, 1);
    assert.equal(steps[3].outcome.gems, 1);
    assert.equal(steps[4].stored.nodes[i].remaining, 0);
    assert.ok(steps[4].stored.attributes > 0);
  }
  // First draw is between 3% and 3.3%. Even though the grant raises the
  // skill to level two, the gem roll must still use the pre-grant level.
  for (const [tier, until] of Object.entries({ expired: epoch - 1, boundary: epoch, active: epoch + 1 })) {
    const s = start({ champion_until: until, seed: 2052, character_xp: 79 });
    s.skills[1].xp = 75;
    const [first, batch, last] = await observe(tier, s, [mine(1, 30), mine(1, 300), mine(1, 95040)]);
    assert.equal(first.outcome.gems, Number(tier === 'active'));
    assert.equal(first.stored.attributes, 1);
    assert.equal(batch.outcome.quantity, tier === 'active' ? 12 : 11);
    assert.equal(last.stored.nodes[1].remaining, 0);
  }
  const clipped = start({ champion_until: epoch + 1, turns: 30, turn_at: epoch });
  clipped.skills[2].xp = 10000;
  clipped.nodes[2].remaining = 1;
  const [final] = await observe('champion-clip', clipped, [mine(2, 95040)]);
  assert.ok(final.outcome.clipped);
  assert.equal(final.stored.turns, 0);

  const hour = 3600000;
  for (const age of [12 * hour - 1, 12 * hour, 12 * hour + 1]) {
    const s = start();
    Object.assign(s.skills[2], { xp: 10000, window: 10000, reset_at: epoch - age, points: 9 });
    const [first, second] = await observe('window-' + age, s, [mine(2, 300), mine(2, 30)]);
    assert.equal(first.outcome.gained, age < 12 * hour ? 0 : 50);
    assert.equal(second.stored.skills[2].reset_at, age < 12 * hour ? epoch - age : epoch);
  }
  for (const age of [20 * hour - 1, 20 * hour]) {
    const s = start();
    s.discovered_at = epoch - age;
    s.nodes[0] = { remaining: 70, decayed: 7 };
    s.skills[0] = { xp: 5000, window: 5000, points: 6, reset_at: epoch - hour };
    const [first, second, last] = await observe('weather-' + age, s,
      [mine(0, 300), mine(0, 30), mine(0, 95040)]);
    assert.equal(first.stored.nodes[0].decayed, age === 20 * hour ? 13 : 12);
    assert.equal(second.stored.nodes[0].decayed, first.stored.nodes[0].decayed);
    assert.equal(last.stored.nodes[0].remaining, 0);
  }
  const gone = start();
  gone.discovered_at = epoch - 124 * hour;
  await observe('weathered-away', gone, [mine(1, 30, 'NODE_DEPLETED'), travel(0), travel(1)]);
  const town = start({ zone: 0, previous: 1, gold: 2147483646 });
  town.stock[4] = 2;
  await observe('wallet', town, [sell(4, 2, 'GOLD_LIMIT'), sell(4, 1), sell(4, 1, 'GOLD_LIMIT')]);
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
