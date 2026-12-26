// Offline seed and service excerpts, following atlas_replay. Stop at role
// selection, before any combat. No player, network or database connection.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const game = process.argv[3] ?? fileURLToPath(new URL('../../game/', import.meta.url));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const read = path => execFileSync('git', ['-C', game, 'show', revision + ':' + path], {encoding:'utf8'});
const service = name => read('apps/api/src/services/' + name + '.ts');
const engine = name => read('packages/game-engine/src/' + name + '.ts');
function section(text, start, end) {
  const i = text.indexOf(start), j = end ? text.indexOf(end, i + start.length) : text.length;
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}

// Give only the extracted functions a seeded Math. Every request is serial.
let word, used;
const math = Object.create(Math);
math.random = () => {
  used++;
  word = (Math.imul(word, 1664525) + 1013904223) >>> 0;
  return word / 2**32;
};
function reset(seed) {
  assert.equal(seed >>> 0, seed);
  word = seed;
  used = 0;
}
function bind(text, deps, names) {
  const js = stripTypeScriptTypes(text.replace(/^export /gm, ''));
  return compileFunction('"use strict";\n' + js + '\nreturn {' + names + '}',
    ['Math', ...Object.keys(deps)])(math, ...Object.values(deps));
}

const source = pinned(game, {
  shared,
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs:['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  resources:['packages/database/prisma/seed-data/resources.ts',
    'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
  defs:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
}, {crypto:stub('let n = 0; export const randomUUID = () => "id-" + ++n;'), './ids':'ids'});
const {IDS} = await import(source.urls.ids);
const {getAllMobTemplates} = await import(source.urls.mobs);
const {getAllResourceNodes} = await import(source.urls.resources);
const defs = await import(source.urls.defs);
const constants = await import(source.urls.shared);
source.close();

const seed = read('packages/database/prisma/seed.ts');
export const {zones, rows} = bind(
  section(seed, 'const explorationTiers =', 'const zonesWithFlavor') +
  section(seed, 'const pairs:', 'await p.zoneConnection.createMany'),
  {IDS, randomUUID:() => 'unused'}, 'zones, rows');
export const all = getAllMobTemplates();
export const mobs = all.filter(m => !m.isExpeditionMob);
export const resources = getAllResourceNodes();
const keys = [null, ...defs.getAllMobPrefixes().map(p => p.key)];
export const prefixWeights = [defs.NO_PREFIX_WEIGHT, ...defs.getAllMobPrefixes().map(p => p.weight)];
assert.deepEqual([zones.length, rows.length, all.length, mobs.length, resources.length], [11,20,139,107,25]);
assert.deepEqual(all.filter(m => m.encounterWeight > 0), mobs);
assert.deepEqual(all.slice(0, mobs.length), mobs);
assert.ok(all.slice(mobs.length).every(m => m.encounterWeight === 0));

const {EXPLORATION_CONSTANTS, WORLD_EVENT_CONSTANTS, PREMIUM_CONSTANTS, ENCOUNTER_SITE_ROLE_CONSTANTS,
  EXPLORATION_TRACKING_CONSTANTS, RESOURCE_PROSPECTING_CONSTANTS,
  TIER_BLEED_CONSTANTS, ZONE_EXPLORATION_CONSTANTS} = constants;
const {simulateExploration, simulateTravelAmbushes, validateExplorationTurns, getScaledZoneExitChance} = bind(
  section(engine('exploration/probabilityModel'), 'export type ExplorationOutcomeType') +
  section(engine('exploration/zoneExitScaling'), 'export function getScaledZoneExitChance'),
  {EXPLORATION_CONSTANTS, WORLD_EVENT_CONSTANTS},
  'simulateExploration, simulateTravelAmbushes, validateExplorationTurns, getScaledZoneExitChance');
const {getHighestUnlockedTier, filterAndWeightMobsByTier, selectTierWithBleedthrough} = bind(
  section(read('packages/shared/src/utils/tierUtils.ts'), 'export function resolveZoneTiers') +
  section(engine('exploration/mobTierFilter'), 'interface MobWithTier'),
  {ZONE_EXPLORATION_CONSTANTS, TIER_BLEED_CONSTANTS},
  'getHighestUnlockedTier, filterAndWeightMobsByTier, selectTierWithBleedthrough');
const start = service('exploration/startRouteService');
let updated;
const {calculateExplorationPercent, settle, rate, simulate} = bind(
  section(service('zoneExplorationService'), 'export function calculateExplorationPercent') +
  '\nasync function settle(body, explorationProgress, maxUnlockedTier, selectedTier, effectiveTurns, abortedAtTurn) {\n' +
  'const playerId = "test", aborted = !!abortedAtTurn;\n' +
  section(start, 'const spentTurns =', 'const explorationAfter =') +
  '}\nfunction rate(zone, undiscoveredNeighbors, explorationProgress) {\n' +
  section(start, 'const rawExitChance =', '// Pre-fetch connection thresholds') +
  'return effectiveExitChance;\n}\nfunction simulate(effectiveExitChance, effectiveTurns, hasChampion, spawnRateMultiplier,\n' +
  'effectiveTrackingFamilyId, prospectingResourceNodeId) {\nconst isTutorialExplore = false;\n' +
  section(start, 'if (effectiveTrackingFamilyId) {', 'const hasChampion =') +
  section(start, 'const hiddenCacheChance =', '// --- Process all outcome events ---') +
  'return outcomes;\n}',
  {EXPLORATION_CONSTANTS, PREMIUM_CONSTANTS, EXPLORATION_TRACKING_CONSTANTS, RESOURCE_PROSPECTING_CONSTANTS,
    getScaledZoneExitChance, simulateExploration,
    prisma:{playerZoneExploration:{upsert:({update}) => { updated += update.turnsExplored.increment; }}}},
  'calculateExplorationPercent, settle, rate, simulate');

function state(zone, progress) {
  const {id, turnsToExplore, explorationTiers} = zones[zone];
  return {zoneId:id, zoneTiers:explorationTiers, explorationProgress:{
    turnsToExplore, turnsExplored:progress, percent:calculateExplorationPercent(progress, turnsToExplore),
  }};
}
export function unlocked(zone, progress) {
  const s = state(zone, progress);
  return getHighestUnlockedTier(s.explorationProgress.percent, s.zoneTiers);
}
export async function advance(zone, progress, tier, spent) {
  const s = state(zone, progress), highest = unlocked(zone, progress);
  updated = progress;
  // Play short spends as an early abort inside a longer valid offer.
  await settle(s, s.explorationProgress, highest, tier, spent > 0 && spent < 100 ? 100 : spent,
    spent > 0 && spent < 100 ? spent : null);
  return [highest, updated];
}
export function exitRate(zone, progress, mask) {
  const z = zones[zone];
  const hidden = rows.filter(r => r.fromId === z.id && !(mask & (1 << zones.findIndex(t => t.id === r.toId))));
  return rate(z, hidden, state(zone, progress).explorationProgress);
}
const bits = {ambush:1, encounter_site:2, resource_node:4, hidden_cache:8, zone_exit:16, event_discovery:32};
export function roll(zone, progress, mask, champion, turns, seed, encounters = 1, focus = {}) {
  if (!validateExplorationTurns(turns).valid) return 'INVALID_TURNS';
  const chance = exitRate(zone, progress, mask);
  reset(seed);
  const masks = Array(turns).fill(0);
  let last = 0;
  for (const {turnOccurred:t, type} of simulate(chance, turns, !!champion, encounters,
    focus.family ?? null, focus.resource ?? null)) {
    assert.ok(t >= 1 && t >= last && t <= turns && bits[type] > masks[t-1]);
    masks[t-1] |= bits[type];
    last = t;
  }
  let expected = turns * 4;
  for (const bit of [16,32]) {
    const first = masks.findIndex(m => m & bit);
    if (bit === 16 && !chance) assert.equal(first, -1);
    else expected += first < 0 ? turns : first + 1;
    if (first >= 0) assert.ok(!masks.slice(first+1).some(m => m & bit));
  }
  assert.equal(used, expected);
  return [word, used, ...masks];
}

const {pickWeighted:generic} = bind(read('apps/api/src/utils/pickWeighted.ts'), {}, 'pickWeighted');
const helpers = bind(section(service('exploration/helpers'), 'export function pickWeighted', 'function toEncounterSize'),
  {pickWeightedGeneric:generic}, 'pickWeighted, randomIntInclusive, getNodeSizeName');
const prospecting = bind(section(service('resourceProspectingService'), 'export function calculateProspectingTargetShare',
  'export async function buildProspectableResourceNodesByZone'), {RESOURCE_PROSPECTING_CONSTANTS},
  'calculateProspectingTargetShare, applyProspectingResourceWeightBias');
export const {calculateProspectingTargetShare} = prospecting;
const {processExplorationOutcomes} = bind(
  section(service('explorationOutcomeService'), 'export async function processExplorationOutcomes'),
  {...helpers, ...prospecting}, 'processExplorationOutcomes');
export async function node(zone, seed, focus = {}) {
  reset(seed);
  const {pendingResources:[spot]} = await processExplorationOutcomes({
    resourceNodes:resources.filter(r => r.zoneId === zones[zone].id), hpState:{currentHp:125},
    combatPrep:{resources:{}, potionPool:[]}, undiscoveredNeighbors:[],
    prospectingResourceNodeId:focus.resource ?? null, prospectingSkillLevel:focus.level ?? null,
  }, [{type:'resource_node', turnOccurred:1}]);
  assert.equal(used, 2);
  const id = resources.findIndex(r => r.id === spot.resourceNodeId);
  assert.equal(resources[id].zoneId, zones[zone].id);
  assert.ok(spot.capacity >= resources[id].minCapacity && spot.capacity <= resources[id].maxCapacity);
  return [id, spot.capacity, word];
}

// Use the original route bodies. Family tracking and zone events are optional.
// Keep even the expedition rows in the oracle's per-zone query.
const routes = service('zoneRoutesService');
const {explorePick, travelPick} = bind(
  section(engine('combat/mobPrefixes'), 'const MAX_PREFIX_SPELL_ROUND') +
  section(engine('exploration/encounterRolePromotion'), 'export function rollNormalExplorationMobRole',
    'export function assignEncounterRolesToRooms') +
  section(engine('events/applyEventModifiers'), 'export function applyMobEventModifiers',
    'export function computeResourceYieldMultiplier') +
  section(service('explorationTrackingService'), 'export function applyTrackedFamilyWeightBias',
    'export async function buildTrackableMobFamiliesByZone') +
  '\nfunction explorePick(ctx, pickWeighted) {\n' +
  'const {mobTemplates, selectedTier, explorationProgress, zoneTiers, spawnMods, zoneFamilies, computeZoneModifiers,\n' +
  'cachedZoneEvents, cachedWorldEvents} = ctx;\n' +
  'const isTutorialExplore = false, trackingFamilyId = ctx.trackingFamilyId ?? null;\n' +
  section(service('explorationOutcome/ambush'), 'let baseMob: MobTemplate;', 'const roleModifiedMob =') +
  'return [prefixedMob, mobRole];\n}\nfunction travelPick({mobTemplates, zoneTiers, explorationProgress}, pickWeighted) {\n' +
  section(routes, 'const tieredMobs =', 'let currentStamina =') +
  section(routes, 'const rawMob =', 'const roleModifiedMob =') +
  'return [prefixedMob, mobRole];\n}',
  {...defs, ENCOUNTER_SITE_ROLE_CONSTANTS, EXPLORATION_TRACKING_CONSTANTS, filterAndWeightMobsByTier, selectTierWithBleedthrough,
    toMobTemplate:m => m}, 'explorePick, travelPick');

export function encounter(zone, progress, tier, seed, events) {
  return meeting(zone, progress, tier, seed, events).row;
}
// With the health and damage before the role changes them.
export function meeting(zone, progress, tier, seed, events) {
  const s = state(zone, progress), highest = unlocked(zone, progress);
  if (tier !== null && (tier < 1 || tier > highest)) return {row:'TIER_LOCKED'};
  const ctx = {...s, selectedTier:tier, mobTemplates:all.filter(m => m.zoneId === s.zoneId),
    mobToFamilyMap:new Map(), spawnMods:{global:1, byFamily:new Map()},
    zoneModifiers:{mobDamageMultiplier:1, mobHpMultiplier:1}, ...events};
  reset(seed);
  const [mob, role] = tier === null ? travelPick(ctx, generic) : explorePick(ctx, helpers.pickWeighted);
  assert.equal(used, tier === null ? 3 : 4);
  const id = mobs.findIndex(m => m.id === mob.id), prefix = keys.indexOf(mob.mobPrefix);
  const elite = ['trash','elite'].indexOf(role);
  assert.ok(id >= 0 && prefix >= 0 && elite >= 0);
  assert.ok(mobs[id].zoneId === s.zoneId && mobs[id].explorationTier <= highest);
  return {row:[id, prefix, elite, word], stats:[mob.hp, mob.damageMin, mob.damageMax]};
}

export function travel(turns, seed) {
  reset(seed);
  const hits = simulateTravelAmbushes(turns).map(a => a.turnOccurred);
  assert.equal(used, turns);
  assert.ok(hits.every((t,i) => t > (hits[i-1] ?? 0) && t <= turns));
  return [word, ...hits];
}
