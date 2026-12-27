// Node 24. Run one real exploration outcome at a time. All service effects
// terminate in memory. The seed, engine and selection service are Git blobs.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const game = new URL('../../game/', import.meta.url);
const lab = fileURLToPath(game);
const files = {
  shared,
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  families: ['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
  encounter: ['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  tiers: ['packages/shared/src/utils/tierUtils.ts',
    '2a4cb8be2730ce1dbb992fcb353ef3bd44c123f7f2a9eaccaee85b4f440ff8c6'],
  definitions: ['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  events: ['packages/shared/src/constants/worldEventTemplates.ts',
    '3c755e696355608aa4e096811b19d5dff8ae4fc8b5e75960ffcb819759dac433'],
  prefixes: ['packages/game-engine/src/combat/mobPrefixes.ts',
    'e938b5682e4b9a084479aff91c9163c913254c979a53106c1d60aa6d66f4c4cd'],
  filter: ['packages/game-engine/src/exploration/mobTierFilter.ts',
    'b35ab0410dd767785419cc0630ae4e833d567d32d74ed2fb10b9565e76c033a6'],
  layout: ['packages/game-engine/src/exploration/roomGenerator.ts',
    'be7a88e977762eb9b5aa7cec9272f89733df03aaf9585163199c8d2dc16b1094'],
  promotion: ['packages/game-engine/src/exploration/encounterRolePromotion.ts',
    'bd4aff5ce5317834a1a8f8557d89714defde49e5395a98c54a4b8a3acdb66c66'],
  pick: ['apps/api/src/utils/pickWeighted.ts',
    'b2a0d9d4d9bbbe0f1872568e4d3e1604c9d7b37cd07e5a9daf29fac525bc4ae8'],
  helpers: ['apps/api/src/services/exploration/helpers.ts',
    '22163aa2ebaf978671360fe6a4e2bcebd160e57ee07bdc2c5e9bfa8fe316c68e'],
  outcomes: ['apps/api/src/services/explorationOutcomeService.ts',
    'c3b6981a5c0f1b0245e5dbeeb05e109861ab603cfbe18703d8a9354f549f1be8'],
  tracking: ['apps/api/src/services/explorationTrackingService.ts',
    '2c01a5fb02556e19f62131ad8e8ca0ba5c1a7c68a009131ad53a74adbab10438'],
};
const bundle = (...names) => stub(names.map(key =>
  'export * from ' + JSON.stringify(new URL(files[key][0], game).href) + ';').join(''));
const local = stub(`
  export const state = {};
  export const prisma = {
    bossEncounter:{count(query) { state.query = query; return state.active; }},
    worldEvent:{create({data}) { return {id:1, ...data}; }},
  };
  export function getCachedBossMobTemplates() { state.lookup = true; return state.bosses; }
  export function createBossEncounter(event, mob, hp) { state.mob = mob; return {id:2}; }
  export const spawnWorldEvent = data => ({id:3, ...data});
  export const filterEventModifiers = () => [];
  export function getIo() {}
  export function emitSystemMessage() {}
  const chain = () => z;
  export const z = {object:chain, number:chain, int:chain, string:chain, uuid:chain,
    optional:chain, min:chain, superRefine:chain};
  z.coerce = z;
  const excluded = () => { throw Error('Unexpected discovery dependency'); };
  export {excluded as logger, excluded as broadcastZoneDiscoveryActivity, excluded as discoverZone,
    excluded as computeZoneModifiers, excluded as processAmbushOutcome,
    excluded as applyProspectingResourceWeightBias};
`);
const aliases = {
  crypto:stub('let n = 0; export const randomUUID = () => "seed-" + ++n;'),
  './ids':'ids', '../constants/gameConstants':'shared', '../../utils/pickWeighted.js':'pick',
  './exploration/helpers':'helpers', './explorationOutcome/ambush':local,
  '@pocketrealm/shared':bundle('shared','encounter','tiers','definitions'),
  '@pocketrealm/game-engine':bundle('layout','promotion','filter','prefixes'),
  '@pocketrealm/shared/constants/worldEventTemplates':'events', '@pocketrealm/database':local,
  zod:local, '../logger':local, '../socket':local,
  '../../services/explorationTrackingService':'tracking', './explorationTrackingService':'tracking',
};
for (const name of ['chatActivity','zoneDiscovery','bossEncounter','worldEvent','staticDataCache',
  'systemMessage','resourceProspecting']) aliases['./'+name+'Service'] = local;
const source = pinned(lab, files, aliases);
const {IDS} = await import(source.urls.ids);
const {getAllMobTemplates} = await import(source.urls.mobs);
const {getAllMobFamilies, getAllMobFamilyMembers, getAllZoneMobFamilies} = await import(source.urls.families);
const {getAllMobPrefixes} = await import(source.urls.definitions);
const {WORLD_EVENT_CONSTANTS} = await import(source.urls.shared);
const {WORLD_EVENT_TEMPLATES} = await import(source.urls.events);
const {processExplorationOutcomes} = await import(source.urls.outcomes);
const {state} = await import(local);
source.close();

const seed = execFileSync('git', ['-C', lab, 'show', revision+':packages/database/prisma/seed.ts']);
assert.equal(createHash('sha256').update(seed).digest('hex'),
  'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2');
const declarations = seed.subarray(seed.indexOf('const explorationTiers ='), seed.indexOf('const zonesWithFlavor')).toString();
const zones = compileFunction(stripTypeScriptTypes(declarations)+'\nreturn zones;', ['IDS'])(IDS);
export const wild = zones.flatMap((z,i) => z.zoneType === 'wild' ? [i] : []);
assert.deepEqual(wild, [1,2,3,4,5,6,8,9,10]);
const all = getAllMobTemplates();
const mobs = all.filter(m => !m.isExpeditionMob);
const members = getAllMobFamilyMembers();
export const families = getAllMobFamilies();
const links = getAllZoneMobFamilies().map(row => ({
  ...row, mobFamily:{
    ...families.find(f => f.id === row.mobFamilyId),
    members:members.filter(m => m.mobFamilyId === row.mobFamilyId).map(m => ({
      ...m, mobTemplate:all.find(t => t.id === m.mobTemplateId),
    })),
  },
}));
state.bosses = all.filter(m => m.isBoss);
// A singleton boss still consumes the selection draw. Check this property
// of the frozen family join separately from the random sample.
for (const index of wild) {
  const ids = new Set(links.filter(l => l.zoneId === zones[index].id)
    .flatMap(l => l.mobFamily.members.map(m => m.mobTemplateId)));
  assert.ok(state.bosses.filter(m => ids.has(m.id)).length <= 1);
}
const keys = [null, ...getAllMobPrefixes().map(p => p.key)];
const titles = WORLD_EVENT_TEMPLATES.filter(t => t.scope === 'zone' && t.targeting === 'zone').map(t => t.title);
assert.deepEqual(titles, ['Bountiful Harvest','Barren Lands','Lucky Finds','Picked Clean','Frenzy',
  'Scorched Earth','Fortified Beasts','Weakened Foes','Swarming','Thinning Herd']);
assert.equal(WORLD_EVENT_CONSTANTS.MAX_BOSS_ENCOUNTERS, 1);
assert.equal(WORLD_EVENT_CONSTANTS.BOSS_DISCOVERY_CHANCE, 0.05);
const sizes = ['small','medium','large'];

// Validate the projection to permanent roster rows for every tier, including
// when the service's first eligibility test sees expedition-only templates.
export function eligible(zone, tier) {
  const here = zones[zone].id;
  const result = [];
  for (const link of links.filter(l => l.zoneId === here)) {
    const pool = link.mobFamily.members.map(m => m.mobTemplate)
      .filter(m => m.zoneId === here && m.explorationTier <= tier);
    if (!pool.length) continue;
    const base = pool.filter(m => !m.isExpeditionMob);
    assert.ok(base.length);
    assert.deepEqual(mobs.filter(m => base.includes(m)), base);
    result.push({family:families.findIndex(f => f.id === link.mobFamilyId),
      weight:link.discoveryWeight, min:sizes.indexOf(link.minSize), max:sizes.indexOf(link.maxSize)});
  }
  return result;
}

// Keep the stream installed across the asynchronous boss-count and cache reads.
async function outcome(type, index, tier, available, seed, events) {
  const zone = zones[index];
  Object.assign(state, {active:available ? 0 : 1, mob:null, query:null, lookup:false});
  const original = Math.random;
  const draws = [];
  try {
    Math.random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      draws.push(seed / 2**32);
      return draws.at(-1);
    };
    const result = await processExplorationOutcomes({
      zone, zoneId:zone.id, zoneFamilies:links.filter(l => l.zoneId === zone.id),
      selectedTier:tier, zoneTiers:zone.explorationTiers, explorationProgress:{percent:100},
      spawnMods:{global:1, byFamily:new Map()}, combatPrep:{resources:{}, potionPool:[]},
      hpState:{}, undiscoveredNeighbors:[], cachedZoneEvents:[], cachedWorldEvents:[], ...events,
    }, [{turnOccurred:1, type}]);
    assert.equal(result.events.length, 1);
    assert.equal(result.events[0].type, type);
    return {result, seed, draws};
  } finally {
    Math.random = original;
  }
}

// The family that a journey tracks comes in with the events.
export async function discover(zone, tier, start, events) {
  const {result, seed, draws} = await outcome('encounter_site', zone, tier, false, start, events);
  assert.equal(result.pendingSites.length, 1);
  const row = result.pendingSites[0];
  const family = families.findIndex(f => f.id === row.mobFamilyId);
  const size = sizes.indexOf(row.size);
  const slots = row.mobs.map((m,i) => {
    assert.equal(m.slot, i);
    assert.equal(m.status, 'alive');
    const id = mobs.findIndex(t => t.id === m.mobTemplateId);
    assert.equal(mobs[id].zoneId, zones[zone].id);
    assert.ok(mobs[id].explorationTier <= tier);
    assert.equal(members.find(x => x.mobTemplateId === m.mobTemplateId).mobFamilyId, row.mobFamilyId);
    const role = ['trash','elite','mini_boss'].indexOf(m.role);
    const prefix = keys.indexOf(m.prefix);
    assert.ok(role >= 0 && prefix >= 0);
    return [id, role, prefix, m.room];
  });
  const rooms = slots.at(-1)[3];
  assert.equal(draws.length, 2 + rooms + 4*slots.length + (size === 2 ? 2 : 0));
  return {family, size, slots, seed, draws};
}

export async function event(zone, available, start) {
  const {result, seed, draws} = await outcome('event_discovery', zone, 1, available, start);
  assert.equal(draws.length, 2);
  const hit = draws[0] < 0.05;
  assert.deepEqual(state.query, hit ? {where:{status:{in:['waiting','in_progress']}}} : null);
  assert.equal(state.lookup, hit && available);
  const details = result.events[0].details;
  if (state.mob) {
    const id = mobs.findIndex(m => m.id === state.mob);
    assert.ok(mobs[id].isBoss);
    assert.equal(details.bossMobName, mobs[id].name);
    return [10 + id, seed];
  }
  const code = titles.indexOf(details.eventTitle);
  assert.ok(code >= 0);
  return [code, seed];
}
