// Node 24, serial, offline. All game code comes from pinned Git objects.
// The port-specific wire format and HTTP transport live in world_compare.py.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {revision, pinned, shared} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const game = fileURLToPath(new URL('../../game/', import.meta.url));
assert.equal(process.argv.length, 2);

// Give all seed modules the same stable IDS paths before capturing templates.
const relics = await (await import('./relics-reference.mjs')).fixture(game);
const land = await import('./land-reference.mjs');
const harvest = await import('./harvest-reference.mjs');
const places = await import('./places-reference.mjs');
const frontier = await import('./frontier-reference.mjs');
const {withPrefix, keys} = await import('../../prefixes/game.mjs');

const {zones, rows, mobs} = land;
assert.deepEqual(zones.map(z => z.id), relics.zones);
for (const other of [harvest, frontier]) assert.deepEqual(other.mobs.map(m => m.id), mobs.map(m => m.id));
const resourceRows = rows => rows.map(({id, ...template}) => template);
assert.deepEqual(resourceRows(land.resources), resourceRows(harvest.resources));

const source = pinned(game, {
  shared, types:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
}, {});
const constants = await import(source.urls.shared);
const types = await import(source.urls.types);
source.close();

const read = path => execFileSync('git', ['-C', game, 'show', revision + ':' + path + '.ts'], {encoding:'utf8'});
const service = name => read('apps/api/src/services/' + name);
const engine = name => read('packages/game-engine/src/' + name);
function section(text, start, end) {
  const i = text.indexOf(start), j = end ? text.indexOf(end, i + start.length) : text.length;
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}
function bind(text, deps, names) {
  const code = stripTypeScriptTypes(text.replace(/^[ \t]*export /gm, ''));
  return compileFunction('"use strict";\n' + code + '\nreturn {' + names + '}',
    Object.keys(deps))(...Object.values(deps));
}

const epoch = 1700000000000;
const {xpForLevel, levelFromXp, characterLevelFromXp, applyXpGain, calculateCharacterXpGain, calculateFleeResult} =
  bind(section(engine('skills/xpCalculator'), 'const MS_PER_HOUR') +
    section(engine('hp/fleeMechanics'), 'export interface FleeInput'),
  {...constants, ...types},
  'xpForLevel, levelFromXp, characterLevelFromXp, applyXpGain, calculateCharacterXpGain, calculateFleeResult');

const ids = zones.map(z => z.id);
const index = id => id === null ? 11 : ids.indexOf(id);
const outgoing = z => rows.filter(r => r.fromId === ids[z]);
const town = z => zones[z].zoneType === 'town';
const remote = places.wild.filter(z => z !== 1);
const skills = ['mining','woodcutting','foraging'];
const skill = level => ({xp:xpForLevel(level), window:0, reset_at:epoch, points:level-1});
const noop = () => {};
const identity = x => x;
const next = seed => (Math.imul(seed, 1664525) + 1013904223) >>> 0;
const base = 100000000;
const itemKey = i => {
  assert.ok(i >= 0 && i < 88);
  return i < 12 ? [14,15,16,17,18,1,2,3,4,5,6,9][i] : base + i - 12;
};

// State is sparse. The Python adapter fills untouched PR5 fields from supplies().
// All windows start at the frozen clock. No boosts, gear, potions or tax.
function start(zone, previous, seed, {level=100, hp=125, stamina=103, mana=5, turns=64000,
  known=2047, home=zone >= 7 || previous === 7 ? 7 : 0, progress=0, legacy=false} = {}) {
  const tracks = Array(11).fill(0);
  tracks[1] = 20000;
  if (!town(zone) && zone !== 1) tracks[zone] = progress;
  return {zone, previous, home, known, tracks, legacy, seed, rev:37, hp, stamina, mana, turns,
    gold:119, character_xp:192, attributes:1, recovery:0, melee:skill(level), skills:skills.map(() => skill(100)),
    next_id:3, recent:0, entries:{}, stock:{}, spots:[], sites:[]};
}

function grant(s, key, n) {
  if (n) s.stock[key] = (s.stock[key] ?? 0) + n;
  // Unlimited-space harvest and cache helpers are valid only while every
  // rolled grant fits. Fail loudly if a campaign ever needs PR8 overflow.
  const slots = Object.entries(s.stock).reduce((sum,[k,q]) =>
    sum + ((k >= 19 && k < base) || k >= base + 88 ? q : 1), 0);
  assert.ok(slots <= 24);
}
function award(s, name, raw) {
  const row = name === 'melee' ? s.melee : s.skills[skills.indexOf(name)];
  const level = levelFromXp(row.xp);
  const {xpAfterEfficiency:gain, newLevel} = applyXpGain(row.xp, level, row.window, raw, name);
  row.xp += gain;
  row.window += gain;
  row.points += (newLevel - level) * constants.SKILL_POINT_CONSTANTS.POINTS_PER_LEVEL;
  const character = calculateCharacterXpGain(gain);
  const before = characterLevelFromXp(s.character_xp);
  s.character_xp += character;
  s.attributes += characterLevelFromXp(s.character_xp) - before;
  return [gain,character];
}
function report(s, to, offered, tier) {
  const before = s.tracks[s.zone];
  return {at:epoch, from:s.zone, to, offered, spent:offered, tier, before, after:before,
    level:levelFromXp(s.melee.xp), start_hp:s.hp, skill_xp:0, character_xp:0, lost:0, drops:[], events:[]};
}
function credit(s, t, key, n) {
  grant(s, key, n);
  const row = t.drops.find(d => d[0] === key);
  if (row) row[1] += n;
  else t.drops.push([key,n]);
}
function finish(s, t, known) {
  t.end = s.zone;
  t.end_hp = s.hp;
  t.revealed = s.known ^ known;
  s.stamina = Math.floor(s.stamina);
  s.mana = Math.floor(s.mana);
}

const hits = {player:0, mob:0, combatDraws:0};
async function combat(s, t, turn, target) {
  const direct = target !== undefined;
  let mob, prefix, elite = 0;
  if (direct) {
    mob = target;
    assert.equal(mobs[mob].zoneId, ids[s.zone]);
    assert.ok(!s.entries[mob]); // fresh direct fights, no persisted enemy roll
    s.seed = next(s.seed);
    prefix = withPrefix(pick => keys.indexOf(pick(mobs[mob], s.seed / 2**32).mobPrefix));
    s.hunt = [epoch,mob,prefix,s.hp,s.stamina,s.mana,t.level,0,s.seed,s.gold];
  } else {
    [mob,prefix,elite,s.seed] = land.encounter(t.from, t.before, t.tier || null, s.seed);
  }
  const {out} = direct
    ? frontier.trace(6,mob,prefix,s.hp,s.stamina,s.mana,t.level,0,s.seed,0)
    : frontier.trace(7,mob,prefix,elite,s.hp,s.stamina,s.mana,t.level,s.seed,0);
  const [outcome,rounds,draws,end,hp,stamina,mana,enemy,maximum,xp] = out;
  hits.player += out.at(-2);
  hits.mob += out.at(-1);
  hits.combatDraws += draws;
  s.seed = end;
  const row = s.entries[mob] ??= {hp:0, maximum:0, damaged_at:0, mask:0, kills:Array(11).fill(0)};
  row.mask |= 1 << prefix;
  let loss;
  if (!direct || outcome !== 3) {
    Object.assign(s, {hp,stamina,mana});
    if (outcome === 1) {
      row.kills[prefix]++;
      const [word, ...items] = await harvest.drops(mob, s.seed);
      s.seed = word;
      for (let i=0; i<items.length; i+=2) credit(s,t,itemKey(items[i]),items[i+1]);
      const [skill,character] = award(s,'melee',xp);
      t.skill_xp += skill;
      t.character_xp += character;
    } else {
      s.seed = next(s.seed);
      loss = calculateFleeResult({evasionLevel:0,mobLevel:mobs[mob].level,maxHp:125,currentGold:s.gold},
        s.seed / 2**32);
      s.hp = loss.remainingHp;
      s.gold -= loss.goldLost;
      s.recovery = loss.recoveryCost ?? 0;
      t.lost = loss.goldLost;
      if ((direct || t.tier) && enemy > 0 && enemy < maximum) {
        Object.assign(row, {hp:enemy,maximum,damaged_at:epoch});
      }
    }
  }
  if (direct) {
    s.hunt.push(t.skill_xp,t.character_xp,0);
    s.recent |= 2;
  } else {
    const result = loss ? {knockout:2,wounded_escape:3,clean_escape:4}[loss.outcome] : 1;
    t.events.push([1,turn,mob,prefix,elite,result,rounds,s.hp]);
  }
  return loss;
}

// In-memory zone relations, as in atlas_replay. Discovery, travel checks,
// fares, both refund branches and the final position writes are service code.
class AppError extends Error {
  constructor(status, message, code) { super(message); this.code = code; }
}
function routes(s, t) {
  const prisma = {
    $transaction:fn => fn(prisma),
    player:{
      findUniqueOrThrow:() => ({currentZoneId:ids[s.zone], homeTownId:ids[s.home],
        lastTravelledFromZoneId:ids[s.previous] ?? null}),
      update:({data}) => {
        if ('currentZoneId' in data) s.zone = index(data.currentZoneId);
        if ('homeTownId' in data) s.home = index(data.homeTownId);
        if ('lastTravelledFromZoneId' in data) s.previous = index(data.lastTravelledFromZoneId);
      },
    },
    zone:{
      findUniqueOrThrow:({where}) => zones[index(where.id)],
      findMany:({where}) => zones.filter(z => where.id.in.includes(z.id)),
    },
    zoneConnection:{
      findUnique:({where:{fromId_toId:r}}) => outgoing(index(r.fromId)).find(e => e.toId === r.toId),
      findMany:({where}) => outgoing(index(where.fromId)).map(e => ({...e,toZone:zones[index(e.toId)]})),
    },
    playerZoneDiscovery:{
      findUnique:({where:{playerId_zoneId:r}}) => s.known & (1 << index(r.zoneId)) ? r : null,
      findMany:() => ids.filter((_,i) => s.known & (1 << i)).map(zoneId => ({zoneId})),
      createMany:({data}) => data.forEach(r => { s.known |= 1 << index(r.zoneId); }),
    },
    turnBank:{findUnique:() => ({currentTurns:s.turns,lastRegenAt:new Date(epoch)})},
  };
  return {prisma, getHpState:() => ({isRecovering:!!s.recovery,currentHp:s.hp,maxHp:125}),
    spendWithTaxTx:(_, player, spent) => {
      if (s.turns < spent) throw new AppError(400,'short','INSUFFICIENT_TURNS');
      s.turns -= spent;
      return {turnSpend:{spent}};
    },
    refundPlayerTurns:(_, amount) => { s.turns += amount; },
    simulateTravelAmbushes:fare => {
      const [word,...turns] = land.travel(fare,s.seed);
      s.seed = word;
      return turns.map(turnOccurred => ({turnOccurred}));
    },
    resolve:turn => combat(s,t,turn),
    random:() => (s.seed = next(s.seed)) / 2**32,
  };
}

const route = service('zoneRoutesService');
const defeated = section(route, "if (fleeResult.outcome === 'knockout')", '// Single deduction point');
const escaped = section(defeated, '// Fled — abort travel');
// Substitute the original component composition above for the combat block.
// Omit presentation, logs, achievements, online effects and empty bag overflow.
const travelCode = [
  section(route,'export async function travelToZone','const [combatPrep,'),
  `let ambushAbort, currentHp;
   for (const ambush of ambushes) {
     const fleeResult = await resolve(ambush.turnOccurred);
     if (!fleeResult) { ambushKillCount++; } else {`,
  section(defeated,"if (fleeResult.outcome === 'knockout')",'pendingTravelCombatLogs.push'),
  section(defeated,'const refundAmount =','// Fled — abort travel'),
  section(escaped,'const refundAmount ='),
  section(route,'const travelStateFields:'),
].join('\n');
const startRoute = service('exploration/startRouteService');
const makeRoutes = bind(`
  function create({prisma,getHpState,spendWithTaxTx,refundPlayerTurns,simulateTravelAmbushes,resolve,random}) {
    const Math = Object.create(realMath, {random:{value:random}});
    ${section(service('zoneDiscoveryService'),'export async function discoverZonesFromTown')}
    ${travelCode}
    ${section(service('zoneExplorationService'),'export function calculateExplorationPercent','export async function')}
    ${section(service('exploration/helpers'),'export function randomIntInclusive','export function getNodeSizeName')}
    ${section(service('explorationOutcomeService'),'export async function processExplorationOutcomes')}
    async function complete(body, explorationBefore, explorationAfter, undiscoveredNeighbors, thresholdByToId,
      events, effectiveTurns, abortedAtTurn) {
      const playerId = 'fixture', input = {player:{}}, zoneExitDiscovered = events.length > 0, aborted = !!abortedAtTurn;
      ${section(startRoute,'const zoneJustFullyExplored =','// --- Persist all results ---')}
      return refundAmount;
    }
    return {travelToZone, getUndiscoveredNeighborZones, calculateExplorationPercent,
      processExplorationOutcomes, complete, respawnToHomeTown};
  }`, {
    realMath:Math, AppError, travelSchema:{parse:identity}, routeJson:identity, checkActivityLockout:noop,
    assertNotOverEncumbered:noop, invalidateZoneIdCache:noop, getPlayerGuildModifiers:() => ({travelCostReduction:0}),
    buildStateUpdates:() => ({}), mergeLootIntoStateUpdates:noop, taxInfoFromResult:noop,
    trackProgress:noop, trackAchievements:noop, enterRecoveringState:noop, broadcastZoneDiscoveryActivity:async () => {},
  }, 'create').create;

async function travel(s, destination) {
  const {known,turns} = s;
  const t = report(s,destination,0,0);
  const api = makeRoutes(routes(s,t));
  const result = await api.travelToZone({player:{playerId:'fixture'},body:{zoneId:ids[destination]}});
  t.offered = result.travelCost;
  t.spent = turns - s.turns;
  assert.equal(t.spent, t.offered - result.refundedTurns);
  assert.equal(result.aborted, t.events.some(e => e[5] !== 1));
  assert.equal(index(result.zone.id), s.zone);
  finish(s,t,known);
  s.legacy = false;
  s.trip = t;
}

async function explore(s, turns, tier) {
  const {zone,known} = s;
  const t = report(s,zone,turns,tier);
  const api = makeRoutes(routes(s,t));
  const zoneId = ids[zone], playerId = 'fixture';
  const hidden = await api.getUndiscoveredNeighborZones(playerId, zoneId);
  const gates = new Map(outgoing(zone).map(r => [r.toId,r.explorationThreshold]));
  const percent = n => ({percent:api.calculateExplorationPercent(n,zones[zone].turnsToExplore)});
  const [word,,...tape] = land.roll(zone,t.before,known,false,turns,s.seed);
  s.seed = word;
  s.turns -= turns;
  let abort = 0;
  for (const [i,flags] of tape.entries()) {
    const turn = i+1;
    if (flags & 1 && await combat(s,t,turn)) {
      abort = turn;
      if (s.recovery) await api.respawnToHomeTown(playerId);
      break;
    }
    if (flags & 2) {
      const {family,size,slots,seed} = await places.discover(zone,tier,s.seed);
      const id = s.next_id++;
      s.seed = seed;
      s.sites.push([id,zone,epoch,family,size,slots.length,...slots.flat()]);
      t.events.push([3,turn,id,family,size,slots.length]);
    }
    if (flags & 4) {
      const [resource,capacity,seed] = await land.node(zone,s.seed);
      const id = s.next_id++;
      s.seed = seed;
      s.spots.push([id,resource,epoch,capacity,0]);
      t.events.push([2,turn,id,resource,capacity]);
    }
    if (flags & 8) {
      const [family,seed] = relics.family(zone,s.seed);
      s.seed = seed;
      t.events.push([4,turn,family]);
    }
    if (flags & 16) {
      const prior = s.known;
      await api.processExplorationOutcomes({playerId,zoneId,hpState:{currentHp:s.hp},
        combatPrep:{resources:{},potionPool:[]}, explorationProgress:percent(t.before),
        undiscoveredNeighbors:hidden, thresholdByToId:gates}, [{type:'zone_exit',turnOccurred:turn}]);
      if (prior !== s.known) t.events.push([5,turn,s.known ^ prior]);
    }
    if (flags & 32) {
      const [code,seed] = await places.event(zone,true,s.seed);
      s.seed = seed;
      t.events.push([6,turn,code]);
    }
  }
  t.spent = abort || turns;
  [,t.after] = await land.advance(zone,t.before,tier,t.spent);
  s.tracks[zone] = t.after;
  const prior = s.known;
  // The outcome service removed any rolled exit from hidden. Combine all
  // further automatic discoveries into one local mask at the offered turn.
  const refunded = await api.complete({zoneId},percent(t.before),percent(t.after),hidden,gates,[],turns,abort);
  assert.equal(refunded, turns - t.spent);
  if (s.known !== prior) t.events.push([5,turns,s.known ^ prior]);
  for (const [kind,,family] of t.events) {
    if (kind !== 4) continue;
    const loot = await relics.open(zone,family,0,s.seed);
    assert.equal(loot.pending.length, 0);
    s.seed = loot.seed;
    for (const gem of loot.credited) credit(s,t,gem < 3 ? 11+gem : base+76+gem-3,1);
    if (loot.code) {
      assert.ok(loot.stored);
      const offset = (loot.code-1)*5 + loot.rarity-1;
      credit(s,t,offset < 20 ? 19+offset : base+88+offset-20,1);
    }
  }
  finish(s,t,known);
  s.recent |= 1;
  s.journey = t;
}

async function gather(s, node, turns) {
  const spot = s.spots.find(row => row[0] === node);
  const [,id,at,remaining,decayed] = spot;
  const resource = harvest.resources[id];
  const name = resource.skillRequired;
  const level = levelFromXp(s.skills[skills.indexOf(name)].xp);
  const result = await harvest.gather(id,remaining,decayed,at,epoch,s.zone,turns,level,0,s.seed);
  if (typeof result === 'string') throw new AppError(400,result,result);
  const [left,decay,,spent,quantity,gems,xp,seed] = result;
  s.turns -= spent;
  s.seed = seed;
  if (left) spot.splice(3,2,left,decay);
  else s.spots.splice(s.spots.indexOf(spot),1);
  award(s,name,xp);
  const key = label => itemKey(harvest.items.findIndex(t => t.name === label));
  grant(s,key(resource.resourceType),quantity);
  grant(s,key(relics.rawName(resource)),gems);
}

async function fight(s,mob) {
  const t = report(s,s.zone,50,0);
  s.turns -= 50;
  await combat(s,t,1,mob);
  if (s.recovery) await makeRoutes(routes(s,t)).respawnToHomeTown('fixture');
}

const games = [];
function campaign(group, initial) {
  const s = structuredClone(initial);
  const steps = [];
  games.push({group,initial,steps});
  function record(action, fields, code=null) {
    const form = {rev:s.rev - Number(code === 'STALE_FORM'), ...fields};
    if (!code) {
      s.rev++;
      assert.ok(s.turns >= 0);
    }
    steps.push({action,form,code,stored:code ? null : structuredClone(s)});
  }
  async function submit(action, form, run, expected=null) {
    const before = structuredClone(s);
    let code = null;
    try {
      await run();
    } catch (error) {
      if (!(error instanceof AppError)) throw error;
      code = error.code;
      assert.deepEqual(s,before);
    }
    assert.equal(code,expected,group);
    record(action,form,code);
  }
  return {
    s, record,
    go(destination, expected) {
      return submit('travel',{destination},() => travel(s,destination),expected);
    },
    async explore(turns=150, tier=1) {
      await explore(s,turns,tier);
      record('explore',{turns,tier});
    },
    gather(node, turns, expected) {
      return submit('gather',{node,turns},() => gather(s,node,turns),expected);
    },
  };
}

// A leaf's only valid previous location is its sole neighbor. A cleared
// breadcrumb is legal only at home. Exercise every possible paid direction,
// including every reverse, as well as all twenty free first departures.
for (const {fromId,toId} of rows) {
  const from = index(fromId), to = index(toId);
  const free = campaign('return-'+from+'-'+to,start(from,to,17,{turns:0}));
  await free.go(to);
  await free.go(from);
  const previous = town(from) ? 11 : outgoing(from).map(e => index(e.toId)).find(i => i !== to);
  if (previous === undefined) continue;
  const fare = zones[town(from) ? to : from].travelCost;
  const short = campaign('short-'+from+'-'+to,start(from,previous,17,{turns:fare-1}));
  await short.go(to,'INSUFFICIENT_TURNS');
  for (const level of town(from) ? [100] : [100,9,1]) {
    const seed = level === 100 ? 123 : level === 9 ? 795 : 0;
    const c = campaign('paid-'+from+'-'+to+'-'+level,start(from,previous,seed,
      {level,hp:level === 1 ? 1 : 125,turns:fare,progress:level === 9 ? 32000 : 0}));
    await c.go(to);
    if (c.s.recovery) await c.go(index(outgoing(c.s.zone)[0].toId),'IS_RECOVERING');
    else if (c.s.zone === to) await c.go(from);
    else await c.go(previous);
  }
}

// Supplemental fixed seeds cover no ambush, both escape qualities, KO and
// a KO on turn 50. PR5 opens the world for the first remote departure.
for (const seed of [0,4,5,6,137]) {
  const c = campaign('upgrade-'+seed,start(1,0,seed,{legacy:true,known:15,hp:1,level:1,stamina:0,mana:0}));
  await c.go(2);
  c.record('travel',{destination:2},'STALE_FORM');
}
const arrival = campaign('thornwall',start(6,2,123,{known:199}));
await arrival.go(7);
assert.equal(arrival.s.trip.revealed, (1<<8) | (1<<9));
await arrival.go(9);
await arrival.go(7);
const blocked = campaign('gates',start(2,1,10,{known:15}));
await blocked.go(2,'ALREADY_IN_ZONE');
await blocked.go(4,'ZONE_NOT_DISCOVERED');
await blocked.go(3,'NO_CONNECTION');
blocked.record('travel',{destination:11},'INVALID_ZONE');
blocked.record('fight',{mob:1},'INVALID_MOB');
blocked.record('explore',{turns:100,tier:2},'INVALID_TIER');

for (const zone of remote) {
  const previous = index(outgoing(zone)[0].toId);
  const mob = mobs.findIndex(m => m.zoneId === ids[zone] && m.explorationTier === 1 && !m.isBoss);
  for (const level of [1,100]) {
    const c = campaign('hunt-'+zone+'-'+level,start(zone,previous,level === 1 ? 12345 : 123,{level}));
    await fight(c.s,mob);
    c.record('fight',{mob});
    if (!c.s.recovery) await c.go(previous);
  }
  // A fixed tape with a node and a site, then partial and capped gathers.
  const c = campaign('harvest-'+zone,start(zone,previous,45));
  await c.explore();
  assert.equal(c.s.spots.length,1);
  const node = c.s.spots[0][0];
  await c.gather(node,30);
  await c.gather(node,3000);
  assert.equal(c.s.spots.length,0);
  for (const seed of [21,29,110,1517]) {
    const level = seed === 21 ? 1 : 100;
    const trip = campaign('explore-'+zone+'-'+seed,start(zone,previous,seed,{level,hp:level === 1 ? 1 : 125}));
    await trip.explore();
  }
}
const away = campaign('foreign-node',start(2,4,45));
await away.explore();
await away.go(4);
await away.gather(3,30,'WRONG_ZONE');
away.record('abandon-world',{site:4},'WRONG_ZONE');
await away.go(2);
await away.gather(3,30);

// Seeds chosen solely from original tapes containing an exit flag on both
// sides of the threshold. Eligibility is based on departure progress.
for (const [zone,known,target,seed] of [[2,7,4,437],[2,23,6,250],[3,11,5,253],[6,71,7,1166],[8,967,10,437]]) {
  const gate = outgoing(zone).find(e => e.toId === ids[target]).explorationThreshold;
  const full = zones[zone].turnsToExplore;
  const previous = index(outgoing(zone)[0].toId);
  for (const progress of [full*gate/100-1,full*gate/100,full-1]) {
    const completion = progress === full-1;
    const c = campaign('exit-'+target+'-'+progress,start(zone,previous,completion ? 0 : seed,{known,progress}));
    if (!completion) assert.ok(land.roll(zone,progress,known,0,100,seed).slice(2).some(m => m & 16));
    await c.explore(100,land.unlocked(zone,progress));
    assert.equal(!!(c.s.known & (1<<target)),progress >= full*gate/100);
  }
}
// Completing on a refunded journey still grants both paths. Include a
// retained site or cache before knockout and both qualities of escape.
for (const seed of [2,11,12,19]) {
  const c = campaign('aborted-completion-'+seed,start(2,1,seed,{progress:44999,hp:1,level:1,known:7}));
  await c.explore(100,4);
  assert.ok(c.s.journey.spent < 100);
  assert.deepEqual(c.s.journey.events.at(-1),[5,100,80]);
}
const submissions = games.reduce((n,g) => n + g.steps.length,0);
console.log(JSON.stringify({revision,epoch,games,submissions,hits}));
