// Compose the pinned auto-resolve services for a single local player. Synthetic
// storage, history, HTTP decisions, abandonment and atomic rollback are local.
// No equipment, overflow, guild, potions, manual sessions or online effects.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
// The fixtures install temporary module hooks and share a player. Load serially.
const hunt = await import('./hunt-reference.mjs');
const trail = await import('./trail-reference.mjs');
const {room} = await import('./room-reference.mjs');
const {chest} = await import('./coffer-reference.mjs');
const {AppError, epoch, playerId, zoneId, skill, xpForLevel} = hunt;
const game = new URL('../../game/', import.meta.url);
const files = {
  shared,
  encounter: ['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  helpers: ['apps/api/src/services/combat/helpers.ts',
    'b77ebed743d55dd6ebb4ba87dce277d437f03ad3a75d9fd724551ba0a5feac5b'],
  core: ['apps/api/src/services/encounterSiteCombatCore.ts',
    'd12605d597e509e681385a2201fd556d391ad5920608c98ca63c4b9c52c5f7db'],
};
// Only the pure site helpers are needed. Skip unrelated route schemas.
const local = stub(`
  const chain = () => z;
  export const z = {object:chain, enum:chain, string:chain, uuid:chain, number:chain,
    int:chain, min:chain, optional:chain, nullable:chain, default:chain};
  export const paginationSchema = {};
  const excluded = () => { throw Error('Unexpected site dependency'); };
  export {excluded as degradeEquippedDurability, excluded as grantSkillXp, excluded as pickWeighted};
`);
const source = pinned(fileURLToPath(game), files, {
  '@pocketrealm/shared':stub(`
    export * from '${new URL(shared[0], game).href}';
    export * from '${new URL(files.encounter[0], game).href}';
  `),
  '@pocketrealm/database':database, zod:local, '../../services/durabilityService':local,
  '../../services/xpService':local, '../../utils/routeHelpers.js':local, '../../utils/pickWeighted.js':local,
});
const {COMBAT_CONSTANTS} = await import(source.urls.shared);
const {applyEncounterSiteDecayInMemory, getNextUnfinishedRoom, getAllAliveMobsInRoom,
  countEncounterSiteState} = await import(source.urls.helpers);
// Already loaded with the room fixture's aliases.
const {markEncounterRoomMobsDefeated, countDefeatedPromotedEncounterRoles} = await import(source.urls.core);
source.close();

function occupants(site) {
  return Array.from({length:site.count}, (_, slot) => {
    const [mob, elite, prefix, room] = site.slots.slice(slot*4, slot*4+4);
    const status = site.killed & (1 << slot) ? 'defeated' : site.decayed & (1 << slot) ? 'decayed' : 'alive';
    return {slot, room, role:elite ? 'elite' : 'trash', status, triple:[mob,prefix,elite]};
  });
}

const mask = (mobs, status) => mobs.reduce((bits, m) =>
  m.status === status ? bits | (1 << m.slot) : bits, 0);

async function reward(s, site, elites) {
  const [end, rolls, recipe, gear, ...drops] = await chest(
    site.family, site.size+1, site.automatic, elites, s.recipes, s.seed);
  s.seed = end;
  if (recipe) s.recipes |= 1 << (recipe-1);
  if (gear) s.journey.gear[(gear-1)*5]++;
  // Common stacks and gear counts only. The fixture provides ample bag space.
  assert.equal(drops.length, 12);
  s.extra = s.extra.map((n, i) => n + drops[i]);
  s.stock = s.stock.map((n, i) => n + drops[5+i]);
  s.goods[2] += drops[11];
  return {rolls, recipe, gear};
}

async function play(s, trace, site) {
  const {currentHp, maxHp} = await hunt.assertCanAct(playerId);
  if (currentHp <= 0) throw new AppError(400, 'Rest to recover health', 'NO_HP');
  await hunt.assertInZone(playerId, zoneId);
  const {mobs} = applyEncounterSiteDecayInMemory(occupants(site), new Date(site.at), new Date());
  const current = getNextUnfinishedRoom(mobs, 1);
  if (!current) throw new AppError(410, 'Expired', 'SITE_DECAYED');
  // Preserve the helper's combat order. Weathering and persistence still
  // use the original slots, including when an elite preceded an ordinary mob.
  const live = getAllAliveMobsInRoom(mobs, current);
  const party = live.map(m => m.triple);
  const prep = await hunt.preparePlayerForCombat(playerId, {maxHp});
  assert.equal(prep.attackSkill, 'melee');
  const inputs = [currentHp, prep.resources.stamina, prep.resources.mana, prep.attackLevel, s.seed];
  const {gold, character_xp, melee:{xp}, recipes:known} = s;
  const [won, rounds, , end, hp, stamina, mana, killed, award] = room(...inputs, party);
  s.seed = end;
  const cost = live.length * COMBAT_CONSTANTS.ENCOUNTER_TURN_COST;
  const payment = await hunt.spendPlayerTurns(playerId, cost);
  assert.equal(s.turns, payment.previousTurns - cost);
  const slots = live.filter((_, i) => killed & (1 << i)).map(m => m.slot);
  const fresh = markEncounterRoomMobsDefeated(mobs, current, slots);
  assert.equal(fresh.length, slots.length);
  site.killed = mask(mobs, 'defeated');
  site.decayed = mask(mobs, 'decayed');
  site.automatic += won;
  const elites = countDefeatedPromotedEncounterRoles(mobs).elite ?? 0;
  const complete = countEncounterSiteState(mobs).alive === 0;
  assert.equal(won, Number(fresh.length === live.length));
  const loot = complete ? await reward(s, site, elites) : null;
  await hunt.setAllResources(playerId, hp, stamina, mana);
  let outcome = complete ? 'site_cleared' : 'cleared';
  if (won) {
    // Light Attack only. The service fallback gives all XP to melee.
    const grants = await hunt.splitAndGrantXp(playerId, award, prep.attackSkill,
      undefined, undefined, prep.guildMods.xpBoost);
    assert.deepEqual(grants.map(g => g.skillType), ['melee']);
    s.melee.points += grants[0].skillPointsGained;
  } else {
    assert.equal(award, 0);
    const {fleeResult} = await hunt.handleCombatDefeat(playerId, {
      evasionLevel:prep.progression.attributes.evasion, mobLevel:1, maxHp,
    });
    outcome = fleeResult.outcome;
  }
  // room and chest each advance the supplied seed privately. Only flee
  // draws directly from the enclosing draft's stream.
  assert.deepEqual([trace.charges, trace.draws], [1, 1-won]);
  s.roomLog = [epoch, site.id, current, site.size+1, ...inputs, gold, live.length,
    ...party.flat(), ...Array(3*(5-live.length)).fill(0), Number(complete), site.automatic,
    elites, known, s.melee.xp-xp, s.character_xp-character_xp];
  assert.equal(s.roomLog.length, 32);
  return {family:site.family, outcome, rounds, killed, complete, loot};
}

function submit(state, request) {
  const [action] = request;
  if (action !== 'room' && action !== 'abandon') return hunt.submit(state, request);
  return hunt.withDraft(state, request, async (s, trace, form) => {
    const sites = s.journey.sites;
    const site = sites.find(row => row.id === form.site);
    if (!site) throw new AppError(404, 'Missing site', 'NOT_FOUND');
    if (!s.roomLog) {
      s.roomLog = Array(32).fill(0);
      s.recipes = 0;
      for (const row of sites) Object.assign(row, {killed:0, decayed:0, automatic:0});
    }
    const result = action === 'room' ? await play(s, trace, site) : null;
    if (!result || result.complete) sites.splice(sites.indexOf(site), 1);
    return result;
  });
}

const games = [];
const fight = (code = null, site = 4) => ['room', {site}, code];
const abandon = (code = null, site = 4) => ['abandon', {site}, code];
const stale = fight('STALE_FORM');
const missing = fight('NOT_FOUND');
const seedAt = i => Math.imul(i+1, 0x9e3779b1) >>> 0;
const tick = 4 * 3600000;

async function observe(group, initial, requests) {
  const steps = [];
  let state = initial;
  for (const request of requests) {
    const step = await submit(state, request);
    assert.equal(step.code, request[2], group + ' ' + request[0] + ' ' + step.code);
    steps.push(step);
    state = step.stored;
  }
  games.push({group, initial, steps});
  return steps;
}

// Select only on original outcomes, never on observations from the port.
async function select(initial, match) {
  for (let i = 0; i < 4096; i++) {
    const candidate = {...initial, seed:seedAt(i)};
    const step = await submit(candidate, fight());
    assert.equal(step.code, null);
    if (match(step)) return candidate;
  }
  throw Error('No site fixture for ' + match);
}

async function scenarios() {
  const direct = await hunt.submit({...hunt.field(12345), stamina:103, mana:53}, ['fight', {mob:1}, null]);
  assert.equal(direct.result.outcome, 'victory');
  // Synthetic PR5 history retains the direct replay, a wounded wild enemy,
  // prior gear, a node and two independent discoveries with the same layout.
  function campaign(layout, age = 0, level = 100) {
    const s = structuredClone(direct.stored);
    const at = epoch-age, xp = Math.max(direct.stored.melee.xp, xpForLevel(level));
    Object.assign(s, {seed:layout.seed, turns:3000, turn_at:epoch-2999, carry:51,
      discovered_at:at-60000, hp:125, stamina:103, mana:53, melee:skill(xp, 0, 60000),
      character_xp:72 + Math.floor(xp*0.3)});
    s.attributes = hunt.characterLevelFromXp(s.character_xp)-1;
    Object.assign(s.records[0], {hp:4, maximum:12, damaged_at:epoch-1, mask:1});
    const {family, size, count, slots} = layout;
    const sites = [4,5].map(id => ({id, at, family, size, count, slots}));
    s.journey = {progress:23100, exits:0, next_id:6, gear:Array(20).fill(0),
      nodes:[[3,1,at,40,0]], sites, drops:Array(12).fill(0),
      events:[[12,3,3,1,40,0,0,0], ...sites.map(({id}) => [id*15,2,id,family,size,count,0,0])],
      summary:{at, offered:100, spent:100, tier:4, before:23000, prior_exits:0,
        skill_xp:0, character_xp:0, lost:0, start_hp:125, end_hp:125}};
    s.journey.gear[0] = 2;
    s.journey.gear[17] = 1;
    return s;
  }

  // Real tier-four site layouts, independent starting pools and clocks.
  const seen = new Set();
  for (let i = 0; i < 108; i++) {
    const [family, size, count, seed, ...slots] = trail.site(4, seedAt(i));
    seen.add(family*2+size);
    const age = [0, tick-1, tick, tick+1, (count-1)*tick, 0][i%6];
    const s = campaign({family,size,count,seed,slots}, age, [1,15,50,100,100][i%5]);
    if (i%4 === 0) Object.assign(s, {stamina:0, mana:0});
    if (i%4 === 1) Object.assign(s, {hp:31, hp_at:epoch-65001, stamina_at:epoch-12003, mana_at:epoch-11002});
    await observe('generated-'+i, s, [fight(), stale]);
  }
  await trail.checkOutcomes();
  assert.equal(seen.size, 6);

  // Synthetic layouts isolate boundary conditions. Each entry is a PR5 slot.
  function layout(...members) {
    return {family:Math.floor(members[0][0]/4), size:members.at(-1)[3]-1,
      count:members.length, slots:members.flat(), seed:42};
  }
  const mouse = [1,0,0,1], rat = [0,0,0,1], elite = [1,1,0,1];
  // The last spider dies before its poison ticks. The encounter service
  // awards the room and sets zero HP without entering knockout recovery.
  const venom = {...campaign(layout([4,0,0,1], [4,1,0,1]), tick, 30),
    seed:0, hp:17, stamina:10, mana:0, hp_at:epoch, stamina_at:epoch, mana_at:epoch};
  const [poison] = await observe('lethal-final-tick', venom,
    [fight(), stale, fight('NO_HP', 5), ['fight',{mob:1},'NO_HP']]);
  assert.equal(poison.result.outcome, 'site_cleared');
  assert.deepEqual([poison.stored.hp, poison.stored.recovery, poison.stored.hp_at], [0, 0, epoch]);
  assert.deepEqual(poison.stored.roomLog.slice(30), [10, 3]);
  const pair = layout(mouse, rat);
  const two = layout(elite, rat, mouse, [1,0,0,2], [0,0,0,2], [1,1,0,2]);
  const exact = {...campaign(pair), turns:100, turn_at:epoch};
  const [win] = await observe('exact', exact, [fight(), stale, missing, abandon('NOT_FOUND')]);
  assert.equal(win.stored.turns, 0);
  await observe('short', {...exact, turns:99}, [fight('INSUFFICIENT_TURNS')]);
  await observe('town', {...exact, zone:0, previous:1}, [fight('WRONG_ZONE')]);
  await observe('recovering', {...exact, hp:0, recovery:125}, [fight('IS_RECOVERING')]);
  await observe('abandon-only', {...exact, turns:0}, [abandon(), abandon('STALE_FORM'),
    abandon('NOT_FOUND'), missing, abandon(null,5)]);
  await observe('expired', campaign(pair, 2*tick), [fight('SITE_DECAYED'), fight('SITE_DECAYED'), abandon()]);
  await observe('late-unpaid', {...campaign(pair,tick), turns:49, turn_at:epoch},
    [fight('INSUFFICIENT_TURNS'), abandon()]);
  const full = {...exact, extra:Array(5).fill(1000000)};
  await observe('stack-limit', full, [fight('STOCK_LIMIT'), fight('STOCK_LIMIT'), abandon()]);

  for (const age of [tick-1,tick,tick+1,3*tick-1,3*tick,3*tick+1]) {
    const s = campaign(two, age);
    const skip = age >= 3*tick;
    const steps = await observe('decay-'+age, s, [fight(), stale, ...(skip ? [] : [fight(), stale]), missing]);
    const first = steps[0].stored.roomLog;
    assert.equal(first[2], skip ? 2 : 1);
    assert.equal(first[10], skip ? 3 : 3-Math.floor(age/tick));
    const last = steps.at(-1).stored.roomLog;
    assert.deepEqual(last.slice(26,29), [1, skip ? 1 : 2, age < tick ? 2 : 1]);
  }
  await observe('abandon-at-room-two', campaign(two), [fight(), abandon(), stale, missing, fight(null,5)]);
  const inactive = {...campaign(pair), hp:1, stamina:0, mana:0, turns:0};
  for (const key of ['hp_at','stamina_at','mana_at','turn_at']) inactive[key] = epoch-365*86400000;
  await observe('long-idle', inactive, [fight(), stale]);
  const period = 43200000;
  for (const [window, age] of [[3500,period-1], [7000,period-1], [7000,period]]) {
    const s = campaign(two);
    s.melee = skill(s.melee.xp, window, age);
    const [first] = await observe('window-'+window+'-'+age, s, [fight(), fight()]);
    assert.equal(first.stored.roomLog[30] === 0, window === 7000 && age < period);
  }

  // Slot zero expires, slot one dies, and only slot two can be charged
  // again. Recovering and travelling must also retain the PR6 report.
  const fragile = {...campaign(layout(mouse, elite, [3,0,0,1]), tick), hp:1, hp_at:epoch};
  for (const outcome of ['knockout', 'wounded_escape', 'clean_escape']) {
    const s = await select(fragile, ({result}) => result.outcome === outcome && result.killed === 2);
    const recovery = outcome === 'knockout' ? [fight('IS_RECOVERING'), ['recover',{},null],
      fight('WRONG_ZONE'), ['travel',{destination:1},null]] : [];
    const [loss, , ...rest] = await observe('partial-'+outcome, s, [fight(), stale, ...recovery, fight(), stale]);
    assert.deepEqual(loss.stored.roomLog.slice(26), [0,0,1,0,0,0]);
    const {killed, decayed} = loss.stored.journey.sites[0];
    assert.deepEqual([killed, decayed], [2,1]);
    const retry = rest.at(-1).stored.roomLog;
    assert.deepEqual(retry.slice(10,14), [1,3,0,0]);
    assert.equal(retry[28], 1);
    if (outcome === 'knockout') assert.equal(retry[26], 1);
  }
  const hard = {...campaign(layout([10,1,0,1], [9,0,0,1]), 0, 1), hp:1, hp_at:epoch};
  const escaped = await select(hard, ({result}) => result.outcome === 'clean_escape' && !result.killed);
  const [first,,retry] = await observe('retry-intact', escaped, [fight(), stale, fight()]);
  assert.deepEqual(retry.stored.roomLog.slice(10,26), first.stored.roomLog.slice(10,26));
  const limit = layout(mouse, [0,0,10,1]);
  let reachedLimit = false;
  for (const seed of [1770194807,4104166196]) {
    const [long] = await observe('spectral-'+seed, {...campaign(limit,tick,1), seed}, [fight(), stale]);
    reachedLimit ||= long.result.rounds === 100 && !long.result.killed;
  }
  assert.ok(reachedLimit);

  // Expire all but one elite. Select rare rewards using the pinned chest.
  // Replay the same seed against the sibling site with that recipe learned.
  for (const mob of [1,4,8]) {
    const row = [mob,0,0,1], next = [mob,0,0,2];
    const last = layout(row, row, row, next, next, [mob,1,0,2]);
    const initial = campaign(last, 5*tick);
    const codes = mob === 8 ? [3,4] : [initial.journey.sites[0].family+1];
    for (const code of codes) {
      const item = await select(initial, ({result}) => result.loot?.gear === code);
      await observe('gear-'+code, item, [fight(), stale, missing]);
      const s = await select(initial, ({result}) => result.loot?.recipe === code);
      const [won] = await observe('recipe-'+code, s, [fight(), stale, missing, abandon('NOT_FOUND')]);
      assert.deepEqual(won.stored.roomLog.slice(26,29), [1,1,1]);
      const known = {...won.stored, seed:s.seed, hp:s.hp, stamina:s.stamina, mana:s.mana};
      const [again] = await observe('known-'+code, known,
        [fight(null,5), fight('STALE_FORM',5), fight('NOT_FOUND',5)]);
      assert.equal(again.stored.roomLog[29], known.recipes);
      assert.equal(again.stored.recipes === known.recipes, mob !== 8);
    }
  }
}

await hunt.fixedClock(scenarios);
console.log(JSON.stringify({revision, epoch, games}));
