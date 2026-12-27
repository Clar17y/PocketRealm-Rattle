// Offline direct encounters against the pinned startZoneCombat route. The
// draft spans all its transactions. HTTP, revisions, the PR4 representation
// and atomic rollback (including RNG and local stack caps) belong to the port.
import assert from 'node:assert/strict';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { database, errors, pinned, revision, shared, stub } from '../../inventory/pinned.mjs';
import { fight } from './wild-reference.mjs';

const { keys, definitions } = await import('../../prefixes/game.mjs');
const { converter, runTemplateCombat } = await import('../../measure/combat.mjs');
const game = new URL('../../game/', import.meta.url);
const files = {
  shared,
  types: ['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  actions: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  drops: ['packages/database/prisma/seed-data/drops.ts',
    '127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  flee: ['packages/game-engine/src/hp/fleeMechanics.ts',
    'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
  regen: ['packages/game-engine/src/combat/persistedMobRegen.ts',
    'c45b11713c034da669ac821795842b528e560460e8794a5f67be5e6936d8e4e5'],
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
  random: ['apps/api/src/utils/random.ts',
    '7f8f1de28a54d0096b1761ba2507317290ac258f7341a02f53f1eb9895523aa8'],
  premium: ['apps/api/src/services/premiumEntitlement.ts',
    'cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79'],
  bank: ['apps/api/src/services/turnBankService.ts',
    'e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6'],
  tax: ['apps/api/src/services/guildTaxService.ts',
    '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  health: ['apps/api/src/services/hpService.ts',
    '0513b3f0226005bf61a483c06ff5e70466e30ef206dd6088a82b36415b158dba'],
  resources: ['apps/api/src/services/resourceService.ts',
    '7f7d06baf772af2b8023ba190b62fcc7b6a0cfc17093c68ae79ef88678d784a9'],
  inventory: ['apps/api/src/services/inventoryService.ts',
    '7a09808ed5a605cd0eb27b6505e9ee1bf9d7eb2c98f920e04c1423eec9535f65'],
  grant: ['apps/api/src/services/xpService.ts',
    '75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'],
  persist: ['apps/api/src/services/persistedMobService.ts',
    '145e38c54809731d460f6cb648c869d96417e5ab01c168cac6bd0cbe50207143'],
  loot: ['apps/api/src/services/lootService.ts',
    '2f275539177e3a125522a502e75afd1193dbcaa9d685c07564c26aec0c83f21f'],
  stats: ['apps/api/src/services/combatStatsService.ts',
    '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
  orchestration: ['apps/api/src/services/combatOrchestrationService.ts',
    '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  start: ['apps/api/src/services/combat/startRouteService.ts',
    'f7766d986bd3009efb4686202aae79fea056c8214fa697b7a05ba15be968a10b'],
  discovery: ['apps/api/src/services/zoneDiscoveryService.ts',
    'c1fb75867414f667f08e8ef608358e07156895ffa1525d289e494d1f79d7cdb5'],
  sale: ['apps/api/src/services/sellService.ts',
    '98dfaf76d705f0e6ee1a15a9aa20032494fff4ecab5e0c352547b64114968d5e'],
};

const exportsFrom = (...names) => names.map(name =>
  'export * from ' + JSON.stringify(new URL(files[name][0], game).href) + ';').join('\n');

// Bypass UUID validation for synthetic typed requests. No equipment, guild,
// active effects, unlocked actions, potions, quest or external side effects.
const local = stub(`
  import { prisma } from '${database}';
  const chain = () => z;
  export const z = {number: chain, int: chain, min: chain, max: chain, default: chain};
  z.coerce = z;
  export const startSchema = {parse: value => value};
  export const routeJson = x => x, mapTemplateCombatLog = x => x;
  export const logger = {info() {}};
  export const cachedQuery = (key, fetch) => fetch();
  export const storePendingLoot = (...args) => prisma.pending(...args);
  export const normalizePlayerAttributes = a => a;
  export const getPlayerProgressionState = id => prisma.player.findUnique({where: {id}});
  export const getEquipmentStats = () => ({attack:0, rangedPower:0, magicPower:0, accuracy:0,
    armor:0, magicDefence:0, health:0, dodge:0, critChance:0, critDamage:0});
  export const getActiveTemplate = () => prisma.defaultTemplate();
  export const getSkillPoints = () => ({unlockedActions: []});
  export const templateHasPotionActions = () => false;
  export const deductConsumedPotions = () => ({partiallyConsumedIds: [], fullyConsumedIds: []});
  export const getPlayerGuildId = () => null;
  export const getPlayerGuildModifiers = () => ({xpBoost:0, combatDamage:0, defenseBoost:0});
  export const getCombatBuffs = () => ({damageBoost:0, defenceBoost:0, durabilityShield:0});
  export const consumeBuffIfActive = () => 0;
  export const computeZoneModifiers = () => ({mobDamageMultiplier:1, mobHpMultiplier:1});
  export const getExplorationPercent = () => ({percent:0, turnsExplored:0, turnsToExplore:1});
  export const createActivityLog = () => ({id:'log'});
  const empty = async () => [];
  export {empty as checkActivityLockout, empty as applyCombatBuffs, empty as trackProgress,
    empty as invalidateZoneIdCache, empty as incrementStats, empty as checkAchievements,
    empty as broadcastRareLootActivity, empty as degradeEquippedDurability,
    empty as buildStateUpdates, empty as fetchItemDTOs, empty as fetchMaterialTotals,
    empty as getActiveEventsForZone, empty as getActiveWorldWideEvents};
  const none = () => [];
  export {none as buildCombatBuffBadges, none as computeEventSummaries};
  const excluded = () => {throw Error('Unexpected direct encounter dependency');};
  export {excluded as calculateTreasuryCap, excluded as addGuildXp, excluded as consumeCombatBuffs,
    excluded as emitAchievementNotifications, excluded as buildPotionPool,
    excluded as filterEventModifiers, excluded as getCachedMobTemplatesByZone, excluded as pickWeighted};
`);
const aliases = {
  '@pocketrealm/database': database,
  '@pocketrealm/shared': stub(exportsFrom('shared', 'types') + `
    export const SkillType = undefined, SkillXpResult = undefined;`),
  '@pocketrealm/shared/constants/combatActionDefinitions': 'actions',
  '@pocketrealm/game-engine': stub(exportsFrom('hp', 'stamina', 'mana', 'turns', 'xp',
    'capacity', 'price', 'flee', 'regen') + `
    import { prisma } from '${database}';
    import { damage } from '${new URL('../../measure/combat.mjs', import.meta.url).href}';
    export { applyMobPrefix, rollMobPrefix, applyMobEventModifiers }
      from '${new URL('../../prefixes/game.mjs', import.meta.url).href}';
    export const buildPlayerCombatStats = damage.buildPlayerCombatStats;
    export const mobToTemplateCombatant = mob => prisma.convert(mob);
    export const runTemplateCombat = (...args) => prisma.combat(...args);
    const excluded = () => {throw Error('Unexpected equipment or random encounter');};
    export {excluded as rollBonusStatsForRarity, excluded as rollDropRarity,
      excluded as filterAndWeightMobsByTier, excluded as selectTierWithBleedthrough};`),
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids': 'ids', './gameConstants': 'shared', zod: local, './helpers': local,
  '../../logger': local, '../../utils/routeServiceResponse': local,
  '../middleware/errorHandler': errors, '../middleware/errorHandler.js': errors,
  '../../middleware/errorHandler': errors, '../utils/random': 'random',
  // Retain skillPointsGained, omitted by the presentation serializer.
  '../../utils/routeHelpers.js': stub(exportsFrom('routes') + 'export const serializeXpGrant = g => g;'),
  '../utils/routeHelpers.js': 'routes',
  '../services/hpService.js': 'health', '../services/inventoryService.js': 'inventory',
  '../services/zoneDiscoveryService.js': 'discovery', '../services/statsService.js': local,
  '../services/achievementService.js': local, './premiumEntitlement': 'premium',
  './guildTaxService': 'tax', './xpService': 'grant', './inventoryService': 'inventory',
  './combatStatsService': 'stats', '../../services/combatOrchestrationService': 'orchestration',
  '../../services/persistedMobService': 'persist', '../../services/stateUpdateHelpers.js': local,
};
for (const [name, key] of Object.entries({
  turnBankService: 'bank', resourceService: 'resources', lootService: 'loot',
})) {
  aliases['./' + name] = aliases['../../services/' + name] = key;
}
for (const name of ['guildService', 'guildUpgradeService', 'attributesService', 'equipmentService',
  'cacheService', 'pendingLootService', 'zoneService', 'progressService', 'combatTemplateService',
  'skillPointService', 'potionService', 'combatLogMapper', 'buffService']) aliases['./' + name] = local;
for (const name of ['activityLogService', 'chatActivityService', 'durabilityService', 'worldEventService',
  'potionService', 'zoneExplorationService', 'statsService', 'combatLogMapper', 'buffService',
  'expeditionLockoutService', 'staticDataCacheService']) aliases['../../services/' + name] = local;

const { urls, close } = pinned(fileURLToPath(game), files, aliases);
const { prisma } = await import(database);
const { AppError } = await import(errors);
const { IDS } = await import(urls.ids);
const { getAllMobTemplates } = await import(urls.mobs);
const { getAllItemTemplates } = await import(urls.items);
const { getAllDropTables } = await import(urls.drops);
const { SKILL_POINT_CONSTANTS } = await import(urls.shared);
const { levelFromXp, characterLevelFromXp, xpForLevel } = await import(urls.xp);
const { rollAndGrantLootWithCapacity } = await import(urls.loot);
const { startZoneCombat } = await import(urls.start);
const { recover } = await import(urls.health);
const { spendPlayerTurns, refundPlayerTurns } = await import(urls.bank);
const { assertInTown, assertInZone, assertCanAct, handleCombatDefeat } = await import(urls.routes);
const { preparePlayerForCombat, processCombatVictoryRewards, splitAndGrantXp } = await import(urls.orchestration);
const { persistMobHp } = await import(urls.persist);
const { setAllResources } = await import(urls.resources);
const { getHasActivePremiumEntitlement } = await import(urls.premium);
const { sellItem } = await import(urls.sale);
close();

const epoch = Date.parse('2028-03-01T00:00:00.123Z');
const playerId = 'fixture';
const zoneId = IDS.zones.forestEdge;
const zones = [{id:'town', name:'Millbrook', zoneType:'town'},
  {id:zoneId, name:'Forest Edge', zoneType:'wild'}];
const mobs = getAllMobTemplates().filter(m => m.zoneId === zoneId && !m.isExpeditionMob);
const templates = getAllItemTemplates();
const drops = getAllDropTables();
const byName = name => templates.find(t => t.name === name);
const stacks = {
  stock: ['Copper Ore', 'Oak Log', 'Forest Sage', 'Rough Ruby', 'Tree Resin', 'Raw Amber'].map(byName),
  goods: ['Copper Ingot', 'Oak Plank', 'Minor Health Potion', 'Minor Stamina Potion',
    'Cut Ruby', 'Cut Resin', 'Cut Amber'].map(byName),
  extra: ['Rat Tail', 'Rat Pelt', 'Spider Silk', 'Boar Hide', 'Boar Tusk'].map(byName),
};
assert.equal(mobs.length, 11);
assert.equal(keys.length, 11);
const next = seed => (Math.imul(seed, 1664525) + 1013904223) >>> 0;

function inventory(s) {
  // One common stack per template. Queries return detached rows because the
  // loot service also increments quantities in its private stack map.
  const slots = new Map();
  for (const [key, list] of Object.entries(stacks)) {
    list.forEach((template, i) => slots.set(template.id, {template, counts:s[key], i}));
  }
  function item(id) {
    const {template, counts, i} = slots.get(id);
    return counts[i] ? {id, template, templateId:id, ownerId:playerId, quantity:counts[i],
      inStash:false, equipment:[], isSoulbound:false, rarity:'common',
      currentDurability:null, maxDurability:null} : null;
  }
  function set(id, quantity) {
    const {counts, i} = slots.get(id);
    assert.ok(Number.isSafeInteger(quantity) && quantity >= 0);
    counts[i] = quantity;
    return item(id);
  }
  return {
    itemTemplate: {findMany: ({where}) => where.id.in.map(id => slots.get(id).template)},
    dropTable: {findMany: ({where}) => drops.filter(d => d.mobTemplateId === where.mobTemplateId)
      .map(d => ({...d, itemTemplate:slots.get(d.itemTemplateId).template}))},
    item: {
      findUnique: ({where}) => item(where.id),
      findMany({where}) {
        assert.equal(where.ownerId, playerId);
        return (where.templateId?.in ?? [...slots.keys()]).map(item).filter(Boolean);
      },
      create({data}) {
        assert.equal(data.ownerId, playerId);
        assert.equal(item(data.templateId), null);
        return set(data.templateId, data.quantity);
      },
      update({where, data}) {
        const old = item(where.id);
        return set(where.id, typeof data.quantity === 'number' ? data.quantity
          : old.quantity + data.quantity.increment);
      },
      delete: ({where}) => set(where.id, 0),
    },
  };
}

// The native inventory comparison supplies the free-slot snapshot. The
// original service still chooses drops, rolls quantities and writes each row.
export async function limitedLoot(mob, seed, stock, free) {
  const counts = {stock:stock.slice(0,6), goods:stock.slice(6,13), extra:stock.slice(13)};
  let waiting = [];
  const pending = (id, items) => {
    assert.equal(id, playerId);
    waiting = items;
    return 'pending';
  };
  Object.assign(prisma, inventory(counts), {pending});
  const original = Math.random;
  try {
    Math.random = () => (seed = next(seed)) / 2**32;
    const r = await rollAndGrantLootWithCapacity(playerId, mobs[mob].id, mobs[mob].level, 1, free);
    assert.deepEqual(waiting, r.overflow);
    const templates = Object.values(stacks).flat();
    const overflow = waiting.map(item => {
      const slot = templates.findIndex(t => t.id === item.templateId);
      assert.ok(slot >= 0 && item.rarity === 'common');
      return [slot+1, item.quantity];
    });
    return {seed, stock:[...counts.stock, ...counts.goods, ...counts.extra], overflow};
  } finally {
    Math.random = original;
    delete prisma.pending;
  }
}

function encounters(s, trace) {
  const index = id => mobs.findIndex(m => m.id === id);
  const record = id => s.records[index(id)];
  function clear({where}) {
    const row = record(where.id ?? where.mobTemplateId);
    row.hp = row.maximum = row.damaged_at = 0;
  }
  function persist({where, data}) {
    const row = record(where?.id ?? data.mobTemplateId);
    row.hp = data.currentHp;
    row.maximum = data.maxHp;
    row.damaged_at = +(data.damagedAt ?? new Date());
  }
  // The route records totals plus non-null prefix rows. PR4 stores a bit
  // and a counter even for the null prefix, with totals implicit in their sum.
  function bestiary({create, update}) {
    const row = record(create.mobTemplateId);
    const prefix = keys.indexOf(create.prefix ?? null);
    const bit = 1 << prefix;
    row.kills[prefix] += row.mask & bit ? update.kills?.increment ?? 0 : create.kills;
    row.mask |= bit;
  }
  return {
    mobTemplate: {findUnique: ({where}) => mobs.find(m => m.id === where.id)},
    mobFamilyMember: {findFirst: () => null},
    persistedMob: {
      findFirst({where}) {
        const id = where.mobTemplateId;
        assert.deepEqual(where, {playerId, zoneId, mobTemplateId:id});
        const row = record(id);
        return row.hp ? {...where, id, currentHp:row.hp, maxHp:row.maximum,
          damagedAt:new Date(row.damaged_at)} : null;
      },
      create:persist, update:persist, delete:clear, deleteMany:clear,
    },
    playerBestiary: {upsert(args) { if (!trace.prefix) bestiary(args); }},
    playerBestiaryPrefix: {upsert:bestiary},
    defaultTemplate: () => [{id:'default', sortOrder:0, actionId:SKILL_POINT_CONSTANTS.DEFAULT_ACTION_ID}],
    convert(mob) {
      trace.prefix = keys.indexOf(mob.mobPrefix);
      trace.enemy = mob.currentHp ?? 0;
      trace.maximum = mob.hp;
      trace.xp = mob.xpReward;
      return converter.mobToTemplateCombatant(mob);
    },
    combat(a, b, options) {
      // Capture exactly what the route sent to the engine. Replay those inputs
      // separately with the flat probe before accepting them as a saved log.
      const args = [index(b.id), trace.prefix, a.stats.hp, a.stamina, a.mana,
        a.perActionScaling.skillLevels.melee, trace.enemy, s.seed];
      const before = trace.draws;
      const result = runTemplateCombat(a, b, options);
      lastRounds = result.totalRounds;
      const words = fight(...args);
      assert.deepEqual(words.slice(0, 10), [
        {victory:1, defeat:2, draw:3}[result.outcome], result.totalRounds, trace.draws - before, s.seed,
        result.combatantAHpRemaining, Math.floor(result.combatantAStaminaRemaining),
        Math.floor(result.combatantAManaRemaining), result.combatantBHpRemaining, trace.maximum, trace.xp,
      ]);
      assert.deepEqual(result.potionsConsumed, []);
      trace.afterCombat = trace.draws;
      s.last = [epoch, ...args, s.gold];
      return result;
    },
  };
}

function fixture(s, trace) {
  const bank = () => ({playerId, currentTurns:s.turns, regenProgress:s.carry, lastRegenAt:new Date(s.turn_at)});
  const zone = ({where}) => zones.find(z => z.id === where.id);
  function player({where}) {
    assert.equal(where.id, playerId);
    return {
      id:playerId, homeTownId:zones[0].id, currentZoneId:zones[s.zone].id,
      lastTravelledFromZoneId:zones[s.previous]?.id ?? null, gold:s.gold,
      attributes:{strength:0, dexterity:0, intelligence:0, vitality:5, evasion:0},
      currentHp:s.hp, lastHpRegenAt:new Date(s.hp_at), isRecovering:!!s.recovery,
      recoveryCost:s.recovery || null, currentStamina:s.stamina, lastStaminaRegenAt:new Date(s.stamina_at),
      currentMana:s.mana, lastManaRegenAt:new Date(s.mana_at),
      characterXp:BigInt(s.character_xp), characterLevel:characterLevelFromXp(s.character_xp),
      attributePoints:s.attributes, account:{isPremium:!!s.champion_until,
        premiumExpiresAt:s.champion_until ? new Date(s.champion_until) : null},
    };
  }
  function update({where, data}) {
    const old = player({where});
    for (const key of Object.keys(where)) assert.deepEqual(where[key], old[key]);
    if (data.currentHp !== undefined) {
      s.hp = data.currentHp;
      s.hp_at = +data.lastHpRegenAt;
    }
    if (data.currentStamina !== undefined) {
      s.stamina = data.currentStamina;
      s.stamina_at = +data.lastStaminaRegenAt;
      s.mana = data.currentMana;
      s.mana_at = +data.lastManaRegenAt;
    }
    if (data.isRecovering !== undefined) s.recovery = data.recoveryCost ?? 0;
    if (data.currentZoneId) {
      s.zone = zones.findIndex(z => z.id === data.currentZoneId);
      s.previous = data.lastTravelledFromZoneId === null ? 2
        : zones.findIndex(z => z.id === data.lastTravelledFromZoneId);
    }
    if (data.gold) s.gold += data.gold.increment ?? -data.gold.decrement;
    if (data.characterXp) s.character_xp += Number(data.characterXp.increment);
    if (data.attributePoints) s.attributes += data.attributePoints.increment;
    return {gold:s.gold, count:1};
  }
  const skill = () => ({skillType:'melee', level:levelFromXp(s.melee.xp), xp:BigInt(s.melee.xp),
    dailyXpGained:s.melee.window, lastXpResetAt:new Date(s.melee.reset_at)});
  Object.assign(prisma, inventory(s), encounters(s, trace), {
    $transaction: callback => callback(prisma),
    $queryRaw(strings, id) {
      assert.match(strings.join('?'), /FOR UPDATE/);
      assert.equal(id, playerId);
      return [];
    },
    playerEquipment: {findMany: () => [], findUnique: () => null},
    zone: {findUnique:zone, findUniqueOrThrow:zone},
    player: {findUnique:player, findUniqueOrThrow:player, update, updateMany:update},
    turnBank: {
      findUnique:bank,
      updateMany({where, data}) {
        assert.deepEqual(where, bank());
        trace.charges++;
        s.turns = data.currentTurns;
        s.carry = data.regenProgress;
        s.turn_at = +data.lastRegenAt;
        return {count:1};
      },
    },
    playerSkill: {
      findMany: () => [skill()], // other combat skills default to level one
      findUnique({where}) {
        assert.deepEqual(where.playerId_skillType, {playerId, skillType:'melee'});
        return skill();
      },
      update({where, data}) {
        assert.deepEqual(where.playerId_skillType, {playerId, skillType:'melee'});
        s.melee.xp = Number(data.xp);
        s.melee.window = data.dailyXpGained;
        if (data.lastXpResetAt) s.melee.reset_at = +data.lastXpResetAt;
      },
    },
  });
}

async function encounter(s, mob, trace) {
  const {combat, rewards, turns, pendingLootSessionId} = await startZoneCombat({
    player:{playerId, username:'Player'}, body:{zoneId, mobTemplateId:mobs[mob]?.id ?? 'invalid'},
  });
  assert.equal(turns.spent, 50);
  assert.equal(turns.previousTurns - turns.spent, s.turns);
  assert.equal(pendingLootSessionId, null);
  assert.equal(s.last[1], mob);
  const victory = combat.outcome === 'victory';
  assert.equal(rewards.skillXpGrants.length, Number(victory));
  const [grant] = rewards.skillXpGrants;
  if (grant) {
    assert.equal(grant.skillType, 'melee');
    assert.equal(grant.newTotalXp, s.melee.xp);
    assert.equal(grant.characterXpAfter, s.character_xp);
    // The skill write omits points. Preserve the unspent award on the local row.
    s.melee.points += grant.skillPointsGained;
  }
  s.last.push(grant?.boostedXpAfterEfficiency ?? 0, grant?.characterXpGain ?? 0);
  // One chance per seeded row and one quantity per hit, including singletons.
  const rows = drops.filter(d => d.mobTemplateId === mobs[mob].id);
  assert.equal(trace.draws - trace.afterCombat, victory
    ? rows.length + rewards.loot.length : Number(combat.outcome === 'defeat'));
  return {outcome:combat.outcome, flee:combat.fleeResult?.outcome ?? null,
    loot:rewards.loot.map(d => d.itemName), xp:rewards.xp};
}

const skill = (xp = 0, window = 0, age = 0) =>
  ({xp, window, reset_at:epoch - age, points:levelFromXp(xp) - 1});
function field(seed) {
  return {
    seed, rev:37, turns:500, carry:51, turn_at:epoch - 2999, champion_until:0,
    hp:125, hp_at:epoch - 27, stamina:18, stamina_at:epoch - 28, mana:5, mana_at:epoch - 29,
    recovery:0, bout:[epoch - 500, 0, 6, 11, 14],
    zone:1, previous:0, discovered_at:epoch - 60000, gold:119, character_xp:72, attributes:0,
    nodes:[0, 1, 2].map(() => ({remaining:64, decayed:0})),
    skills:[1, 2, 3].map(i => skill(80, 80, i * 60000)), stock:[7, 6, 12, 6, 6, 6],
  };
}

function open(s) {
  s.goods ??= stacks.goods.map(() => 0);
  s.work ??= [skill(), skill()];
  s.melee ??= skill();
  s.extra ??= stacks.extra.map(() => 0);
  s.records ??= mobs.map(() => ({hp:0, maximum:0, damaged_at:0, mask:0, kills:keys.map(() => 0)}));
}

const hunt = (mob, code = null) => ['fight', {mob}, code];
const retry = mob => hunt(mob, 'STALE_FORM');
const games = [], rounds = [];
let lastRounds = 0;

async function withDraft(stored, [action, fields, expected], run) {
  const form = {rev:stored.rev - Number(expected === 'STALE_FORM'), ...fields};
  const s = structuredClone(stored);
  open(s);
  const trace = {draws:0, charges:0};
  fixture(s, trace);
  const original = Math.random;
  Math.random = () => {
    trace.draws++;
    s.seed = next(s.seed);
    return s.seed / 2**32;
  };
  try {
    if (form.rev !== stored.rev) throw new AppError(409, 'Stale', 'STALE_FORM');
    const result = await run(s, trace, form);
    if ([...s.extra, ...s.stock, ...s.goods].some(n => n > 1000000)) throw new AppError(400, 'Stack overflow', 'STOCK_LIMIT');
    s.rev++;
    return {action, form, code:null, status:200, result, stored:s};
  } catch (err) {
    if (!(err instanceof AppError)) throw err;
    if (err.code !== 'STOCK_LIMIT') assert.equal(trace.charges, 0);
    else assert.ok(trace.charges > 0);
    // Local HTTP maps WRONG_ZONE (403 in the API) to 400. Discard the draft
    // even if the route already rolled combat or removed a healed enemy.
    return {action, form, code:err.code, status:err.code === 'WRONG_ZONE' ? 400 : err.status, stored};
  } finally {
    Math.random = original;
  }
}

async function submit(stored, request) {
  const [action] = request;
  return withDraft(stored, request, async (s, trace, form) => {
    let result;
    if (action === 'fight') {
      result = await encounter(s, form.mob, trace);
    } else if (action === 'recover') {
      const {turnsSpent} = await recover(playerId);
      assert.equal(turnsSpent, 125);
    } else if (action === 'travel') {
      // Project just the known, discovered town departure after respawn.
      // No breadcrumb, guild, exploration, ambush or new node discovery.
      assert.deepEqual([s.zone, s.previous, s.recovery, form.destination], [0, 2, 0, 1]);
      await spendPlayerTurns(playerId, 50);
      s.previous = s.zone;
      s.zone = form.destination;
    } else {
      assert.equal(action, 'sell-loot');
      await assertInTown(playerId);
      const {newGold} = await sellItem(playerId, stacks.extra[form.item].id, form.quantity);
      assert.equal(newGold, s.gold);
    }
    assert.equal(trace.charges, Number(action !== 'sell-loot'));
    return result;
  });
}

async function observe(group, initial, requests) {
  const steps = [];
  let stored = initial;
  for (const request of requests) {
    const step = await submit(stored, request);
    assert.equal(step.code, request[2], group + ' ' + step.action + ' ' + step.code);
    steps.push(step);
    if (step.result) rounds.push(lastRounds);
    stored = step.stored;
  }
  games.push({group, initial, steps});
  return steps;
}

// Invert one LCG advance so cases straddle the exact representable edges of
// each prefix interval. Selection itself always comes from rollMobPrefix.
const previous = seed => Math.imul(seed - 1013904223, 4276115653) >>> 0;
const edges = [0, 100];
for (const {weight} of definitions) edges.push(edges.at(-1) + weight);
const boundary = i => Math.ceil(edges[i] * 2**32 / edges.at(-1));

// Pick reproducible fixtures by original service outcome only. No native
// observations enter selection. Fail explicitly if a required case is absent.
async function select(initial, mob, match, seedAt = i => Math.imul(i + 1, 0x9e3779b1) >>> 0) {
  for (let i = 0; i < 1024; ++i) {
    const candidate = {...initial, seed:seedAt(i)};
    const step = await submit(candidate, hunt(mob));
    assert.equal(step.code, null);
    if (match(step)) return candidate;
  }
  throw Error('No fixture for mob ' + mob + ' and ' + match);
}

async function scenarios() {
  const opening = await select(field(0), 0, step => step.result.outcome === 'victory' && !step.stored.last[2]);
  const [first] = await observe('open-from-field', opening,
    [hunt(0), retry(0), hunt(11, 'INVALID_MOB'), hunt(0)]);
  const workshop = {...field(0xffffffff), goods:[3, 0, 4, 1, 0, 1, 2],
    work:[skill(85, 40, 60000), skill(44, 25, 80000)]};
  await observe('open-from-workshop', workshop, [hunt(11, 'INVALID_MOB'), hunt(1), retry(1)]);

  // Seeded PR4 snapshots retain a real previous replay. Progress, stocks,
  // clocks and injuries are synthetic setup, independent of that replay.
  function veteran(seed, xp = xpForLevel(100)) {
    const s = structuredClone(first.stored);
    s.seed = seed;
    s.hp = 125;
    s.stamina = 0;
    s.mana = 0;
    s.hp_at = epoch - 10001;
    s.stamina_at = epoch - 12003;
    s.mana_at = epoch - 11002;
    s.melee = skill(xp, 0, 60000);
    s.character_xp = 72 + Math.floor(xp * 0.3);
    s.attributes = characterLevelFromXp(s.character_xp) - 1;
    return s;
  }
  for (const mob of mobs.keys()) {
    for (const prefix of keys.keys()) {
      const seed = previous(mob % 2 ? boundary(prefix + 1) - 1 : boundary(prefix));
      const i = mob * keys.length + prefix;
      const initial = i % 3 === 0 ? field(seed) : veteran(seed, xpForLevel(i % 3 === 1 ? 9 : 100));
      const [step] = await observe('pair-' + mob + '-' + prefix, initial, [hunt(mob), retry(mob)]);
      assert.equal(step.stored.last[2], prefix);
    }
  }

  const exact = {...field(0), turns:50, turn_at:epoch};
  const [paid] = await observe('exact', exact, [hunt(1), retry(1), hunt(1, 'INSUFFICIENT_TURNS')]);
  assert.equal(paid.stored.turns, 0);
  await observe('short', {...exact, turns:49}, [hunt(0, 'INSUFFICIENT_TURNS')]);
  await observe('in-town', {...exact, zone:0, previous:1}, [hunt(0, 'WRONG_ZONE')]);
  await observe('recovering', {...exact, hp:0, recovery:125}, [hunt(0, 'IS_RECOVERING')]);
  for (const until of [epoch, epoch + 1]) {
    const bank = {...exact, turns:48, turn_at:epoch - 1000, carry:90, champion_until:until};
    await observe('premium-' + until, bank, [hunt(1, until === epoch ? 'INSUFFICIENT_TURNS' : null)]);
  }

  // Simultaneous level gains and a second fight using the new melee level.
  const near = veteran(opening.seed, xpForLevel(2) - 1);
  near.stamina = opening.stamina;
  near.stamina_at = opening.stamina_at;
  near.character_xp = xpForLevel(2) - 1;
  near.attributes = 0;
  const [level, after] = await observe('levels', near, [hunt(0), hunt(1)]);
  assert.equal(level.stored.attributes, 1);
  assert.equal(level.stored.melee.points, 1);
  assert.equal(after.stored.last[6], 2);
  const period = 43200000;
  for (const [window, age] of [[3500, period - 1], [7000, period - 1], [7000, period]]) {
    const s = veteran(0);
    s.melee = skill(s.melee.xp, window, age);
    const [step, again] = await observe('window-' + window + '-' + age, s, [hunt(0), hunt(0)]);
    assert.equal(step.result.outcome, 'victory');
    const expected = age === period ? 6 : window === 7000 ? 0 : 5;
    assert.equal(step.stored.last[10], expected);
    assert.equal(again.stored.melee.reset_at, age === period ? epoch : epoch - age);
  }

  // A real loss followed by a second submission with the advanced stream.
  for (const flee of ['wounded_escape', 'clean_escape', 'knockout']) {
    const mob = 10;
    const start = await select({...field(0), hp:9}, mob, ({result, stored}) =>
      result.flee === flee && stored.records[mob].hp && next(next(stored.seed)) / 2**32 <= 0.3);
    const recovery = flee === 'knockout' ? [
      ['recover', {}, null], hunt(mob, 'WRONG_ZONE'),
      ['travel', {destination:1}, null],
    ] : [];
    const steps = await observe(flee, start, [hunt(mob), retry(mob), ...recovery, hunt(mob)]);
    assert.equal(steps.at(-1).stored.last[7], steps[0].stored.records[mob].hp);
    if (flee === 'knockout') {
      assert.equal(steps.at(-1).stored.discovered_at, start.discovered_at);
      assert.equal(steps.at(-1).stored.turns, steps[0].stored.turns - 125 - 50 - 50);
      const town = structuredClone(steps[2].stored);
      town.extra = [2, 3, 4, 5, 6];
      await observe('sales', town, town.extra.map((n, item) =>
        ['sell-loot', {item, quantity:item % 2 ? n : 1}, null]));
    }
  }

  function injured(mob, hp, maximum, age, seed) {
    const s = veteran(seed);
    Object.assign(s.records[mob], {hp, maximum, damaged_at:epoch - age, mask:1 << 4});
    return s;
  }
  // Immediately below and above 0.3, then one millisecond before and
  // exactly at the low-HP regeneration tick. An untouched injury survives
  // a kill of a different individual of the same species.
  const cutoff = Math.floor(0.3 * 2**32);
  const returning = previous(previous(cutoff));
  for (const [age, hp, seed, override, retained] of [
    [59999, 4, returning, 4, 0],
    [60000, 4, returning, 5, 0],
    [60000, 4, previous(previous(cutoff + 1)), 0, 4],
    [60000, 15, returning, 0, 0],
  ]) {
    const s = injured(1, hp, 16, age, seed);
    const [step] = await observe('regen-' + age + '-' + hp + '-' + seed, s, [hunt(1)]);
    assert.equal(step.result.outcome, 'victory');
    assert.equal(step.stored.last[7], override);
    assert.equal(step.stored.last[8], hp === 15 ? next(seed) : next(next(seed)));
    assert.equal(step.stored.records[1].hp, retained);
  }
  const short = injured(1, 15, 16, 60000, returning);
  short.turns = 49;
  await observe('healed-but-unpaid', short, [hunt(1, 'INSUFFICIENT_TURNS')]);
  const other = injured(1, 4, 16, 60000, returning);
  const [different] = await observe('separate-injuries', other, [hunt(0), hunt(1)]);
  assert.deepEqual(different.stored.records[1], other.records[1]);
  assert.equal(different.stored.last[8], next(returning));

  // Above the new maximum, another defeat removes the previous injury.
  const fragile = injured(10, 98, 100, 0, 0);
  Object.assign(fragile, {hp:1, hp_at:epoch, melee:structuredClone(first.stored.melee)});
  const oversized = await select(fragile, 10, ({stored, result}) =>
    stored.last[7] === 98 && stored.last[2] === 0 && result.outcome === 'defeat');
  const [loss] = await observe('override-above-new-max', oversized, [hunt(10)]);
  assert.equal(loss.stored.records[10].hp, 0);

  // Synthetic high-HP spectral mouse. Effective resource reads differ
  // from stored values and the draw must leave all six old fields intact.
  const long = injured(1, 99, 100, 0, 0);
  Object.assign(long, {hp:121, melee:structuredClone(first.stored.melee), stamina_at:epoch - 1100});
  const draw = await select(long, 1, ({result}) => result.outcome === 'draw',
    i => previous(boundary(10) + i));
  const [held] = await observe('draw', draw, [hunt(1), retry(1), hunt(0)]);
  for (const key of ['hp', 'hp_at', 'stamina', 'stamina_at', 'mana', 'mana_at', 'melee']) {
    assert.deepEqual(held.stored[key], draw[key]);
  }
  assert.equal(held.stored.records[1].hp, 99);

  for (const [mob, name] of [[0, 'Rat Tail'], [3, 'Minor Health Potion'], [7, 'Forest Sage'],
    [8, 'Oak Log'], [10, 'Copper Ore'], [3, 'Rough Ruby'], [7, 'Raw Amber'], [10, 'Tree Resin']]) {
    const s = await select(veteran(0), mob, step => step.result.loot.includes(name));
    await observe('bonus-' + name, s, [hunt(mob), hunt(mob)]);
    // The local storage limit is checked after the original service runs.
    // Reject the entire proposal, even when the last drop filled the stack.
    const full = structuredClone(s);
    const [group, items] = Object.entries(stacks).find(([, list]) => list.includes(byName(name)));
    full[group][items.indexOf(byName(name))] = 1000000;
    await observe('overflow-' + name, full, [hunt(mob, 'STOCK_LIMIT'), hunt(mob, 'STOCK_LIMIT')]);
  }
}

async function fixedClock(run) {
  const Clock = Date;
  try {
    globalThis.Date = class extends Clock {
      constructor(...args) { super(...(args.length ? args : [epoch])); }
      static now() { return epoch; }
    };
    return await run();
  } finally {
    globalThis.Date = Clock;
  }
}

// Shared in-memory player and original game services. Importing this module
// must not run the direct encounter transcript or change the caller's clock.
export { AppError, epoch, playerId, zoneId, mobs, prisma, field, skill, xpForLevel,
  characterLevelFromXp, withDraft, fixedClock, submit, assertInZone, assertCanAct,
  spendPlayerTurns, refundPlayerTurns, getHasActivePremiumEntitlement, preparePlayerForCombat,
  processCombatVictoryRewards, splitAndGrantXp, handleCombatDefeat, persistMobHp, setAllResources };

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  await fixedClock(scenarios);
  const steps = games.flatMap(g => g.steps);
  const summary = {games:games.length, submissions:steps.length, accepted:{}, refused:{}, outcomes:{}};
  for (const {action, code, result} of steps) {
    const counts = code ? summary.refused : summary.accepted;
    const name = code ?? action;
    counts[name] = (counts[name] ?? 0) + 1;
    if (result) {
      const outcome = result.flee ?? result.outcome;
      summary.outcomes[outcome] = (summary.outcomes[outcome] ?? 0) + 1;
    }
  }
  console.log(JSON.stringify({revision, epoch, summary, games}));
  // A line of its own keeps the recorded digest of the first one.
  console.log(JSON.stringify(rounds));
}
