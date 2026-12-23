// Run only in the offline test harness. Extract the pinned seed and service
// functions in memory. No production imports, database or random UUIDs.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {revision} from '../../inventory/pinned.mjs';

const [probe, game = fileURLToPath(new URL('../../game/', import.meta.url))] = process.argv.slice(2);
if (!probe || process.argv.length > 4) throw Error('Usage: node realm/checks/atlas_replay.mjs PROBE|--reference-only [GAME]');
const read = path => execFileSync('git', ['-C', game, 'show', revision + ':' + path], {
  encoding:'utf8', env:{...process.env, GIT_NO_LAZY_FETCH:'1', GIT_ALLOW_PROTOCOL:'none'},
});
const service = name => read('apps/api/src/services/' + name + '.ts');
function section(text, start, end) {
  const i = text.indexOf(start);
  const j = end ? text.indexOf(end, i + start.length) : text.length;
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}
// Keep the original functions intact. Supply only their exercised imports.
function bind(source, deps, names) {
  const code = stripTypeScriptTypes(source.replace(/^export /gm, ''));
  return compileFunction('"use strict";\n' + code + '\nreturn {' + names + '}', Object.keys(deps))(...Object.values(deps));
}
const seed = read('packages/database/prisma/seed.ts');
const {zones, rows} = bind(
  section(seed, 'const explorationTiers =', 'const zonesWithFlavor') +
  section(seed, 'const pairs:', 'await p.zoneConnection.createMany'), {
    IDS:{zones:new Proxy({}, {get:(_, key) => key})}, randomUUID:() => 'unused',
  }, 'zones, rows');
assert.equal(zones.length, 11);
assert.equal(rows.length, 20);
const ids = zones.map(z => z.id);
assert.equal(new Set(ids).size, ids.length);
assert.deepEqual(zones.filter(z => z.isStarter), [zones[0]]);
const index = id => {
  if (id === null) return ids.length;
  assert.ok(ids.includes(id), String(id));
  return ids.indexOf(id);
};
const bits = list => list.reduce((m, id) => m | (1 << index(id)), 0);
const outgoing = id => rows.filter(r => r.fromId === id);
const edge = (fromId, toId) => outgoing(fromId).find(r => r.toId === toId);
const all = bits(ids);
const requests = [], responses = [], counts = {};
function record(args, fields) {
  requests.push(args.join(' '));
  responses.push((Array.isArray(fields) ? ['OK', ...fields] : ['ERR', fields]).join('\t'));
  counts[args[0]] = (counts[args[0]] ?? 0) + 1;
}
function floatBits(value) {
  const data = Buffer.alloc(8);
  data.writeDoubleLE(value);
  return data.readBigUInt64LE();
}
for (const [i,z] of zones.entries()) {
  record([1,i], [z.name, z.description, +(z.zoneType === 'town'), z.difficulty, z.travelCost,
    z.turnsToExplore ?? 0, floatBits(z.zoneExitChance ?? 0), z.maxCraftingLevel ?? 0,
    bits(outgoing(z.id).map(r => r.toId))]);
}
for (const i of [...ids.keys(), 11, 0xffffffff]) {
  for (const j of [...ids.keys(), 11, 0xffffffff]) {
    record([2,i,j], [edge(ids[i],ids[j])?.explorationThreshold ?? 101]);
  }
}

// Enumerate reachable discovery sets by finding one path or visiting a
// discovered town. This does not assume the native parent representation.
const masks = new Set([1 | bits(outgoing(ids[0]).map(r => r.toId))]);
for (const mask of masks) {
  for (const [i,z] of zones.entries()) {
    if (!(mask & (1 << i))) continue;
    const neighbors = outgoing(z.id).map(r => r.toId);
    if (z.zoneType === 'town') masks.add(mask | bits(neighbors));
    else if (z.zoneExitChance) for (const id of neighbors) masks.add(mask | bits([id]));
  }
}
assert.ok(masks.has(all));
for (let mask = 0; mask <= all + 1; mask++) record([5,mask], [+masks.has(mask)]);

let state;
const noop = () => {};
const list = () => [];
const identity = x => x;
const prisma = {
  player:{
    findUniqueOrThrow:() => ({...state.player}),
    update:({data}) => Object.assign(state.player, data),
  },
  zone:{
    findUniqueOrThrow:({where}) => zones[index(where.id)],
    findMany:({where}) => zones.filter(z => where.id.in.includes(z.id)),
  },
  zoneConnection:{
    findUnique:({where:{fromId_toId:r}}) => edge(r.fromId, r.toId),
    findMany:({where}) => outgoing(where.fromId).map(r => ({...r, toZone:zones[index(r.toId)]})),
  },
  playerZoneDiscovery:{
    findUnique:({where:{playerId_zoneId:r}}) => state.known.has(r.zoneId) ? r : null,
    findMany:() => [...state.known].map(zoneId => ({zoneId})),
    createMany:({data}) => data.forEach(r => state.known.add(r.zoneId)),
  },
  turnBank:{findUnique:() => ({currentTurns:state.available, lastRegenAt:new Date(0)})},
  $transaction:run => run(prisma), mobFamilyMember:{findMany:list}, activityLog:{createMany:noop},
};
const discovery = bind(section(service('zoneDiscoveryService'), 'export async function discoverZonesFromTown'),
  {prisma, invalidateZoneIdCache:noop},
  'discoverZonesFromTown, discoverZone, respawnToHomeTown, getUndiscoveredNeighborZones');
class AppError extends Error {
  constructor(status, message, code) { super(message); this.code = code; }
}
// Script the combat boundary only. The route still chooses when to pay,
// when to request a tape and where to send a fleeing or knocked-out player.
const {travelToZone} = bind(section(service('zoneRoutesService'), 'export async function travelToZone'), {
  ...discovery, prisma, AppError, travelSchema:{parse:identity}, routeJson:identity,
  getHpState:() => ({isRecovering:!state.ready, currentHp:50, maxHp:100}),
  checkActivityLockout:noop, assertNotOverEncumbered:noop, invalidateZoneIdCache:noop,
  getPlayerGuildModifiers:() => ({travelCostReduction:0}),
  spendWithTaxTx:(_, player, cost) => {
    if (cost > state.available) throw new AppError(400, 'short', 'INSUFFICIENT_TURNS');
    state.available -= cost;
    return {turnSpend:{spent:cost}};
  },
  refundPlayerTurns:(_, amount) => { state.available += amount; },
  simulateTravelAmbushes:turns => {
    assert.equal(state.draws, 0);
    state.draws = turns;
    return state.outcome ? [{turnOccurred:state.turn}] : [];
  },
  getCachedMobTemplatesByZone:() => [{}], getExplorationPercent:() => ({percent:0}),
  getActiveEventsForZone:list, getActiveWorldWideEvents:list,
  preparePlayerForCombat:() => ({progression:{attributes:{}}, resources:{}, potionPool:[]}),
  filterAndWeightMobsByTier:identity, pickWeighted:items => items[0], toMobTemplate:identity,
  applyMobPrefix:identity, rollMobPrefix:noop, rollNormalExplorationMobRole:noop,
  applyEncounterRoleModifiers:identity, formatEncounterMobDisplayName:noop, buildPlayerCombatStats:noop,
  applyGuildCombatModifiers:noop, buildPlayerTemplateCombatant:noop, mobToTemplateCombatant:noop,
  buildPveCombatOptions:noop, runTemplateCombat:() => ({outcome:'defeat', potionsConsumed:[], log:[]}),
  degradeEquippedDurability:list, resolveExplorationDurabilityMultiplier:noop,
  calculateFleeWithGold:() => ({outcome:state.outcome === 2 ? 'knockout' : 'flee', remainingHp:1}),
  enterRecoveringState:() => { state.recovering = true; },
  buildCombatLogResult:noop, mapTemplateCombatLog:noop, trackAchievements:noop, trackProgress:noop,
  setAllResources:noop, deductConsumedPotions:noop, buildStateUpdates:() => ({}),
  mergeLootIntoStateUpdates:noop, taxInfoFromResult:noop,
}, 'travelToZone');

const knownSet = mask => new Set(ids.filter((_,i) => mask & (1 << i)));
async function travel(origin, previous, home, mask, target, ready = 1, available = 600, turn = 0, outcome = 0) {
  const args = [3,origin,previous,home,mask,target,ready,available,turn,outcome];
  const player = {currentZoneId:ids[origin], lastTravelledFromZoneId:ids[previous] ?? null, homeTownId:ids[home]};
  state = {player:{...player}, known:knownSet(mask), available, ready, draws:0, turn, outcome, recovering:false};
  try {
    const r = await travelToZone({player:{playerId:'test'}, body:{zoneId:ids[target]}});
    const p = state.player;
    assert.equal(r.aborted, !!outcome);
    assert.equal(state.recovering, outcome === 2);
    assert.equal(state.available, available - r.travelCost + r.refundedTurns);
    assert.equal(r.zone.id, p.currentZoneId);
    record(args, [r.travelCost, +r.breadcrumbReturn, state.draws, index(p.currentZoneId),
      index(p.lastTravelledFromZoneId), index(p.homeTownId), bits([...state.known]), r.refundedTurns]);
    return r.travelCost;
  } catch (e) {
    if (!(e instanceof AppError)) throw e;
    assert.deepEqual(state.player, player);
    assert.equal(state.available, available);
    assert.equal(state.draws, 0);
    record(args, e.code);
    return null;
  }
}

for (const [i,z] of zones.entries()) {
  const home = i >= 7 ? 7 : 0;
  for (const j of ids.keys()) {
    const fare = await travel(i,11,home,all,j);
    if (!edge(z.id,ids[j])) { assert.equal(fare,null); continue; }
    assert.ok(fare > 0);
    await travel(i,11,home,all,j,1,fare-1);
    if (fare !== 600) await travel(i,11,home,all,j,1,fare);
    const lastTown = zones[j].zoneType === 'town' ? j : home;
    assert.equal(await travel(i,j,lastTown,all,j,1,0),0);
    await travel(i,j,lastTown,all,j,0,0);
    if (z.zoneType === 'town') continue;
    for (const turn of [1,fare/2,fare]) {
      for (const outcome of [1,2]) await travel(i,11,home,all,j,1,fare,turn,outcome);
    }
  }
}
await travel(1,0,0,3,2);
await travel(6,2,0,71,7);
await travel(6,2,0,199,7);
await travel(6,2,0,199,7,1,250,42,1);
await travel(6,2,0,199,7,1,250,42,2);
await travel(6,7,7,967,7,1,0);
await travel(7,6,7,967,6,1,0);

const start = service('exploration/startRouteService');
const {calculateExplorationPercent, getScaledZoneExitChance, randomIntInclusive} = bind(
  section(service('zoneExplorationService'), 'export function calculateExplorationPercent', 'export async function') +
  section(read('packages/shared/src/constants/gameConstants.ts'),
    'export const EXPLORATION_CONSTANTS', 'export const EXPLORATION_TRACKING_CONSTANTS') +
  section(read('packages/game-engine/src/exploration/zoneExitScaling.ts'), 'export function getScaledZoneExitChance') +
  section(service('exploration/helpers'), 'export function randomIntInclusive', 'export function getNodeSizeName'),
  {Math:{min:Math.min, floor:Math.floor, random() {
    state.draws++;
    state.word = (Math.imul(state.word,1664525) + 1013904223) >>> 0;
    return state.word / 2**32;
  }}}, 'calculateExplorationPercent, getScaledZoneExitChance, randomIntInclusive');
const {processExplorationOutcomes, rates, finish} = bind(
  section(service('explorationOutcomeService'), 'export async function processExplorationOutcomes') +
  '\nfunction rates(zone, undiscoveredNeighbors, explorationProgress) {\n' +
  section(start, 'const rawExitChance =', '// Pre-fetch connection thresholds') +
  'return [rawExitChance, effectiveExitChance];\n}\n' +
  'async function finish(body, explorationBefore, explorationAfter, undiscoveredNeighbors, thresholdByToId, events) {\n' +
  'const zoneExitDiscovered = events.length > 0, effectiveTurns = 1;\n' +
  section(start, 'const zoneJustFullyExplored =', 'const refundAmount =') + '\n}',
  {randomIntInclusive, ...discovery, getScaledZoneExitChance, broadcastZoneDiscoveryActivity:async () => {},
    playerId:'test', input:{player:{username:'test'}}}, 'processExplorationOutcomes, rates, finish');

async function explore(i, before, after, mask, seed) {
  const trigger = seed !== undefined;
  state = {known:knownSet(mask), word:seed ?? 0, draws:0};
  const zone = zones[i];
  const progress = n => ({percent:calculateExplorationPercent(n, zone.turnsToExplore ?? null)});
  const departure = progress(before);
  const hidden = await discovery.getUndiscoveredNeighborZones('test', zone.id);
  const gates = new Map(outgoing(zone.id).map(r => [r.toId,r.explorationThreshold]));
  const [base, chance] = rates(zone, hidden, departure);
  const eligible = hidden.filter(n => gates.get(n.id) <= departure.percent);
  // Feed an isolated trigger even before a threshold. The original service
  // must leave the selection cursor alone when no choice qualifies.
  const result = await processExplorationOutcomes({
    playerId:'test', zoneId:zone.id, hpState:{currentHp:50}, combatPrep:{resources:{}, potionPool:[]},
    explorationProgress:departure, undiscoveredNeighbors:hidden, thresholdByToId:gates,
  }, trigger ? [{turnOccurred:1,type:'zone_exit'}] : []);
  assert.equal(result.zoneExitDiscovered, trigger && eligible.length > 0);
  assert.equal(state.draws, +result.zoneExitDiscovered);
  const selected = bits([...state.known]);
  await finish({zoneId:zone.id}, departure, progress(after), hidden, gates, result.events);
  const final = bits([...state.known]);
  assert.ok(masks.has(selected) && masks.has(final));
  const args = [4,i,before,after,mask];
  if (trigger) args.push(seed);
  record(args, [floatBits(departure.percent),floatBits(base ?? 0),
    floatBits(chance ?? 0),bits(eligible.map(n => n.id)),selected,state.word,final]);
}

for (const [i,z] of zones.entries()) {
  if (z.zoneType === 'town') continue;
  const full = z.turnsToExplore;
  const points = new Set([0,full/2-1,full/2,full/2+1,full*3/4,full-1,full]);
  const adjacent = bits(outgoing(z.id).map(r => r.toId));
  for (const r of outgoing(z.id)) {
    if (!r.explorationThreshold) continue;
    const at = full * r.explorationThreshold / 100;
    points.add(at-1).add(at).add(at+1);
  }
  // Exercise each distinct local subset without repeating unrelated branches.
  const seen = new Set();
  for (const mask of masks) {
    if (!(mask & (1 << i)) || seen.has(mask & adjacent)) continue;
    seen.add(mask & adjacent);
    for (const before of points) {
      // The middle two seeds advance to the words just below and at 0.5.
      for (const seed of [0,2801121056,2782269413,0xffffffff]) await explore(i,before,before+1,mask,seed);
    }
    await explore(i,full-1,full,mask);
    await explore(i,full,full+1,mask);
    await explore(i,full-1,full-1,mask,0);
    await explore(i,full-1,full+1,mask,0);
  }
}

assert.equal(new Set(requests).size, requests.length);
const input = requests.join('\n') + '\n', expected = responses.join('\n') + '\n';
if (probe !== '--reference-only') {
  const actual = execFileSync(probe, [], {input, encoding:'utf8', env:{}, timeout:60000, maxBuffer:4*1024**2});
  const lines = actual.split('\n');
  for (const [i,want] of responses.entries()) {
    assert.equal(lines[i], want, 'row ' + (i+1) + ' request [' + requests[i] + ']');
  }
  assert.equal(lines.length,responses.length+1);
  assert.equal(lines.at(-1),'');
}
const sha256 = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({revision, rows:requests.length, counts, reachableMasks:masks.size,
  input_sha256:sha256(input), output_sha256:sha256(expected)}));
