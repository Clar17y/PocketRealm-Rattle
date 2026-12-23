// Compose the pinned Forest Edge services in startExploration order. The local
// adapter owns orchestration, PR5 records, revisions and rollback. No scheduler,
// boss, live event, guild, tracking, equipment, potion or inventory overflow.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, pinned, revision} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
// Load the hook-based fixtures serially. They share the same in-memory player.
const hunt = await import('./hunt-reference.mjs');
const trail = await import('./trail-reference.mjs');
const finds = await import('./finds-reference.mjs');
const {ambushFight} = await import('./wild-reference.mjs');
const {applyMobPrefix, applyEncounterRoleModifiers, keys} = await import('../../prefixes/game.mjs');
const {engine} = await import('../../exploration/game.mjs');
const {getHighestUnlockedTier} = await import('../../spawns/game.mjs');
const {AppError, epoch, playerId, zoneId, prisma, field, skill, xpForLevel} = hunt;
const progress = pinned(fileURLToPath(new URL('../../game/', import.meta.url)), {
  service: ['apps/api/src/services/zoneExplorationService.ts',
    '461154bd6c594c72c052b32a6696952edb5bd993ddbb04c41041f43657816972'],
}, {'@pocketrealm/database':database});
const {calculateExplorationPercent, addExplorationTurns} = await import(progress.urls.service);
progress.close();

const limit = 30000;
const highest = turns => getHighestUnlockedTier(calculateExplorationPercent(turns, limit), null);
const balances = s => [...s.extra, ...s.stock, s.goods[2]];
const empty = () => ({progress:0, exits:0, next_id:3, gear:Array(20).fill(0), nodes:[], sites:[]});

async function fight(s, trace, prep, pools, turn, tier) {
  const [mob, prefix, elite, seed] = trail.ambush(s.journey.progress, tier, s.seed);
  const enemy = applyEncounterRoleModifiers(applyMobPrefix(hunt.mobs[mob], keys[prefix]),
    elite ? 'elite' : 'trash');
  const [outcome, rounds, , end, hp, stamina, mana, enemyHp, maximum, xp] =
    ambushFight(mob, prefix, elite, pools.hp, pools.stamina, pools.mana, prep.attackLevel, seed);
  assert.deepEqual([maximum, xp], [enemy.hp, enemy.xpReward]);
  s.seed = end;
  // Keep the fractional combat pools even when the player flees.
  Object.assign(pools, {hp, stamina, mana});
  const row = s.records[mob];
  const kills = row.kills[prefix];
  trace.prefix = prefix;
  let result;
  if (outcome === 1) {
    // The default template has only one contributing skill. The service's
    // fallback path grants its entire award to melee, reading the *new* skill
    // row each time. Its bestiary upserts run through the hunt fixture.
    const rewards = await hunt.processCombatVictoryRewards({
      playerId, mob:enemy, attackSkill:prep.attackSkill, guildXpBoost:prep.guildMods.xpBoost,
    });
    assert.deepEqual(rewards.overflow, []);
    assert.equal(rewards.xpGrants.length, 1);
    const [grant] = rewards.xpGrants;
    assert.equal(grant.skillType, 'melee');
    assert.equal(grant.newTotalXp, s.melee.xp);
    assert.equal(grant.characterXpAfter, s.character_xp);
    s.melee.points += grant.skillPointsGained;
    assert.equal(row.kills[prefix], kills + 1);
    result = 1;
  } else {
    // Unlike direct combat, a draw also rolls flee and ends exploration.
    assert.ok(outcome === 2 || outcome === 3);
    const {fleeResult} = await hunt.handleCombatDefeat(playerId, {
      evasionLevel:prep.progression.attributes.evasion, mobLevel:enemy.level, maxHp:pools.maxHp,
    });
    result = {knockout:2, wounded_escape:3, clean_escape:4}[fleeResult.outcome];
    assert.ok(result);
    pools.hp = fleeResult.remainingHp;
    if (enemyHp > 0) await hunt.persistMobHp(playerId, enemy.id, zoneId, enemyHp, maximum);
    row.mask |= 1 << prefix; // local UI also remembers sightings on a loss
    assert.equal(row.kills[prefix], kills);
  }
  assert.ok(row.mask & (1 << prefix));
  return [turn, 1, mob, prefix, elite, result, rounds, pools.hp];
}

async function resolve(s, trace, prep, pools, turns, tier, champion) {
  const j = s.journey;
  const [seed, , ...masks] = trail.tape(j.progress, j.exits, champion, turns, s.seed);
  s.seed = seed; // the entire offer has already been rolled, including on abort
  for (const [i, mask] of masks.entries()) {
    const turn = i + 1;
    if (mask & 1) {
      const event = await fight(s, trace, prep, pools, turn, tier);
      j.events.push(event);
      if (event[5] !== 1) return turn;
    }
    if (mask & 2) {
      const [family, size, count, end, ...slots] = trail.site(tier, s.seed);
      s.seed = end;
      const id = j.next_id++;
      j.sites.push({id, at:epoch, family, size, count, slots});
      j.events.push([turn, 2, id, family, size, count, 0, 0]);
    }
    if (mask & 4) {
      const [kind, capacity, end] = trail.node(s.seed);
      s.seed = end;
      const id = j.next_id++;
      j.nodes.push([id, kind, epoch, capacity, 0]);
      j.events.push([turn, 3, id, kind, capacity, 0, 0, 0]);
    }
    if (mask & 8) {
      const [family, end] = trail.cacheFamily(s.seed);
      s.seed = end;
      j.events.push([turn, 4, family]); // settle in discovery order, after all fights
    }
    if (mask & 16) {
      const [exits, end] = trail.exit(j.progress, j.exits, s.seed);
      s.seed = end;
      if (exits !== j.exits) j.events.push([turn, 5, exits ^ j.exits, 0, 0, 0, 0, 0]);
      j.exits = exits;
    }
    if (mask & 32) {
      const [code, end] = finds.event(s.seed); // local selection only, no spawn
      s.seed = end;
      j.events.push([turn, 6, code, 0, 0, 0, 0, 0]);
    }
  }
  return turns;
}

async function settle(s, champion) {
  for (const event of s.journey.events) {
    if (event[1] !== 4) continue;
    const [ruby, resin, amber, gear, rarity, end] = await finds.cache(event[2], champion, s.seed);
    s.seed = end;
    event.push(ruby, resin, amber, gear, rarity);
    s.goods[4] += ruby;
    s.goods[5] += resin;
    s.goods[6] += amber;
    if (gear) s.journey.gear[(gear - 1) * 5 + rarity - 1]++;
  }
}

async function explore(s, trace, {turns, tier}) {
  const {currentHp, maxHp} = await hunt.assertCanAct(playerId);
  assert.ok(currentHp > 0);
  await hunt.assertInZone(playerId, zoneId);
  const validation = engine.validateExplorationTurns(turns);
  if (!validation.valid) throw new AppError(400, validation.error, 'INVALID_TURNS');
  s.last ??= Array(12).fill(0);
  const j = s.journey ??= empty();
  const {progress:before, exits:prior_exits} = j;
  const unlocked = highest(before);
  if (!Number.isInteger(tier) || tier < 1 || tier > unlocked) {
    throw new AppError(400, 'Locked tier', 'INVALID_TIER');
  }
  const prep = await hunt.preparePlayerForCombat(playerId, {maxHp});
  assert.equal(prep.attackSkill, 'melee');
  const pools = {hp:currentHp, maxHp, stamina:prep.resources.stamina, mana:prep.resources.mana};
  const payment = await hunt.spendPlayerTurns(playerId, turns);
  const carry = s.carry;
  const champion = Number(await hunt.getHasActivePremiumEntitlement(prisma, playerId));
  const {gold, character_xp, melee:{xp}} = s;
  const initial = balances(s);
  j.events = [];
  const spent = await resolve(s, trace, prep, pools, turns, tier, champion);
  await trail.checkOutcomes();
  await hunt.setAllResources(playerId, pools.hp, pools.stamina, pools.mana);
  assert.deepEqual([s.hp_at, s.stamina_at, s.mana_at], [epoch, epoch, epoch]);

  if (tier === unlocked) {
    prisma.playerZoneExploration = {upsert({update}) { j.progress += update.turnsExplored.increment; }};
    await addExplorationTurns(playerId, zoneId, spent, {turnsToExplore:limit, currentTurnsExplored:before});
  }
  if (before < limit && j.progress === limit && j.exits !== 3) {
    j.events.push([turns, 5, 3 ^ j.exits, 1, 0, 0, 0, 0]);
    j.exits = 3;
  }
  if (spent < turns) await hunt.refundPlayerTurns(playerId, turns - spent);
  assert.equal(trace.charges, 1 + Number(spent < turns));
  assert.deepEqual([s.turns, s.turn_at, s.carry], [payment.previousTurns - spent, epoch, carry]);
  await settle(s, champion);
  j.summary = {at:epoch, offered:turns, spent, tier, before, prior_exits, skill_xp:s.melee.xp - xp,
    character_xp:s.character_xp - character_xp, lost:gold - s.gold, start_hp:currentHp, end_hp:s.hp};
  j.drops = balances(s).map((count, i) => count - initial[i]);
}

// Synthetic prehistory for tier boundaries. Start with a real PR4 replay and
// use a quiet 100-turn journal for nonzero progress. New results, including
// the second run of each chain, always come from the original services above.
const offer = (turns, tier = 1, code = null) => ['explore', {turns, tier}, code];
const retry = (turns, tier = 1) => offer(turns, tier, 'STALE_FORM');
const games = [];

async function observe(group, initial, requests) {
  let state = initial;
  const steps = [];
  for (const request of requests) {
    const step = request[0] === 'explore' ? await hunt.withDraft(state, request, explore)
      : await hunt.submit(state, request);
    assert.equal(step.code, request[2], group + ' ' + request[0] + ': ' + step.code);
    steps.push(step);
    state = step.stored;
  }
  games.push({group, initial, steps});
  return steps.map(step => step.stored);
}

const seedAt = i => Math.imul(i + 1, 0x9e3779b1) >>> 0;
const battles = j => j.events.filter(e => e[1] === 1);
const victories = j => battles(j).filter(e => e[5] === 1);
const caches = j => j.events.filter(e => e[1] === 4);
const exits = j => j.events.filter(e => e[1] === 5);

// Search on the reference side only. Candidate probes have no access to
// the binary or to any earlier native transcript.
async function select(initial, request, match) {
  for (let i = 0; i < 512; i++) {
    const candidate = {...initial, seed:seedAt(i)};
    const step = await hunt.withDraft(candidate, request, explore);
    assert.equal(step.code, null);
    if (match(step.stored.journey, step.stored)) return candidate;
  }
  throw Error('No journey for ' + match);
}

async function scenarios() {
  const exact = {...field(0), turns:100, turn_at:epoch};
  const [,,, quiet] = await observe('first-from-field', exact, [
    offer(99, 1, 'INVALID_TURNS'), offer(2501, 1, 'INVALID_TURNS'), offer(100, 2, 'INVALID_TIER'),
    offer(100), retry(100), offer(100, 1, 'INSUFFICIENT_TURNS'),
  ]);
  assert.deepEqual(quiet.journey.events, []);
  assert.equal(quiet.turns, 0);
  assert.deepEqual(quiet.last, Array(12).fill(0));
  const workshop = {...field(709108652), goods:[3, 0, 4, 1, 0, 1, 2],
    work:[skill(85, 40, 60000), skill(44, 25, 80000)]};
  for (const until of [epoch, epoch + 1]) {
    const [s] = await observe('premium-' + until, {...workshop, champion_until:until},
      [offer(100), retry(100)]);
    assert.equal(caches(s.journey).length, Number(until > epoch));
    const bank = {...exact, turns:98, turn_at:epoch - 1000, carry:90, champion_until:until};
    await observe('payment-' + until, bank, [offer(100, 1, until > epoch ? null : 'INSUFFICIENT_TURNS')]);
  }
  await observe('town', {...exact, zone:0, previous:1}, [offer(100, 1, 'WRONG_ZONE')]);
  await observe('recovering', {...exact, hp:0, recovery:125}, [offer(100, 1, 'IS_RECOVERING')]);

  const direct = await hunt.submit({...field(12345), stamina:103, mana:53}, ['fight', {mob:1}, null]);
  assert.equal(direct.result.outcome, 'victory');
  function veteran(seed, progress = 0, known = 0) {
    const s = structuredClone(direct.stored);
    const xp = xpForLevel(100);
    Object.assign(s, {seed, rev:400, turns:9000, carry:51, turn_at:epoch - 2999,
      hp:125, stamina:103, mana:5, melee:skill(xp, 0, 60000),
      character_xp:Math.floor(xp * 0.3)});
    s.attributes = hunt.characterLevelFromXp(s.character_xp) - 1;
    if (progress) {
      const before = progress - 100;
      s.journey = {...empty(), progress, exits:known, events:[], drops:Array(12).fill(0),
        summary:{at:epoch, offered:100, spent:100, tier:highest(before), before, prior_exits:known,
          skill_xp:0, character_xp:0, lost:0, start_hp:125, end_hp:125}};
    }
    return s;
  }

  // All ten combinations of unlocked and selected tier, both entitlements,
  // and both sides of each threshold. Lower-tier runs must leave progress alone.
  for (let cap = 1; cap <= 4; cap++) {
    for (let tier = 1; tier <= cap; tier++) {
      for (let i = 0; i < 12; i++) {
        const before = i % 4 < 2 ? (cap - 1) * 7500 : cap * 7500 - 1;
        const start = veteran(seedAt(cap * 1000 + tier * 100 + i), before);
        if (i % 2) start.champion_until = epoch + 1;
        const turns = [100, 499, 1200, 2500][Math.floor(i / 2) % 4];
        const requests = i === 2 ? [offer(turns, cap + 1, 'INVALID_TIER')] : [];
        requests.push(offer(turns, tier), retry(turns, tier));
        const states = await observe('tier-' + [cap,tier,i].join('-'), start, requests);
        const j = states.at(-1).journey;
        assert.equal(j.progress, Math.min(limit, before + (tier === cap ? j.summary.spent : 0)));
        assert.deepEqual(states.at(-1).last, start.last);
      }
    }
  }

  // The fifth draw of turn 1 hits an exit. Check ineligible hits, both
  // single-neighbor pools and the unrestricted pool at the exact thresholds.
  for (const [before, known, expected] of [[11999,0,0], [12000,0,1], [17999,1,0],
    [18000,1,2], [18100,2,1], [18000,0,null]]) {
    const [s] = await observe('exit-' + before + '-' + known, veteran(253, before, known),
      [offer(100, highest(before))]);
    const hits = exits(s.journey);
    assert.equal(hits.length, Number(expected !== 0));
    if (hits.length) {
      assert.equal(hits[0][0], 1);
      assert.equal(hits[0][3], 0);
      assert.ok(expected === null ? [1, 2].includes(hits[0][2]) : hits[0][2] === expected);
    }
  }
  const [complete] = await observe('fully-explored', veteran(253, limit, 3), [offer(100, 4)]);
  assert.equal(complete.journey.events[0][1], 6);
  const [both] = await observe('random-then-auto', veteran(663, 29999), [offer(100, 4)]);
  const [random, automatic] = exits(both.journey);
  assert.deepEqual([random[0], random[3], automatic[0], automatic[3]], [28,0,100,1]);
  assert.equal(random[2] | automatic[2], 3);

  // A resource precedes a simultaneous ambush and site. On victory the
  // site gets the next shared ID. On defeat even the same-turn site is lost.
  const [survived] = await observe('ordered', veteran(1513), [offer(100), retry(100), offer(100)]);
  assert.deepEqual(survived.journey.events.slice(0, 3).map(e => e.slice(0, 2)), [[16,3],[18,1],[18,2]]);
  assert.deepEqual([survived.journey.nodes[0][0], survived.journey.sites[0].id], [3,4]);
  const fragile = {...field(1513), hp:1, hp_at:epoch, turns:3000, stamina:103, mana:5};
  const [aborted] = await observe('same-turn-abort', fragile, [offer(100), retry(100)]);
  assert.deepEqual(aborted.journey.events.map(e => e.slice(0, 2)), [[16,3],[18,1]]);
  assert.equal(aborted.journey.summary.spent, 18);
  await observe('must-afford-offer', {...fragile, turns:99, turn_at:epoch},
    [offer(100, 1, 'INSUFFICIENT_TURNS')]);
  const old = epoch - 365 * 86400000;
  await observe('long-idle', {...field(0), turns:0, turn_at:old, hp:1, hp_at:old,
    stamina:0, stamina_at:old, mana:0, mana_at:old, discovered_at:old}, [offer(100)]);

  const final = {...veteran(0, 29999), hp:1, melee:skill(40)};
  const finish = await select(final, offer(500, 4), j => j.summary.spent < 500 && exits(j)[0]?.[3] === 1);
  const [finished] = await observe('auto-on-abort', finish, [offer(500, 4), retry(500, 4)]);
  assert.deepEqual(exits(finished.journey), [[500,5,3,1,0,0,0,0]]);

  for (const result of [2, 3, 4]) {
    const start = await select(fragile, offer(500), (j, s) => {
      const loss = battles(j)[0];
      return loss?.[5] === result && s.records[loss[2]].hp > 0 && j.summary.spent < 500;
    });
    const actions = [offer(500), retry(500)];
    if (result === 2) actions.push(offer(100, 1, 'IS_RECOVERING'), ['recover', {}, null],
      offer(100, 1, 'WRONG_ZONE'), ['travel', {destination:1}, null]);
    actions.push(offer(100));
    const [lost] = await observe('flee-' + result, start, actions);
    assert.ok(lost.journey.summary.lost > 0);
    assert.equal(lost.recovery, result === 2 ? 125 : 0);
    // A different individual of the same species defeats us, replacing
    // the old wound without a reencounter draw. A kill leaves it intact.
    const mob = battles(lost.journey)[0][2];
    const injured = veteran(start.seed);
    Object.assign(injured.records[mob], {hp:3, maximum:16, damaged_at:epoch - 1});
    injured.records[mob].mask |= 1 << 4;
    const [replaced] = await observe('replace-' + result, {...injured, hp:1, melee:skill(40)},
      [offer(500)]);
    assert.equal(replaced.records[mob].damaged_at, epoch);
    const [retained] = await observe('retain-' + result, injured, [offer(500)]);
    assert.equal(battles(retained.journey)[0][5], 1);
    assert.equal(retained.records[mob].damaged_at, epoch - 1);
  }

  const cacheStart = {...fragile, seed:709108652, champion_until:epoch + 1};
  const [rewarded] = await observe('cache-before-abort', cacheStart, [offer(100), retry(100)]);
  assert.ok(rewarded.journey.summary.spent < 100);
  assert.ok(caches(rewarded.journey)[0].slice(3, 6).some(Boolean));
  const full = {...cacheStart, work:workshop.work, goods:[0,0,0,0,1000000,1000000,1000000]};
  await observe('cache-overflow', full, [offer(100, 1, 'STOCK_LIMIT'), offer(100, 1, 'STOCK_LIMIT')]);

  const large = offer(2500);
  const drops = await select(veteran(0), large, j => j.drops.slice(0, 5).some(Boolean));
  const stocked = {...drops, extra:Array(5).fill(1000000)};
  await observe('drop-overflow', stocked, [offer(2500, 1, 'STOCK_LIMIT'), offer(2500, 1, 'STOCK_LIMIT')]);
  const gear = await select(veteran(0), large, j => caches(j).length >= 2 && j.gear.some(Boolean));
  await observe('deferred-gear', gear, [large, retry(2500), offer(100)]);
  const repeated = await select(veteran(0), large, j =>
    new Set(j.nodes.map(n => n[1])).size < j.nodes.length && j.sites.length > 0);
  await observe('independent-nodes', repeated, [large, offer(1200)]);

  const near = veteran(0);
  near.melee = skill(xpForLevel(31) - 1);
  near.character_xp = xpForLevel(31) - 1;
  near.attributes = 29;
  const crossing = await select(near, offer(1200), j => victories(j).length >= 2 &&
    j.summary.character_xp < Math.floor(j.summary.skill_xp * 0.3));
  const [gained] = await observe('level-crossing', crossing, [offer(1200), offer(100)]);
  assert.ok(gained.melee.points > near.melee.points && gained.attributes > near.attributes);
  const period = 43200000;
  for (const [window, age] of [[3499,period-1], [7000,period-1], [7000,period]]) {
    const start = {...crossing, melee:skill(near.melee.xp, window, age)};
    const [after] = await observe('fatigue-' + window + '-' + age, start, [offer(1200)]);
    assert.equal(after.melee.reset_at, age === period ? epoch : epoch - age);
    assert.equal(after.journey.summary.skill_xp === 0, window === 7000 && age < period);
  }
}

await hunt.fixedClock(scenarios);
console.log(JSON.stringify({revision, epoch, games}));
