// Node 24, offline. Whom the original lets a player track and in which tier,
// what its screens expect of a journey, a harvest and a rest, which way it
// walks and how it lists finds. The services for tracking and prospecting, the
// search for a way and the list of gathering places run whole over tables in
// memory. Of screens and of the other routes only the named parts run.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const files = {
  shared,
  encounter:['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  player:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  tiers:['packages/shared/src/utils/tierUtils.ts',
    '2a4cb8be2730ce1dbb992fcb353ef3bd44c123f7f2a9eaccaee85b4f440ff8c6'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs:['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  families:['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  resources:['packages/database/prisma/seed-data/resources.ts',
    'c453772aa965fab6da8a86f4b34f2db45458c7e49c24ab29205fa3dc9c537f36'],
  events:['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  health:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  stamina:['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana:['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  tax:['apps/web/src/lib/taxCalc.ts',
    '6fa24de7020e5092bc6729d5fb8ab7910b6884307eee34271b3b5e3e7007adea'],
  ways:['apps/web/src/lib/zoneRoutes.ts',
    '3cd465113593130ef22f2eb9606aabf0a113ce2c5359917fab9c0a23ee55fae4'],
};
// Other references load some of these files with their own tables, so all that
// asks a table is bound here to the one below.
const parts = {
  tracking:['apps/api/src/services/explorationTrackingService.ts',
    '2c01a5fb02556e19f62131ad8e8ca0ba5c1a7c68a009131ad53a74adbab10438'],
  prospecting:['apps/api/src/services/resourceProspectingService.ts',
    'c6344f6571e44e90437090e70344855a03a716c3ec278d3e49fdd0fdab81a397'],
  seed:['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  start:['apps/api/src/services/exploration/startRouteService.ts',
    'c6436ee644589f0fc9eb6b5f37e984d08a2b13625bf05153af12187cf7200765'],
  explore:['apps/web/src/components/screens/Exploration.tsx',
    '1afac82e47c784a8a5c55bce302adaf70eb127633627bac405d21816e90082d1'],
  gather:['apps/web/src/components/screens/Gathering.tsx',
    '3c16f0a7f371cd412640d6545f8fc7659474f3d9325cbe2d7c532170232181bd'],
  rest:['apps/web/src/components/screens/Rest.tsx',
    'b77a0ead2052e3cefcb554fec89c32f8116bb614309235b9789cd79e5ff44732'],
  health:['apps/api/src/routes/hp.ts',
    'efa1a837a075909879acf61550575ddc845f64c6ca35107767125347dfc649db'],
  pools:['apps/api/src/routes/resources.ts',
    '018e2a84fc5f1397a085dcb158b2e8db17f246b3029723934c5b0d740748f184'],
  sites:['apps/api/src/routes/combat/sites.ts',
    '363868b2683673b27d6daa8795f8f3ca289cfb0ab47cfa974053ab7a6c891c04'],
  helpers:['apps/api/src/services/combat/helpers.ts',
    'b77ebed743d55dd6ebb4ba87dce277d437f03ad3a75d9fd724551ba0a5feac5b'],
  nodes:['apps/api/src/services/gatheringRouteService.ts',
    'ae6d3b595659f734318fc3d4af3b4bb275a18afa32261fa58bab176c1e95383a'],
  pages:['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  guild:['apps/api/src/services/guildTaxService.ts',
    '75b4b431c2d71cd8431ededa0bd0ce7e027c92ded454f71ec983a35330c59b21'],
  fights:['apps/web/src/app/game/hooks/useEncounterSites.ts',
    'b2c558410b0751f7887ae641161a09b95fe00c406a5dd510aa157117e9f6914a'],
  harvests:['apps/web/src/app/game/hooks/useGathering.ts',
    '1cb70d3043dd776af79e9ddcb98b99a8b42200f223b481653f65b35b10b046ca'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify({files, parts})).digest('hex');

// The queries that these services make, over rows that are joined already.
// Rows of one instant come in the order of their numbers, the later one first.
const tables = stub(`
  export const state = {};
  function meets(value, rule) {
    if (rule === null || typeof rule !== 'object') return value === rule;
    return Object.entries(rule).every(([key, x]) => {
      switch (key) {
        case 'in': return x.includes(value);
        case 'gt': return value > x;
        case 'endsWith': return value.endsWith(x);
        case 'OR': return x.some(other => meets(value, other));
        default:
          if (!(key in value)) throw Error('Unknown column '+key);
          return meets(value[key], x);
      }
    });
  }
  function select(rows, {where = {}, orderBy = []}) {
    const kept = rows.filter(row => meets(row, where));
    for (const rule of orderBy.toReversed()) {
      const [[key, way]] = Object.entries(rule);
      if (way === 'desc') kept.reverse();
      kept.sort((a, b) => (a[key] < b[key] ? -1 : a[key] > b[key] ? 1 : 0) * (way === 'desc' ? -1 : 1));
    }
    return kept;
  }
  const table = name => ({
    findMany:async query => select(state[name], query),
    findUnique:async query => select(state[name], query)[0] ?? null,
    async deleteMany() {}, async update() {}, async updateMany() {},
  });
  export const prisma = Object.fromEntries(['playerBestiary', 'mobFamilyMember', 'resourceNode', 'encounterSite',
    'playerResourceNode', 'mobTemplate', 'player'].map(name => [name, table(name)]));
`);
function section(text, start, end) {
  const i = text.indexOf(start), j = end ? text.indexOf(end, i+start.length) : text.length;
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}
function bind(text, deps, name) {
  return compileFunction('"use strict";\n'+stripTypeScriptTypes(text.replace(/^export /gm, ''))+
    '\nreturn '+name+';', Object.keys(deps))(...Object.values(deps));
}
export const bits = number => String(new BigUint64Array(Float64Array.of(number).buffer)[0]);

const game = fileURLToPath(new URL('../../game/', import.meta.url));
const text = {}, load = {};
for (const [name, [path, sha256]] of Object.entries(parts)) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision+':'+path]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), sha256, path);
  text[name] = bytes.toString();
}
const bundle = names => stub(names.map(name =>
  'export * from '+JSON.stringify(new URL(files[name][0], new URL('../../game/', import.meta.url)).href)+';').join(''));
const source = pinned(game, files, {
  crypto:stub('let n = 0; export const randomUUID = () => "row-" + ++n;'), './ids':'ids',
  '../constants/gameConstants':'shared',
  '@pocketrealm/shared':bundle(['shared', 'encounter', 'player', 'tiers']),
});
for (const [name, url] of Object.entries(source.urls)) load[name] = await import(url);
const {state, prisma} = await import(tables);
const {AppError} = await import(errors);
source.close();

const constants = load.shared;
const {EXPLORATION_CONSTANTS, EXPLORATION_TRACKING_CONSTANTS, RESOURCE_PROSPECTING_CONSTANTS} = constants;
const {buildTrackableMobFamiliesByZone} = bind(section(text.tracking, 'export async function buildTrackableMobFamiliesByZone'),
  {prisma, isPermanentEncounterFamilyRole:load.encounter.isPermanentEncounterFamilyRole}, '{buildTrackableMobFamiliesByZone}');
const prospecting = bind(section(text.prospecting, 'export function toGatheringSkillType('),
  {prisma, RESOURCE_PROSPECTING_CONSTANTS, GATHERING_SKILLS:load.player.GATHERING_SKILLS},
  '{calculateProspectingTargetShare, applyProspectingResourceWeightBias, buildProspectableResourceNodesByZone, toGatheringSkillType}');
const {IDS} = load.ids;
export const {zones, rows} = bind(section(text.seed, 'const explorationTiers =', 'const zonesWithFlavor')+
  section(text.seed, 'const pairs:', 'await p.zoneConnection.createMany'), {IDS, randomUUID:() => 'unused'}, '{zones, rows}');
export const families = load.families.getAllMobFamilies();
export const mobs = load.mobs.getAllMobTemplates();
export const resources = load.resources.getAllResourceNodes();
const members = load.families.getAllMobFamilyMembers().map(row => ({
  ...row, mobFamily:families.find(f => f.id === row.mobFamilyId),
  mobTemplate:mobs.find(m => m.id === row.mobTemplateId),
}));
// Every creature of the game with its zone, its family and whether it is one of
// the 107 that a player can meet outside expeditions.
export const creatures = mobs.map(m => ({
  zone:zones.findIndex(z => z.id === m.zoneId),
  family:families.findIndex(f => f.id === members.find(x => x.mobTemplateId === m.id).mobFamilyId),
  permanent:!m.isExpeditionMob,
}));
const links = load.families.getAllZoneMobFamilies().map(row => ({
  ...row, mobFamily:{...families.find(f => f.id === row.mobFamilyId),
    members:members.filter(m => m.mobFamilyId === row.mobFamilyId)},
}));
export const native = zones.map(z => links.filter(l => l.zoneId === z.id)
  .map(l => families.findIndex(f => f.id === l.mobFamilyId)));
assert.deepEqual([zones.length, rows.length, families.length, mobs.length, resources.length, links.length],
  [11, 20, 19, 139, 25, 27]);
const playerId = 'player';

// The families that the server offers in a zone after these kills, in order.
state.mobFamilyMember = members;
const kills = list => { state.playerBestiary = list.map(i => ({playerId, mobTemplateId:mobs[i].id, kills:1})); };
export async function offered(zone, killed) {
  kills(killed);
  const map = await buildTrackableMobFamiliesByZone(playerId, [zones[zone].id]);
  return (map.get(zones[zone].id) ?? []).map(f => [families.findIndex(x => x.id === f.mobFamilyId), f.minTier]);
}
state.resourceNode = resources;
export async function prospectable(zone) {
  const map = await prospecting.buildProspectableResourceNodesByZone([zones[zone].id]);
  return (map.get(zones[zone].id) ?? []).map(n => resources.findIndex(r => r.id === n.resourceNodeId));
}

// The tier of the journey and whether tracking stays, or the refusal.
let level = 1;
const decide = bind(section(text.start, 'function getHighestEligibleFamilyTier(', 'export async function startExploration')+
  'async function decide(body, zoneFamilies, resourceNodes) {\n'+
  'const playerId = "player", explorationProgress = {percent:100}, zoneTiers = {1:0, 2:25, 3:50, 4:75};\n'+
  'const {trackingFamilyId, prospectingResourceNodeId} = body;\n'+
  section(text.start, 'let effectiveTrackingFamilyId = trackingFamilyId;', 'const zone = await prisma.zone')+
  section(text.start, '// Determine unlocked tiers and selected tier', 'const undiscoveredNeighbors =')+
  'return {tracked:effectiveTrackingFamilyId, tier:selectedTier, paused:explorationProgressPaused, level:prospectingSkillLevel};\n}', {
  ...load.tiers, AppError, buildTrackableMobFamiliesByZone,
  isPermanentEncounterFamilyRole:load.encounter.isPermanentEncounterFamilyRole,
  toGatheringSkillType:prospecting.toGatheringSkillType, getSkillLevel:async () => level,
}, 'decide');
export async function choice(zone, tier, {family = null, resource = null, killed = []}) {
  kills(killed);
  const id = zones[zone].id;
  try {
    return await decide({zoneId:id, tier, trackingFamilyId:family === null ? null : families[family].id,
      prospectingResourceNodeId:resource === null ? null : resources[resource].id},
      links.filter(l => l.zoneId === id), resources.filter(r => r.zoneId === id));
  } catch (error) {
    if (!(error instanceof AppError)) throw error;
    return error.code;
  }
}

// The share of the target and of each other one among so many resources.
export function shares(count, skill, levelRequired) {
  const nodes = Array.from({length:count}, (_, i) => ({id:'n'+i, discoveryWeight:100, levelRequired}));
  const [target, other] = prospecting.applyProspectingResourceWeightBias(nodes, 'n0', skill);
  assert.equal(target.discoveryWeight, prospecting.calculateProspectingTargetShare(
    {nodeCount:count, skillLevel:skill, levelRequired}));
  return [target.discoveryWeight, other?.discoveryWeight ?? 0].map(bits);
}

// The four texts of the panel before a journey.
const panel = bind('function panel(turns, activeTrackingFamilyId, activeProspectingResourceNodeId) {\n'+
  section(text.explore, 'const calculateProbabilities =', 'const effective = calcEffectiveTurns')+
  'const {expectedAmbushes, expectedSites, expectedResources, hiddenCacheChance} = calculateProbabilities(turns);\nreturn ['+
  ['Ambushes', 'Sites', 'Resources'].map(name => section(text.explore, 'expected'+name+' < 1 ?', '}\n')).join(', ')+
  ', hiddenCacheChance];\n}', {EXPLORATION_CONSTANTS, EXPLORATION_TRACKING_CONSTANTS, RESOURCE_PROSPECTING_CONSTANTS}, 'panel');
export function outlook(turns, tracking, prospecting) {
  const [cache, ...expected] = panel(turns, tracking, prospecting).toReversed();
  return [...expected.toReversed().flatMap(shown => {
    if (shown.startsWith('~')) return [0, Number(shown.slice(1))];
    assert.match(shown, /^[01]\.\d{1,2}$/);
    return [1, Number(shown.replace('.', ''))];
  }), cache];
}

// What the gathering screen says about a place.
const {computeResourceYieldMultiplier, computeEventTurnCost} = load.events;
const {GATHERING_CONSTANTS, HP_CONSTANTS, COMBAT_CONSTANTS} = constants;
const screen = bind('function screen(selectedNode, skillLevel, availableTurns, turns) {\n'+
  'const guildTaxRate = 0;\nlet start;\nconst setTurnInvestment = ([value]) => { start = value; };\n'+
  section(text.gather, 'const getEventYieldMultiplier =', 'const [selectedNode')+
  section(text.gather, 'const ttd =', '// eslint-disable-next-line')+
  section(text.gather, 'const calculateYield =', 'const yieldInfo =')+
  section(text.gather, 'const turnsToDeplete =', 'const sliderMax =')+
  section(text.gather, 'const gatheringPresets =', '  return (')+
  'return {...calculateYield(selectedNode, turns), cost:getEventTurnCostPerAction(selectedNode),\n'+
  'presets:gatheringPresets.map(p => p.turns), start};\n}', {
  GATHERING_CONSTANTS, computeResourceYieldMultiplier, computeEventTurnCost,
  inflateCost:load.tax.inflateCost, calcEffectiveTurns:load.tax.effectiveTurns,
}, 'screen');
export function gather(turns, remainingCapacity, baseYield, skill, levelRequired, available, eventModifiers) {
  const s = screen({remainingCapacity, baseYield, levelRequired, eventModifiers}, skill, available, turns);
  const each = Math.floor(s.baseYield * s.yieldMultiplier);
  return {factor:s.eventYieldMultiplier, row:[s.cost, each, s.actions, Math.min(s.actions*each, remainingCapacity),
    s.totalYield, Number(s.willDeplete), ...s.presets, s.start]};
}

// The two routes that say what a rest brings back, and the turns that the
// screen proposes.
const calculateEffectiveTurns = bind(section(text.guild, 'export function calculateEffectiveTurns',
  'export function taxInfoFromResult'), {}, 'calculateEffectiveTurns');
const route = (head, body) => 'function answer('+head+', query) {\nlet out;\n'+
  'const taxRate = 0, res = {json(x) { out = x; }};\n'+section(body, 'const effectiveTurns =', '}));')+'return out;\n}';
const health = bind(route('hpState, vitalityLevel', section(text.health, "hpRouter.get('/rest/estimate'")),
  {calculateEffectiveTurns, calculateHealPerTurn:load.health.calculateHealPerTurn}, 'answer');
const pool = bind(route('state', section(text.pools, "resourcesRouter.get('/estimate'")), {calculateEffectiveTurns}, 'answer');
export function rest(kind, max, current, level, turns) {
  if (kind === 0) {
    const r = health({currentHp:current, maxHp:max}, level, {turns});
    return {rate:r.healPerTurn, row:[r.healAmount, r.resultingHp, r.turnsNeeded]};
  }
  const restHealPerTurn = kind === 1 ? load.stamina.calculateStaminaRestHealPerTurn(level, level, level)
    : load.mana.calculateManaRestHealPerTurn(level);
  const entry = {current, max, restHealPerTurn}, type = ['stamina', 'mana'][kind-1];
  const r = pool({stamina:null, mana:null, [type]:entry}, {type, turns});
  return {rate:restHealPerTurn, row:[r.healAmount, r.resultingValue, r.turnsNeeded]};
}
const pause = bind('function pause(hpState, healPerTurn, availableTurns) {\nlet start;\nconst setTurns = n => { start = n; };\n'+
  section(text.rest, 'const full = Math.ceil(', '}, [healPerTurn, hpState')+
  section(text.rest, 'const isFullHp =', 'const sliderMax =')+section(text.rest, 'const missingHp =', '  return (')+
  'return {start, presets:presets.map(p => p.turns)};\n}', {HP_CONSTANTS}, 'pause');
export const breaks = (missing, rate, available) => pause({currentHp:0, maxHp:missing}, rate, available);

// The way through the zones that a player knows, without the first one.
export const zone = id => zones.findIndex(z => z.id === id);
export function way(from, to, known) {
  const path = load.ways.findShortestZonePath(zones[from].id, zones[to].id,
    rows.filter(r => known & (1 << zone(r.fromId)) && known & (1 << zone(r.toId))));
  return path && path.slice(1).map(zone);
}

// The two lists. A find is known by its number. A page beyond the end is asked
// again as the last one, by the screen for sites and by the server for places.
const buildPagination = bind(section(text.pages, 'export function buildPagination', 'export function serializeXpGrant'),
  {}, 'buildPagination');
const none = async () => [], routeJson = x => x;
const site = bind(section(text.helpers, 'export function parseEncounterSiteMobs', 'export interface FightResult'),
  {prisma, EXPLORATION_CONSTANTS, normalizeEncounterMobRole:load.encounter.normalizeEncounterMobRole},
  '{parseEncounterSiteMobs, applyEncounterSiteDecayInMemory, applyEncounterSiteDecayAndPersist, countEncounterSiteState}');
const listSites = bind('async function list(req) {\nlet out;\nconst res = {json(x) { out = x; }};\n'+
  section(section(text.sites, "router.get('/sites',"), 'const playerId =', '}));\n\n  router.use(')+'return out;\n}', {
  ...site, prisma, AppError, COMBAT_CONSTANTS, buildPagination,
  listEncounterSitesQuerySchema:{safeParse:data => ({success:true, data})},
  getActiveWorldWideEvents:none, getActiveEventsForZone:none, filterEventModifiers:() => [],
  computeZoneModifiers:() => ({mobHpMultiplier:1}), buildEncounterSiteMobPreview:x => x,
  formatEncounterMobDisplayName:x => x.name,
}, 'list');
const listNodes = bind(section(text.nodes, 'function calculateNodeDecay(', 'const mineSchema ='), {
  prisma, EXPLORATION_CONSTANTS, buildPagination, routeJson, nodesQuerySchema:{parse:x => x},
  getEventModifiersForEntity:none, getBuffValue:async () => 0,
}, 'listResourceNodes');
export const sizeName = bind(section(text.nodes, 'function getNodeSizeName(', 'function getResourceTypeCategory('), {}, 'getNodeSizeName');
export const pageSize = Number(/PENDING_ENCOUNTER_PAGE_SIZE = (\d+)/.exec(text.fights)[1]);
assert.equal(Number(/GATHERING_PAGE_SIZE = (\d+)/.exec(text.harvests)[1]), pageSize);
const named = list => list.map(x => x.name);

// Each find holds its zone, its family, its time and the state of its creatures.
export async function sites(finds, here, now, {zone:where, family, sort, page}) {
  state.player = [{id:playerId, currentZoneId:zones[here].id, currentZone:zones[here]}];
  state.mobTemplate = mobs;
  state.encounterSite = finds.map((f, i) => ({id:i, playerId, zoneId:zones[f.zone].id, zone:zones[f.zone],
    mobFamilyId:families[f.family].id, mobFamily:families[f.family], discoveredAt:new Date(f.at), name:'', size:'small',
    currentRoom:1, totalRooms:1, mobs:{mobs:f.mobs.map((status, slot) => (
      {slot, mobTemplateId:mobs[0].id, role:'trash', prefix:null, status, room:1}))}}));
  const ask = page => at(now, () => listSites({player:{playerId}, query:{page, pageSize, sort,
    zoneId:where === null ? undefined : zones[where].id, mobFamilyId:family === null ? undefined : families[family].id}}));
  let r = await ask(page);
  if (page > r.pagination.totalPages) r = await ask(r.pagination.totalPages);
  return {page:r.pagination.page, pages:r.pagination.totalPages, total:r.pagination.total,
    rows:r.encounterSites.map(s => ({id:s.encounterSiteId, alive:s.aliveMobs, decayed:s.decayedMobs, cost:s.totalTurnCost})),
    zones:named(r.filters.zones), families:named(r.filters.mobFamilies)};
}
// Each find holds its resource, its time, what is left and what has decayed.
export async function places(finds, now, {zone:where, skill, type, page}) {
  state.playerResourceNode = finds.map((f, i) => ({id:i, playerId, discoveredAt:new Date(f.at),
    resourceNode:{...resources[f.resource], zone:zones[zone(resources[f.resource].zoneId)]},
    remainingCapacity:f.left, decayedCapacity:f.decayed}));
  const r = await at(now, () => listNodes({player:{playerId}, query:{page, pageSize, skillRequired:skill, resourceType:type,
    zoneId:where === null ? undefined : zones[where].id}}));
  return {page:r.pagination.page, pages:r.pagination.totalPages, total:r.pagination.total,
    rows:r.nodes.map(n => ({id:n.id, left:n.remainingCapacity, size:n.sizeName, weathered:n.weathered})),
    zones:named(r.filters.zones)};
}
// Both routes read the clock once.
async function at(now, ask) {
  const real = globalThis.Date;
  globalThis.Date = class extends real { constructor(...x) { super(...(x.length ? x : [now])); } };
  try { return await ask(); } finally { globalThis.Date = real; }
}
