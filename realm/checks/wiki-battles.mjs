// What the pages about world bosses, expeditions and the Arena have to say.
// See wiki-reference.mjs.
import assert from 'node:assert/strict';
import {line, n, pct, signed, table, word} from './wiki-reference.mjs';

const services = 'apps/api/src/services/', seeds = 'packages/database/prisma/seed-data/';
const minute = 60_000, hour = 60 * minute, day = 24 * hour;
const span = (low, high) => low === high ? n(low) : n(low) + '–' + n(high);
const only = values => { const found = new Set(values); assert.equal(found.size, 1); return found.values().next().value; };

/// Somebody who can take part in a round of either engine.
function hero(o, actionId, more = {}) {
  const stats = o.e.buildPlayerCombatStats(1000, 1000, {attackStyle:'melee', skillLevel:10, attributes:{strength:10, dexterity:0, intelligence:0, evasion:0}},
    {attack:0, rangedPower:0, magicPower:0, accuracy:0, armor:0, magicDefence:0, health:0, dodge:0});
  return {playerId:'a', stats, template:[{id:'', actionId, sortOrder:1}], actionDefinitions:{...o.c.BASE_ACTION_DEFINITIONS}, hp:1000, maxHp:1000,
    stamina:100, maxStamina:100, staminaRegenPerRound:100, mana:100, maxMana:100, manaRegenPerRound:100, templateRound:1, activeEffects:[],
    healTargetPlayerId:null, availablePotions:[], ...more};
}

function bosses(o, places) {
  const {c, e, fact} = o;
  const W = c.WORLD_EVENT_CONSTANTS, B = c.BOSS_ENCOUNTER_CONSTANTS;
  const homes = places.flatMap(({zone, boss}) => boss ? [[zone, boss]] : []);
  const names = [...new Set(homes.map(h => h[1].name))];
  assert.deepEqual(names, ['Alpha Wolf', 'Ancient Spirit']);
  const moves = c.BOSS_ACTION_DEFINITIONS, plans = names.map(name => c.BOSS_TEMPLATES[name].actions);
  const length = only(plans.map(p => p.length));
  const act = ({actionId, targetMode}) => {
    const {name, damageMultiplier = 0} = moves[actionId];
    return name + (damageMultiplier > 1 ? ' with ' + pct(damageMultiplier) + ' damage' : '') + (targetMode === 'aoe' ? ' on everybody' : '');
  };
  // One round of the engine against two players of whom the first has more threat.
  const round = (name, number, action = 'light_attack') => {
    const stats = {hp:500, maxHp:1000, attack:10, accuracy:10, defence:10, magicDefence:10, dodge:10, evasion:0, damageMin:10, damageMax:10, speed:0, damageType:'physical'};
    const boss = {hp:500, maxHp:1000, stats, template:c.BOSS_TEMPLATES[name].actions, actionDefinitions:moves, roundNumber:number, activeEffects:[]};
    const two = ['a', 'b'].map(playerId => hero(o, action, {playerId}));
    return e.resolveBossRound({boss, participants:two, threatTable:e.initThreatTable(['a', 'b'])}, {rollD20:() => 1, rollHit:() => 0, rollDamage:() => 10, rollCrit:() => false});
  };
  const at = (name, id) => c.BOSS_TEMPLATES[name].actions.findIndex(a => a.actionId === id) + 1;
  const rage = round('Alpha Wolf', at('Alpha Wolf', 'boss_enrage')), weak = round('Ancient Spirit', at('Ancient Spirit', 'boss_weaken'));
  const heal = round('Ancient Spirit', at('Ancient Spirit', 'boss_heal_self'));
  assert.deepEqual([rage.bossActiveEffectsAfter, rage.participantResults.map(p => p.hpAfter)], [[], [1000, 1000]]);
  // Counter stops every blow of the wolf, Ward every one of the spirit.
  for (const [name, action] of [['Alpha Wolf', 'counter'], ['Ancient Spirit', 'ward']]) {
    for (let i = 1; i <= length; i++) assert.ok(round(name, i, action).participantResults.every(p => p.damageTaken === 0));
  }
  assert.deepEqual([round('Alpha Wolf', length + 1).bossActionId, round('Alpha Wolf', 1).bossTargetPlayerIds], [plans[0][0].actionId, ['a']]);
  const [least, plenty] = ['minQty', 'maxQty'].map(k => only(names.flatMap(name => W.BOSS_TROPHY_DROPS[name].map(t => t[k]))));
  const encounters = [
    table(['Zone', 'Boss', 'HP for each player'], homes.map(([z, b]) => [z.name, b.name, W.BOSS_HP_PER_PLAYER_BY_TIER[z.difficulty - 1]])),
    line('Every', W.BOSS_SPAWN_INTERVAL_HOURS, places.length),
    line('An exploration can find one too.', pct(W.BOSS_DISCOVERY_CHANCE, 1)),
    line('Go to its zone and sign up', W.BOSS_SIGNUP_TURN_COST),
    line('The first round starts', W.BOSS_INITIAL_WAIT_MINUTES, W.BOSS_ROUND_INTERVAL_MINUTES),
    line('After', length),
    table(['Round', ...names], plans[0].map((_, i) => [i + 1, ...plans.map(p => act(p[i]))])),
    line('The Alpha Wolf strikes physically', only(weak.participantResults.map(p => 1000 - p.hpAfter)), pct((heal.bossHpAfter - 500) / 1000)),
    line(span(least, plenty) + ' trophies.', least, plenty),
    line('with a chance of', pct(W.BOSS_RECIPE_DROP_CHANCE, 1)),
    line('When nobody is left standing', W.BOSS_ROUND_INTERVAL_MINUTES),
  ];

  const both = new Set(['a', 'b']);
  assert.equal(e.getSingleTarget([{playerId:'a', threat:5, tauntRoundsRemaining:0}, {playerId:'b', threat:5, tauntRoundsRemaining:0}], both), 'a');
  const points = rule => { const t = e.initThreatTable(['a']); rule(t); return t[0].threat; };
  assert.equal(points(t => e.addDamageThreat(t, 'a', 1)), 1);
  const score = what => e.calculateContributionScore({totalDamage:0, totalHealing:0, damageAbsorbed:0, roundsSurvived:0, ...what});
  assert.deepEqual([score({totalDamage:1}), score({totalHealing:1})], [1, 1]);
  const most = fact(services + 'bossLootService.ts', /Math\.max\(WORLD_EVENT_CONSTANTS\.BOSS_CONTRIBUTION_FLOOR, Math\.min\((\d+), ratio \* contributors\.length\)\)/);
  const threat = [
    line('An attack on one player', word(2)),
    line('threat = damage + healing ÷', 1 / points(t => e.addHealThreat(t, 'a', 1)), points(t => e.applyTaunt(t, 'a', 1))),
    line('With automatic renewal you keep your threat.', e.initThreatTable(['a'])[0].threat),
    line('contribution = damage + healing +', score({damageAbsorbed:1}), score({roundsSurvived:1})),
    line('The number of players counts everybody', W.BOSS_CONTRIBUTION_FLOOR, most, c.PREMIUM_CONSTANTS.BONUS_MULTIPLIER),
    table(['Zone', 'Boss', 'Base XP', 'Least', 'Most'], homes.map(([z, b]) => {
      const base = W.BOSS_BASE_XP_REWARD_BY_TIER[z.difficulty - 1];
      return [z.name, b.name, base, base * W.BOSS_CONTRIBUTION_FLOOR, base * most];
    })),
  ];
  assert.equal(points(t => e.applyTaunt(t, 'a', 1)), B.TAUNT_THREAT_BONUS);
  return {'bosses/encounters':encounters, 'bosses/threat':threat};
}

async function raids(o, items) {
  const {c, e, part} = o;
  const {EXPEDITION_CONSTANTS:X} = c;
  const {generateExpeditionRooms} = await o.open('packages/game-engine/src/expedition/roomGenerator.ts');
  const {EXPEDITION_THEMES:themes, EXPEDITION_SHOP_ITEMS:shop} = await o.open('packages/shared/src/constants/expeditionDefinitions.ts');
  const levels = [1, 2, 3], places = level => themes.filter(t => t.tier === level).map(t => t.name);
  assert.deepEqual(levels.map(l => places(l).length > 0), [true, false, false]);
  const rooms = level => generateExpeditionRooms(level - 1, themes[0], () => 0.5);
  // The services pay through a database that only listens.
  const paid = async (name, ...rest) => {
    let sum = 0;
    const prisma = {player:{updateMany:async ({data}) => { sum += data.expeditionTokens.increment; }}};
    await part(services + 'expeditionLootService.ts', name, {prisma, EXPEDITION_CONSTANTS:X, async trackTokensEarned() {}})([{playerId:'a'}], ...rest);
    return sum;
  };
  const totals = [];
  for (const level of levels) {
    const kinds = rooms(level).map(r => r.roomType);
    let sum = await paid('awardCompletionBonus', level, kinds);
    for (const kind of kinds) sum += await paid('awardRoomTokens', kind, level);
    totals.push(sum);
  }
  const kinds = [];
  for (const [name, kind] of [['Normal', 'trash'], ['Elite', 'elite'], ['Mini-boss', 'mini_boss'], ['Event', 'event'], ['Final boss', 'final_boss']]) {
    const found = levels.map(l => rooms(l).filter(r => r.roomType === kind));
    const sizes = found.flat().map(r => r.mobs.length), tokens = [];
    for (const level of levels) tokens.push(await paid('awardRoomTokens', kind, level));
    kinds.push([name, ...found.map(f => f.length), span(Math.min(...sizes), Math.max(...sizes)), X.ROUND_INTERVAL_BY_ROOM_TYPE[kind] / minute + ' minutes', tokens.join(' / ')]);
  }
  for (const level of levels) assert.equal(rooms(level).at(-1).roomType, 'final_boss');

  // Rounds of the engine in which nobody hurts anybody much.
  const mob = {...rooms(1).at(-1).mobs[0], hp:100_000, maxHp:100_000};
  mob.stats = {...mob.stats, hp:100_000, maxHp:100_000, damageMin:0, damageMax:0};
  const calm = {rollD20:() => 1, rollHitChance:() => 0.999, rollDamage:() => 0, rollCrit:() => false};
  const resolve = (mobs, player, number) => e.resolveRaidRound({mobs, participants:[player], threatTable:e.initThreatTable(['a']), roundNumber:number, summonPool:[]}, calm);
  const phases = ['phase1', 'phase2', 'phase3'].map(p => JSON.stringify(themes[0].finalBoss[p]));
  const now = found => phases.indexOf(JSON.stringify(found.mobsAfter[0].actionTemplate)) + 1;
  // In timed rounds every state comes back from the database as a copy.
  const stored = value => JSON.parse(JSON.stringify(value));
  const after = percent => now(resolve([stored({...mob, hp:percent * 1000})], hero(o, 'defend'), 1));
  const turns = [2, 3].map(phase => { let p = 100; while (after(p) < phase) p--; return p; });
  assert.deepEqual(turns, X.BOSS_PHASE_THRESHOLDS.map(t => 100 * t));
  const course = copy => {
    let mobs = [stored({...mob, hp:20_000})];
    return [1, 2, 3, 4].map(number => { const r = resolve(copy(mobs), hero(o, 'defend'), number); mobs = r.mobsAfter; return now(r); });
  };
  assert.deepEqual([course(stored), course(m => m)], [[3, 3, 3, 3], [3, 2, 3, 2]]);
  const drink = Object.values(c.BASE_ACTION_DEFINITIONS).find(a => a.actionType === 'use_potion' && (a.potionType ?? 'hp') === 'hp').id;
  let thirsty = hero(o, drink, {hp:500, availablePotions:Array.from({length:12}, (_, i) => ({templateId:'p' + i, name:'Potion', potionType:'hp', healAmount:1}))});
  const drunk = [];
  for (let number = 1; number <= 12; number++) {
    const [r] = resolve([stored(mob)], thirsty, number).participantResults;
    if (r.potionsConsumed.length) drunk.push(number);
    thirsty = {...thirsty, activeEffects:r.activeEffectsAfter, availablePotions:thirsty.availablePotions.slice(r.potionsConsumed.length)};
  }
  const pause = only(drunk.slice(1).map((v, i) => v - drunk[i])) - 1;

  // An opponent that does nothing but call helpers, whatever the dice say.
  const pool = await part(services + 'expeditionRoundService.ts', 'buildSummonPool', {EXPEDITION_THEMES_BY_ID:new Map(themes.map(t => [t.id, t])),
    async getCachedExpeditionMobTemplates() { return []; }})(themes[0].id);
  const calls = what => JSON.stringify(what).includes('boss_summon_adds');
  for (const {miniBoss, finalBoss, ...others} of themes) assert.deepEqual([miniBoss, finalBoss, others].map(calls), [true, true, false]);
  const [caller] = rooms(3).find(r => r.roomType === 'mini_boss').mobs;
  const called = [(low, high) => low, (low, high) => high].map(rollDamage => {
    let mobs = [stored({...caller, actionTemplate:[{actionId:'boss_summon_adds', targetMode:'single_target'}]})];
    return [1, 2, 3, 4, 5, 6].map(roundNumber => {
      const before = mobs.length;
      mobs = e.resolveRaidRound({mobs, participants:[hero(o, 'defend')], threatTable:e.initThreatTable(['a']), roundNumber, summonPool:pool}, {...calm, rollDamage}).mobsAfter;
      return mobs.length - before;
    });
  });
  assert.deepEqual(called[0], called[1]);
  const most = called[0].reduce((a, b) => a + b);
  assert.equal(most, X.MAX_TOTAL_SUMMONS);

  // None of the pieces is an item of the game.
  assert.ok(shop.every(s => !items.some(i => i.id === s.id || i.name === s.name)));
  assert.equal(X.REST_STAMINA_REGEN, X.REST_MANA_REGEN);
  return [
    table(['Tier', 'Price', 'Level to sign up', 'Rooms', 'Tokens in all'], levels.map((l, i) =>
      [l, n(X.TREASURY_COST_BY_TIER[i]) + ' turns', X.LEVEL_REQUIREMENT_BY_TIER[i], rooms(l).length, totals[i]])),
    line('Only tier 1 can be launched. It leads to one of 4 places at random: ' + places(1).join(', ') + '.', 1, places(1).length, 2, 3),
    line('A guild can have one expedition at a time.', X.BETWEEN_EXPEDITION_COOLDOWN_MS / hour),
    line('Everybody who took part has to wait', X.WEEKLY_COOLDOWN_MS / day),
    line('You have', X.SIGNUP_WINDOW_MS / minute, X.SIGNUP_TURN_COST),
    line('If fewer than', only(X.MIN_PARTICIPANTS_BY_TIER)),
    table(['Room', 'Tier 1', 'Tier 2', 'Tier 3', 'Opponents', 'Time for a round', 'Tokens by tier'], kinds),
    line('An officer can play the next round at once.', pct(X.AUTO_RESOLVE_TOKEN_BONUS_PERCENT), X.AUTO_RESOLVE_MAX_ROUNDS),
    line('Mini-bosses and the final boss call', called[0][0], most),
    line('You can use one potion', pause),
    line('Effects add up', word(2)),
    line('At', ...turns.map(t => t + '%'), word(2), turns[1] + '%'),
    line('Between two rooms', word(2)),
    line('The party rests for', X.REST_DURATION_MS / minute, pct(X.REST_HP_REGEN), pct(X.REST_STAMINA_REGEN)),
    line('The expedition starts again with new rooms', X.MAX_ATTEMPTS),
    line('Every room pays its tokens', X.GUILD_XP_PER_ROOM, X.GUILD_XP_COMPLETION_BONUS),
    line('The shop shows', shop.length),
  ];
}

async function duels(o) {
  const {c, e, fact, part} = o;
  const {PVP_CONSTANTS:P, FLEE_CONSTANTS:F, SPAR_CONSTANTS:S} = c;
  const challenge = services + 'pvp/challenge.ts';
  const calm = name => ({id:name, name, ...hero(o, 'defend')});
  const endless = e.runTemplateCombat(calm('a'), calm('b'), {combatMode:'pvp'});
  assert.equal(endless.outcome, 'draw');
  const days = fact(challenge, /REVENGE_WINDOW_DAYS = (\d+);/);
  const combat = [
    line('Fights between two players', word(2)),
    line('You fight with the HP', pct(F.HIGH_SUCCESS_HP_PERCENT), F.PARTIAL_SUCCESS_HP),
    line('After', endless.totalRounds),
    line('You have to be in a town', P.MIN_CHARACTER_LEVEL),
    line('A challenge costs', P.CHALLENGE_TURN_COST, P.REVENGE_TURN_COST, days),
    line('After an attack you have to wait', P.COOLDOWN_HOURS),
    line('For', P.SCOUT_TURN_COST),
    line('You can fight a friend for', S.TURN_COST),
  ];

  const {calculateEloChange} = await o.open(services + 'eloService.ts');
  const [draw, win, loss] = fact(challenge, /const score = isDraw \? ([\d.]+) : attackerWon \? (\d+) : (\d+);/);
  assert.deepEqual([draw, win, loss], [0.5, 1, 0]);
  const change = (own, other, score) => {
    const {deltaA, deltaB} = calculateEloChange(own, other, P.K_FACTOR, score);
    assert.equal(deltaA + deltaB, 0);
    return deltaA ? signed(deltaA) : '0';
  };
  const middle = P.STARTING_RATING;
  const bounds = part(services + 'pvp/ratings.ts', 'computeBracketBounds', {PVP_CONSTANTS:P});
  // The other side cannot fall below the lowest rating.
  const floor = 3 + calculateEloChange(3, 3, P.K_FACTOR, 1).deltaB;
  const rating = [
    line('Every member starts in the Arena', middle, floor),
    line('expected =', ...fact(services + 'eloService.ts', /const expectedA = (\d+) \/ \((\d+) \+ Math\.pow\((\d+), \(ratingB - ratingA\) \/ (\d+)\)\);/)),
    line('change =', P.K_FACTOR),
    line('The result is', win, '½', loss),
    table(['Your rating is', 'Win', 'Draw', 'Loss'], [400, 200, 100, 0, -100, -200, -400].map(d =>
      [d > 0 ? d + ' higher' : d < 0 ? -d + ' lower' : 'The same', ...[win, draw, loss].map(s => change(middle + Math.max(d, 0), middle - Math.min(d, 0), s))])),
    table(['Your rating', 'From', 'To'], [200, 400, middle, 2000].map(own => [own, bounds(own).lower, bounds(own).upper])),
    line('lowest = the smaller one of', pct(1 - P.BRACKET_RANGE), P.MIN_BRACKET_HALF_WIDTH),
    line('highest = the larger one of', pct(1 + P.BRACKET_RANGE), P.MIN_BRACKET_HALF_WIDTH),
    line('If fewer than', P.MIN_OPPONENTS_SHOWN, P.BRACKET_WIDEN_STEP, P.BRACKET_MAX_WIDEN_ITERATIONS),
    line('Whoever you attacked within the last', P.COOLDOWN_HOURS),
  ];
  return {'pvp/combat':combat, 'pvp/elo':rating};
}

export async function battles(o) {
  const [{getAllMobFamilyMembers, getAllZoneMobFamilies}, {getAllMobTemplates}, {getAllItemTemplates}] =
    await Promise.all(['families.ts', 'mobs.ts', 'items.ts'].map(f => o.open(seeds + f)));
  const members = getAllMobFamilyMembers(), families = getAllZoneMobFamilies(), mobs = getAllMobTemplates();
  const places = o.zones.filter(z => z.zoneType === 'wild').map(zone => {
    const at = new Set(families.filter(f => f.zoneId === zone.id).map(f => f.mobFamilyId));
    const living = new Set(members.filter(m => at.has(m.mobFamilyId)).map(m => m.mobTemplateId));
    const found = mobs.filter(m => m.isBoss && living.has(m.id));
    assert.ok(found.length < 2);
    return {zone, boss:found[0]};
  });
  return {...bosses(o, places), 'bosses/expeditions':await raids(o, getAllItemTemplates()), ...await duels(o)};
}
