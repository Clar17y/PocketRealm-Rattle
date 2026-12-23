// Forest Edge, one independent operation per seed. No live services or combat.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, pinned, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {engine, constants, getScaledZoneExitChance} = await import('../../exploration/game.mjs');
const {getHighestUnlockedTier} = await import('../../spawns/game.mjs');
const {keys} = await import('../../prefixes/game.mjs');
const {sizes} = await import('../../roles/game.mjs');

const game = new URL('../../game/', import.meta.url);
const files = {
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  resources: ['packages/database/prisma/seed-data/resources.ts',
    'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
  encounter: ['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  progress: ['apps/api/src/services/zoneExplorationService.ts',
    '461154bd6c594c72c052b32a6696952edb5bd993ddbb04c41041f43657816972'],
  helpers: ['apps/api/src/services/exploration/helpers.ts',
    '22163aa2ebaf978671360fe6a4e2bcebd160e57ee07bdc2c5e9bfa8fe316c68e'],
  outcomes: ['apps/api/src/services/explorationOutcomeService.ts',
    'c3b6981a5c0f1b0245e5dbeeb05e109861ab603cfbe18703d8a9354f549f1be8'],
  ambush: ['apps/api/src/services/explorationOutcome/ambush.ts',
    '2d4cc429d6d94930240a7bb042130d0d500d98be8d8c8670434734c012cd1d00'],
};

// All selection occurs before the first await. Observe the original helper
// results synchronously for callers, then check the service's pending rows.
const local = stub(`
  export const capture = {};
  export function discoverZone(player, id) { capture.row.discovered = id; }
  export async function broadcastZoneDiscoveryActivity() {}
  export const filterEventModifiers = () => [];
  export const computeZoneModifiers = () => ({mobDamageMultiplier:1, mobHpMultiplier:1});
  export const toMobTemplate = mob => mob;
  export function applyTrackedFamilyWeightBias(items, tracked) {
    if (tracked) throw Error('Unexpected tracking');
    return items;
  }
  export function applyEncounterRoleModifiers(mob, role) {
    Object.assign(capture.row, {mob, role});
    throw capture.row; // Stop the ambush at the role service boundary.
  }
  const chain = () => z;
  export const z = {object:chain, number:chain, int:chain, string:chain, uuid:chain,
    optional:chain, min:chain, superRefine:chain};
  z.coerce = z;
  const excluded = () => { throw Error('Unexpected trail dependency'); };
  export {excluded as WORLD_EVENT_TEMPLATES, excluded as createBossEncounter,
    excluded as spawnWorldEvent, excluded as getCachedBossMobTemplates, excluded as getIo,
    excluded as emitSystemMessage, excluded as applyProspectingResourceWeightBias,
    excluded as buildTrackableMobFamiliesByZone, excluded as logger,
    excluded as applyCombatBuffs, excluded as buildCombatBuffBadges, excluded as consumeBuffChargesPerMob,
    excluded as broadcastRareLootActivity, excluded as buildCombatLogResult,
    excluded as buildPlayerTemplateCombatant, excluded as processCombatVictoryRewards,
    excluded as mapTemplateCombatLog, excluded as degradeEquippedDurability,
    excluded as resolveExplorationDurabilityMultiplier, excluded as enrichLootWithNames,
    excluded as setHp, excluded as enterRecoveringState, excluded as persistMobHp,
    excluded as respawnToHomeTown, excluded as buildPveCombatOptions, excluded as calculateFleeWithGold,
    excluded as serializeXpGrant, excluded as formatEncounterMobDisplayName,
    excluded as buildPlayerCombatStats, excluded as mobToTemplateCombatant, excluded as runTemplateCombat};
`);
const library = name => new URL('../../' + name + '/game.mjs', import.meta.url).href;
const aliases = {
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids': 'ids', '@pocketrealm/database': database,
  '@pocketrealm/shared': stub(`
    export * from '${new URL(files.encounter[0], game).href}';
    import {constants} from '${library('exploration')}';
    export const {WORLD_EVENT_CONSTANTS} = constants;
    export {resolveZoneTiers, getHighestUnlockedTier} from '${library('spawns')}';
    export {formatEncounterMobDisplayName} from ${JSON.stringify(local)};
  `),
  '@pocketrealm/game-engine': stub(`
    export {filterAndWeightMobsByTier, selectTierWithBleedthrough} from '${library('spawns')}';
    export {rollMobPrefix, applyMobPrefix, applyMobEventModifiers} from '${library('prefixes')}';
    import {layout, promotion} from '${library('roles')}';
    export const {generateRoomAssignments} = layout;
    export const {assignEncounterRolesToRooms, rollNormalExplorationMobRole} = promotion;
    export {buildPlayerCombatStats, mobToTemplateCombatant, runTemplateCombat} from ${JSON.stringify(local)};
  `),
  '../../utils/pickWeighted.js': library('spawns'),
  './explorationOutcome/ambush': 'ambush', '../exploration/helpers': 'helpers',
  './exploration/helpers': stub(`
    import * as helpers from '${new URL(files.helpers[0], game).href}';
    import {capture} from ${JSON.stringify(local)};
    export const {getSiteName, getNodeSizeName} = helpers;
    export const pickWeighted = (...args) => capture.row.picked = helpers.pickWeighted(...args);
    export const pickEncounterSize = (...args) => capture.row.size = helpers.pickEncounterSize(...args);
    export const buildEncounterSiteMobs = (...args) => capture.row.mobs = helpers.buildEncounterSiteMobs(...args);
    export const randomIntInclusive = (...args) => capture.row.number = helpers.randomIntInclusive(...args);
  `),
  zod: local, '../../utils/routeHelpers.js': local,
  '@pocketrealm/shared/constants/worldEventTemplates': local, '../socket': local,
  '../logger': local, '../../logger': local, '../../services/explorationTrackingService': local,
};
for (const name of ['chatActivity', 'zoneDiscovery', 'bossEncounter', 'worldEvent', 'staticDataCache',
  'systemMessage', 'explorationTracking', 'resourceProspecting', 'buff', 'combatOrchestration',
  'durability', 'loot', 'hp', 'persistedMob', 'encounterSiteMobRole']) {
  aliases['./' + name + 'Service'] = aliases['../' + name + 'Service'] = local;
}
aliases['../combatLogMapper'] = local;
const source = pinned(fileURLToPath(game), files, aliases);
const {IDS} = await import(source.urls.ids);
const {getAllMobTemplates} = await import(source.urls.mobs);
const {getAllMobFamilies, getAllMobFamilyMembers, getAllZoneMobFamilies} = await import(source.urls.families);
const {getAllResourceNodes} = await import(source.urls.resources);
const {calculateExplorationPercent} = await import(source.urls.progress);
const {capture} = await import(local);
const {processExplorationOutcomes} = await import(source.urls.outcomes);
source.close();

// Seed order is the wire order. Preserve the full family join, including
// other zones and expedition roles, so the game's eligibility checks run.
const zoneId = IDS.zones.forestEdge;
const here = row => row.zoneId === zoneId;
const allMobs = getAllMobTemplates();
const mobTemplates = allMobs.filter(m => here(m) && !m.isExpeditionMob);
const resourceNodes = getAllResourceNodes().filter(here);
const members = getAllMobFamilyMembers();
const mobToFamilyMap = new Map(members.map(m => [m.mobTemplateId, m.mobFamilyId]));
const families = getAllMobFamilies();
const zoneFamilies = getAllZoneMobFamilies().filter(here).map(row => ({
  ...row, mobFamily: {
    ...families.find(f => f.id === row.mobFamilyId),
    members: members.filter(m => m.mobFamilyId === row.mobFamilyId).map(m => ({
      ...m, mobTemplate: allMobs.find(t => t.id === m.mobTemplateId),
    })),
  },
}));
assert.equal(mobTemplates.length, 11);
assert.deepEqual(resourceNodes.map(n => n.resourceType), ['Copper Ore', 'Oak Log', 'Forest Sage']);
assert.deepEqual(zoneFamilies.map(f => f.mobFamily.name), ['Vermin', 'Spiders', 'Boars']);
// Forest Edge zone and outgoing connections from seed.ts (Millbrook known).
const zoneTiers = constants.ZONE_EXPLORATION_CONSTANTS.DEFAULT_TIERS;
const neighbors = [{id:IDS.zones.deepForest, name:'Deep Forest', bit:1},
  {id:IDS.zones.caveEntrance, name:'Cave Entrance', bit:2}];
const thresholdByToId = new Map([[IDS.zones.deepForest, 40], [IDS.zones.caveEntrance, 60]]);
function percent(progress) {
  assert.ok(Number.isInteger(progress) && progress >= 0 && progress <= 30000);
  return calculateExplorationPercent(progress, 30000);
}

function seeded(seed, run) {
  assert.equal(seed >>> 0, seed);
  const original = Math.random;
  let used = 0;
  try {
    Math.random = () => {
      used++;
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 2**32;
    };
    const result = run();
    return {result, seed, used};
  } finally {
    Math.random = original;
  }
}

const bits = {ambush:1, encounter_site:2, resource_node:4, hidden_cache:8, zone_exit:16, event_discovery:32};
export function tape(progress, exits, champion, turns, seed) {
  assert.ok([0,1,2,3].includes(exits) && [0,1].includes(champion));
  assert.ok(engine.validateExplorationTurns(turns).valid);
  const progressPercent = percent(progress);
  const rate = exits === 3 ? null : getScaledZoneExitChance(0.0001, progressPercent);
  const hiddenCacheChanceOverride = champion
    ? constants.EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE * constants.PREMIUM_CONSTANTS.BONUS_MULTIPLIER
    : null;
  const stream = seeded(seed, () => engine.simulateExploration(turns, rate, {hiddenCacheChanceOverride}));
  const masks = Array(turns).fill(0);
  let last = 0;
  for (const {turnOccurred:t, type} of stream.result) {
    assert.ok(t >= 1 && t >= last && t <= turns && bits[type] > masks[t-1]);
    masks[t-1] |= bits[type];
    last = t;
  }
  return [stream.seed, stream.used, ...masks];
}

const pending = new Set();
// Await at batch boundaries to surface service failures after selection.
export async function checkOutcomes() {
  await Promise.all(pending);
}

function outcome(type, seed, progress = 30000, selectedTier = 1, exits = 0) {
  const explorationProgress = {percent:percent(progress)};
  const unlocked = getHighestUnlockedTier(explorationProgress.percent, zoneTiers);
  assert.ok(Number.isInteger(selectedTier) && selectedTier >= 1 && selectedTier <= unlocked);
  const ctx = {
    zoneId, zoneTiers, explorationProgress, selectedTier, zoneFamilies, mobTemplates, mobToFamilyMap,
    resourceNodes, thresholdByToId, undiscoveredNeighbors:neighbors.filter(n => !(n.bit & exits)),
    spawnMods:{global:1, byFamily:new Map()}, trackingFamilyId:null, hpState:{currentHp:125},
    combatPrep:{resources:{stamina:103, mana:53}, potionPool:[]},
  };
  const row = {};
  const stream = seeded(seed, () => {
    capture.row = row;
    try {
      return processExplorationOutcomes(ctx, [{type, turnOccurred:1}]);
    } finally {
      delete capture.row;
    }
  });
  const check = stream.result.then(result => {
    assert.notEqual(type, 'ambush');
    if (type === 'encounter_site') {
      const [site] = result.pendingSites;
      assert.equal(site.mobFamilyId, row.picked.mobFamilyId);
      assert.equal(site.size, row.size);
      assert.equal(site.mobs, row.mobs);
    } else if (type === 'resource_node') {
      const [node] = result.pendingResources;
      assert.equal(node.resourceNodeId, row.picked.id);
      assert.equal(node.capacity, row.number);
    } else if (type === 'hidden_cache') {
      assert.equal(result.pendingCacheLoot[0].mobFamilyId, row.picked.mobFamilyId);
    } else {
      assert.equal(result.zoneExitDiscovered, !!row.discovered);
      assert.equal(result.events[0]?.details.discoveredZoneId, row.discovered);
    }
  }, error => {
    if (type !== 'ambush' || error !== row) throw error;
  });
  pending.add(check);
  check.then(() => pending.delete(check), () => {}); // Retain failures for checkOutcomes.
  if (type === 'ambush') assert.ok(row.mob.explorationTier <= unlocked);
  return {...row, seed:stream.seed, used:stream.used};
}

const mobCode = id => mobTemplates.findIndex(m => m.id === id);
const familyCode = row => zoneFamilies.findIndex(f => f.mobFamilyId === row.picked.mobFamilyId);
const roleCode = role => ['trash', 'elite'].indexOf(role);

export function ambush(progress, tier, seed) {
  const row = outcome('ambush', seed, progress, tier);
  assert.equal(row.used, 4);
  return [mobCode(row.mob.id), keys.indexOf(row.mob.mobPrefix), roleCode(row.role), row.seed];
}

export function node(seed) {
  const row = outcome('resource_node', seed);
  assert.equal(row.used, 2);
  return [resourceNodes.indexOf(row.picked), row.number, row.seed];
}

export function exit(progress, exits, seed) {
  assert.ok([0,1,2,3].includes(exits));
  const row = outcome('zone_exit', seed, progress, 1, exits);
  assert.equal(row.used, Number(!!row.discovered));
  return [row.discovered ? exits | neighbors.find(n => n.id === row.discovered).bit : exits, row.seed];
}

export function site(tier, seed) {
  const row = outcome('encounter_site', seed, 30000, tier);
  const size = sizes.indexOf(row.size);
  assert.ok(size === 0 || size === 1);
  assert.equal(row.used, 2 + (size + 1) + 4 * row.mobs.length);
  const words = [familyCode(row), size, row.mobs.length, row.seed];
  for (const [i, mob] of row.mobs.entries()) {
    assert.equal(mob.slot, i);
    assert.equal(mob.status, 'alive');
    const code = mobCode(mob.mobTemplateId);
    assert.ok(mobTemplates[code].explorationTier <= tier);
    assert.equal(mobToFamilyMap.get(mob.mobTemplateId), row.picked.mobFamilyId);
    words.push(code, roleCode(mob.role), keys.indexOf(mob.prefix), mob.room);
  }
  return words;
}

export function cacheFamily(seed) {
  const row = outcome('hidden_cache', seed);
  assert.equal(row.used, 1);
  return [familyCode(row), row.seed];
}
