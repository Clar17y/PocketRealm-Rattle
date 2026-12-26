// What the pages about exploration have to say. See wiki-reference.mjs.
import assert from 'node:assert/strict';
import {drawing, line, n, pct, shares, signed, table, word, x} from './wiki-reference.mjs';

const services = 'apps/api/src/services/', seeds = 'packages/database/prisma/';
const capital = name => name[0].toUpperCase() + name.slice(1);
const span = (low, high) => low === high ? n(low) : n(low) + '–' + n(high);
const only = values => { const found = new Set(values); assert.equal(found.size, 1); return found.values().next().value; };

export async function travels(o) {
  const {c, e, fact, part, text} = o;
  const {EXPLORATION_CONSTANTS:X, ZONE_EXPLORATION_CONSTANTS:Z, ENCOUNTER_SITE_ROLE_CONSTANTS:R, TIER_BLEED_CONSTANTS:B, ROOM_CONSTANTS:M,
    ENCOUNTER_SITE_CONSTANTS:S, WORLD_EVENT_CONSTANTS:W, PREMIUM_CONSTANTS:P, COMBAT_CONSTANTS:C, EXPLORATION_TRACKING_CONSTANTS:T,
    RESOURCE_PROSPECTING_CONSTANTS:Q} = c;
  const [{getAllMobFamilies, getAllMobFamilyMembers}, {getAllMobTemplates}, {getAllResourceNodes}, {IDS}, roles] = await Promise.all(
    ['families', 'mobs', 'resources', 'ids'].map(f => o.open(seeds + 'seed-data/' + f + '.ts')).concat(o.open(services + 'encounterSiteMobRoleService.ts')));
  const leaves = 1 / X.ENCOUNTER_SITE_DECAY_RATE_PER_HOUR;
  const most = M.ROOMS_LARGE.max;
  const chest = rooms => capital(e.getChestRarityForRoomCount(rooms));

  // The chest: a hundred rolls show the factors.
  const chests = text.get(services + 'chestService.ts');
  const quick = only([fact(services + 'chestService.ts', /const recipeChance = baseRecipeChance \* \((\d+) \+ bonusFraction \* \(ENCOUNTER_SITE_CONSTANTS\.AUTO_RESOLVE_RECIPE_MULTIPLIER - 1\)\)/),
    fact(services + 'chestService.ts', /const advancedItemChance = baseAdvancedItemChance \* \((\d+) \+ bonusFraction \* \(ENCOUNTER_SITE_CONSTANTS\.AUTO_RESOLVE_RECIPE_MULTIPLIER - 1\)\)/),
    fact(services + 'chestService.ts', /const baseMaterialRolls = Math\.ceil\(\s+baseRolls \* \((\d+) \+ bonusFraction \* \(ENCOUNTER_SITE_CONSTANTS\.AUTO_RESOLVE_DROP_MULTIPLIER - 1\)\)/)]);
  assert.equal(quick, 1);
  assert.match(chests, /\+ roleRewardBonus\.materialRollMultiplier\s+\)\s+\);/);
  const promoted = part(services + 'chestService.ts', 'getPromotedRoleRewardBonus', {ENCOUNTER_SITE_ROLE_CONSTANTS:R});
  const bonus = counts => { const b = promoted(counts); return ['+' + pct(b.materialRollMultiplier), '+' + n(b.signatureRolls)]; };
  // The seed fills a database that only listens.
  const rows = {};
  const listen = name => ({createMany:async ({data}) => { rows[name] = data; }});
  const base = {prisma:{zone:listen('zone'), zoneConnection:listen('path')}, IDS, ZONE_FLAVOR_TEXT:{}, Prisma:{}, warnUnmatched() {}, console:{log() {}}, randomUUID:() => ''};
  await part(seeds + 'seed.ts', 'seedZones', base)();
  await part(seeds + 'seed.ts', 'seedZoneConnections', base)();
  o.zones = rows.zone;

  // In a site the damage of an opponent is that of its kind, unless the prefix changes it.
  const mobs = getAllMobTemplates(), tame = mobs.find(m => m.damageType === 'physical');
  assert.deepEqual(c.getAllMobPrefixes().filter(p => e.applyMobPrefix(tame, p.key).damageType === 'magic').map(p => p.key), ['shaman', 'spectral']);
  const sites = [
    line('A hideout of one family with one to four rooms.', word(most)),
    line('price = living opponents', C.ENCOUNTER_TURN_COST),
    line('Every', leaves),
    line('Two ways to fight', word(2)),
    line('Your template plays the room to its end', S.AUTO_RESOLVE_MAX_ROUNDS),
    line('While such a fight is open', fact(services + 'encounterSiteManualCombat.ts', /COMBAT_SESSION_TTL_SECONDS = (\d+) \* 60 \* 60;/)),
    table(['Zone', 'Opponents'], o.zones.map(z => [z.name, mobs.filter(m => m.zoneId === z.id && m.damageType === 'magic' && !m.isExpeditionMob).map(m => m.name).join(', ')]).filter(row => row[1])),
    table(['Rooms', 'Chest', 'Rolls for materials', 'Recipe', 'Equipment'], Array.from({length:most}, (_, i) => i + 1).map(rooms => {
      const {min, max} = e.getChestMaterialRollRangeForRoomCount(rooms);
      return [rooms, chest(rooms), span(min, max), pct(e.getChestRecipeChanceForRoomCount(rooms), 1), pct(e.getChestAdvancedItemChanceForRoomCount(rooms), 1)];
    })),
    line('Each roll brings one find', fact(services + 'chestService.ts', /signatureEntries, (\d+) \+ roleRewardBonus\.signatureRolls/)),
    table(['What you did', 'Rolls for materials', 'Rolls for the special material', 'Recipe and equipment'], [
      ['Fought every room at once', '+' + pct(S.AUTO_RESOLVE_DROP_MULTIPLIER - 1), '–', '+' + pct(S.AUTO_RESOLVE_RECIPE_MULTIPLIER - 1)],
      ['Defeated an elite', ...bonus({elite:1}), '–'], ['Defeated a mini-boss', ...bonus({mini_boss:1}), '–']]),
  ];

  // Roles of a site whose opponents get the given draws, then the mini-boss.
  const cast = (rooms, mobs, draw, boss) => {
    const draws = [...Array(rooms * mobs).fill(draw), boss];
    return e.assignEncounterRolesToRooms(Array.from({length:rooms}, (_, i) => ({roomNumber:i + 1, mobCount:mobs})), {rng:() => draws.shift() ?? 0.999});
  };
  const elites = list => list.filter(r => r.role === 'elite').length;
  let gathered = 1;
  while (!elites(cast(gathered, 3, 0.999, 0.999))) gathered++;
  assert.equal(gathered, R.MIN_ROOMS_FOR_PROMOTED_ROLES);
  const last = cast(gathered, 3, 0.999, 0.999);
  assert.deepEqual([elites(last), last.at(-1).role], [1, 'elite']);
  assert.ok(!cast(gathered - 1, 3, 0.999, 0).some(r => r.role === 'mini_boss'));
  const boss = shares(roll => cast(gathered, 3, 0.999, roll).some(r => r.role === 'mini_boss')).get(true);

  const plain = {hp:1000, accuracy:1000, defence:1000, magicDefence:1000, evasion:1000, damageMin:1000, damageMax:1000, xpReward:1000};
  const [elite, mini] = ['elite', 'mini_boss'].map(role => roles.applyEncounterRoleModifiers(plain, role));
  assert.deepEqual([elite.damageMin, mini.damageMin], [elite.damageMax, mini.damageMax]);

  // Every member of every family with every prefix. The name decides as well.
  const moves = c.BOSS_ACTION_DEFINITIONS;
  const families = new Map(getAllMobFamilies().map(f => [f.id, f.name])), templates = new Map(mobs.map(m => [m.id, m]));
  const acts = (mob, familyName, prefix) => {
    const {name, damageType} = e.applyMobPrefix(mob, prefix);
    const list = role => roles.resolveEncounterRoleActionTemplate({role, damageType, familyName, mobName:name}).map(a => a.actionId);
    return {prefix, trash:list('trash'), elite:list('elite'), mini:list('mini_boss')};
  };
  const kinds = getAllMobFamilyMembers().flatMap(m => [null, ...c.getAllMobPrefixes().map(p => p.key)].map(prefix =>
    acts(templates.get(m.mobTemplateId), families.get(m.mobFamilyId), prefix)));
  const kind = id => id.startsWith('boss_physical_attack') || id.startsWith('boss_magic_attack') ? 'Attack'
    : ['mini_boss_execution_strike', 'mini_boss_arcane_spike'].includes(id) ? 'Finishing blow'
    : moves[id].category === 'supportive' || moves[id].actionType === 'debuff_spell' ? 'Preparation' : 'Special blow';
  const [first, second] = ['elite', 'mini'].map(role => only(kinds.map(k => k[role].map(kind).join())).split(','));
  assert.ok(kinds.every(k => k.trash.length === 1 && kind(k.trash[0]) === 'Attack'));
  // The moves of an elite in this place, each with what a mini-boss has instead.
  const pairs = (name, ids) => {
    const found = ids.map(id => [id, id.replace('elite_', 'mini_boss_'), 'mini_' + id].filter(i => moves[i])).map(own => [own[0], own.at(-1)]);
    const used = k => [k.elite[first.indexOf(name)], k.mini[second.indexOf(name)]];
    for (const i of [0, 1]) assert.deepEqual([...new Set(kinds.map(k => used(k)[i]))].sort(), found.map(p => p[i]).sort());
    for (const k of kinds.filter(k => k.prefix === 'venomous')) assert.ok(used(k).every(id => /root|venom_strike/.test(id)));
    return found.map(p => p.map(id => moves[id]));
  };
  const target = ({stat, isDebuff}) => stat === 'rooted' ? 'You can only defend'
    : (isDebuff ? 'Your ' : 'Its ') + {attack:'attack', accuracy:'accuracy', defence:'Defence'}[stat];
  const change = ({name, effect}) => name + ': ' + (effect.modifier ? signed(effect.modifier) + ' for ' : '') + effect.duration + ' rounds';
  const before = pairs('Preparation', ['boss_enrage', 'boss_frenzy', 'boss_root', 'boss_smoke_bomb', 'boss_wither', 'boss_weaken']);
  for (const [a, b] of before) {
    assert.equal(target(a.effect), target(b.effect));
    for (const move of [a, b]) assert.equal(move.damageMultiplier, move.effect.isDebuff ? 0 : undefined);
  }
  const blows = pairs('Special blow', ['venom_strike', 'maul', 'backstab', 'crushing_blow', 'arcane_lance', 'draining_strike'].map(id => 'elite_' + id));
  const finals = [...new Set(kinds.map(k => k.mini.at(-1)))].map(id => moves[id]);
  assert.deepEqual(finals.map(m => m.name), ['Execution Strike', 'Arcane Spike']);
  const poison = ({effect}) => [effect.damagePerRound, effect.duration];
  const venom = blows.find(p => p[0].name === 'Venom Strike'), drain = blows.find(p => p[0].name === 'Draining Strike');
  const [one, two] = [promoted({elite:1}), promoted({mini_boss:1})];
  const parts = [
    line('An opponent that ambushes you', pct(shares(roll => e.rollNormalExplorationMobRole({rng:() => roll})).get('elite'), 1)),
    line('In an encounter site each opponent', pct(shares(roll => cast(1, 1, roll, 0)[0].role).get('elite'), 1)),
    line('In sites with', gathered, word(4), elites(cast(4, 3, 0.999, 0.999)), pct(boss, 1)),
    table(['Value', 'Elite', 'Mini-boss'], [['HP', 'hp'], ['Damage', 'damageMax'], ['Accuracy', 'accuracy'], ['Defence', 'defence'],
      ['Magic Defence', 'magicDefence'], ['Evasion', 'evasion'], ['Experience', 'xpReward']].map(([name, key]) => [name, x(elite[key] / 1000), x(mini[key] / 1000)])),
    line('Outside of sites an elite only attacks.', word(first.length), word(second.length)),
    table(['Round', 'Elite', 'Mini-boss'], [0, 1, 2, 3, 4].map(r => [r + 1, first[r % first.length], second[r % second.length]])),
    table(['Changes', 'Elite', 'Mini-boss'], before.map(([a, b]) => [target(a.effect), change(a), change(b)])),
    line('Those that change something of yours', e.applyDefenceReduction(0, 0)),
    table(['Kind', 'Elite', 'Mini-boss'], [...blows.map(([a, b]) => {
      assert.equal(a.damageType, b.damageType);
      return [capital(a.damageType), a.name + ': ' + x(a.damageMultiplier), b.name + ': ' + x(b.damageMultiplier)];
    }), ['Like its attack', '–', finals.map(m => m.name).join(' or ') + ': ' + x(only(finals.map(m => m.damageMultiplier)))]]),
    line('Venom Strike and Venomous Rupture poison you', ...poison(venom[0]), ...poison(venom[1]), pct(only(drain.map(m => m.lifeLeechPercent)) / 100)),
    line('A better chest', pct(one.materialRollMultiplier), one.signatureRolls, pct(two.materialRollMultiplier), two.signatureRolls),
  ];
  const attacks = Object.values(moves).filter(m => ['boss_physical_attack', 'boss_magic_attack'].includes(m.id));
  assert.ok(attacks.every(m => !m.alwaysHits) && [...before, ...blows].flat().concat(finals).every(m => m.alwaysHits || m.category === 'supportive'));

  const found = [['Ambush', X.AMBUSH_CHANCE_PER_TURN], ['Encounter site', X.ENCOUNTER_SITE_CHANCE_PER_TURN], ['Resource node', X.RESOURCE_NODE_CHANCE],
    ['Hidden cache', X.HIDDEN_CACHE_CHANCE], ['World event', W.EVENT_DISCOVERY_CHANCE_PER_TURN]];
  const [least, longest] = [X.MIN_EXPLORATION_TURNS, X.MAX_EXPLORATION_TURNS];
  assert.deepEqual([least - 1, least, longest, longest + 1].map(t => e.validateExplorationTurns(t).valid), [false, true, true, false]);
  const strongest = effect => Math.max(...c.WORLD_EVENT_TEMPLATES.filter(t => t.effectType === effect).map(t => t.effectValue));
  const events = (name, key) => [name, '−' + pct(strongest(key + '_down')), '+' + pct(strongest(key + '_up'))];
  const travel = X.TRAVEL_AMBUSH_CHANCE_PER_TURN;

  // One turn of the engine for each kind of discovery, with and without a focus.
  const rate = (type, options) => shares(roll => drawing(Array(5).fill(roll), () => e.simulateExploration(1, null, options)).some(d => d.type === type)).get(true);
  const kept = options => ['ambush', 'encounter_site', 'resource_node'].map(type => pct(rate(type, options) / rate(type, {}), 1));
  const route = services + 'exploration/startRouteService.ts';
  assert.match(text.get(route), /spawnRateMultiplier \*= EXPLORATION_TRACKING_CONSTANTS\.RESULT_RATE_MULTIPLIER;/);
  assert.match(text.get(route), /\? RESOURCE_PROSPECTING_CONSTANTS\.ENCOUNTER_SITE_RATE_MULTIPLIER\s+: 1,\s+resourceNodeRateMultiplier: prospectingResourceNodeId\s+\? RESOURCE_PROSPECTING_CONSTANTS\.RESOURCE_NODE_RATE_MULTIPLIER/);
  const pull = part(services + 'explorationTrackingService.ts', 'applyTrackedFamilyWeightBias', {EXPLORATION_TRACKING_CONSTANTS:T})(
    [{mobFamilyId:'a', weight:1}, {mobFamilyId:'b', weight:1}], 'a', 'weight').map(f => f.weight);
  const bias = part(services + 'resourceProspectingService.ts', 'calculateProspectingTargetShare', {RESOURCE_PROSPECTING_CONSTANTS:Q});
  const holds = (nodeCount, above) => pct(bias({nodeCount, skillLevel:1 + above, levelRequired:1}), 1);
  const nodes = Object.values(Object.groupBy(getAllResourceNodes(), n => n.zoneId)).map(z => z.length);
  assert.deepEqual([...new Set(nodes)].sort(), [2, 3]);
  const enough = Q.TARGET_BIAS_LEVELS_TO_CAP;
  assert.equal(holds(3, enough), holds(3, 100));
  const chances = [
    line('An exploration takes', least, longest),
    table(['Discovery', 'Chance for each turn', 'On average in 1,000 turns'], found.map(([name, p]) => [name, pct(p, 3), 1000 * p])),
    line('chance of at least one', 1, 1),
    table(['Turns', ...found.map(f => f[0])], [least, 250, 500, 1000, longest].map(t => [t, ...found.map(([, p]) => pct(e.cumulativeProbability(p, t), 1))])),
    line('For a Champion hidden caches', fact(route, /EXPLORATION_CONSTANTS\.HIDDEN_CACHE_CHANCE \* PREMIUM_CONSTANTS\.(\w+)/) === 'BONUS_MULTIPLIER' && P.BONUS_MULTIPLIER),
    table(['You look for', 'Ambushes', 'Encounter sites', 'Resource nodes'], [['A family', ...kept({spawnRateMultiplier:T.RESULT_RATE_MULTIPLIER})],
      ['A resource', ...kept({encounterSiteRateMultiplier:Q.ENCOUNTER_SITE_RATE_MULTIPLIER, resourceNodeRateMultiplier:Q.RESOURCE_NODE_RATE_MULTIPLIER})]]),
    line('You can choose a family', ...pull),
    table(['Levels above the one you need', '3 resources in the zone', '2 resources in the zone'], [0, 5, enough].map(above =>
      [above === enough ? enough + ' or more' : above, holds(3, above), holds(2, above)])),
    line('An event lasts', only([W.RESOURCE_EVENT_DURATION_HOURS, W.MOB_EVENT_DURATION_HOURS]), W.WORLD_WIDE_EVENT_DURATION_HOURS, W.MAX_ACTIVE_EVENTS),
    table(['What', 'Less', 'More'], [events('Damage of opponents', 'damage'), events('HP of opponents', 'hp'),
      events('Ambushes and encounter sites', 'spawn_rate'), events('What a resource gives', 'yield')]),
    line('A trip through the wilderness', pct(travel, 2)),
    table(['Turns of the trip', 'At least one ambush'], [50, 150, 300, 600].map(t => [t, pct(e.cumulativeProbability(travel, t), 1)])),
  ];

  // The least and the most of everything that a size can be.
  const size = name => {
    const roll = value => e.generateRoomAssignments(name, () => value);
    const [small, large] = [roll(0), roll(1 - 2 ** -53)];
    return [capital(name), span(small.rooms.length, large.rooms.length), span(small.rooms[0].mobCount, large.rooms[0].mobCount), span(small.totalMobs, large.totalMobs)];
  };
  const sizes = ['small', 'medium', 'large'];
  const rooms = [
    line('A site has one of three sizes.', word(sizes.length)),
    table(['Size', 'Rooms', 'Opponents in each room', 'Opponents together'], sizes.map(size)),
    line('First a family of the zone is rolled', gathered),
    table(['Rooms', 'Chest'], Array.from({length:most}, (_, i) => [i + 1, chest(i + 1)])),
  ];

  const tiers = Object.entries(Z.DEFAULT_TIERS);
  const drawn = shares(roll => e.selectTierWithBleedthrough(3, {1:0, 2:0, 3:0, 4:0, 5:0}, () => roll));
  assert.deepEqual([1, 2, 3, 4, 5].map(t => pct(drawn.get(t), 1)), [B.TWO_BELOW, B.ONE_BELOW, B.SELECTED, B.ONE_ABOVE, B.TWO_ABOVE].map(v => pct(v, 1)));
  const [older, newest] = e.filterAndWeightMobsByTier([1, 2].map(t => ({id:'', explorationTier:t, encounterWeight:1})), tiers[1][1], null);
  assert.equal(older.encounterWeight, 1);
  const steps = [
    line('Every opponent of a zone belongs', tiers.length),
    table(['Tier', 'Open from'], tiers.map(([tier, from]) => [tier, pct(from / 100)])),
    table(['Tier', 'Chance'], ['Two below', 'One below', 'The one you chose', 'One above', 'Two above'].map((name, i) => [name, pct(drawn.get(i + 1))])),
    line('On the road all open tiers', newest.encounterWeight),
  ];

  const wild = rows.zone.filter(z => z.zoneType === 'wild');
  for (const z of wild) assert.deepEqual(z.explorationTiers, Z.DEFAULT_TIERS);
  const start = rows.zone.filter(z => z.isStarter);
  assert.equal(start.length, 1);
  assert.match(text.get(services + 'zoneDiscoveryService.ts'), /const allZoneIds = \[\.\.\.new Set\(\[starterContext\.starterTownId, \.\.\.starterContext\.connectedZoneIds\]\)\];/);
  const known = 1 + rows.path.filter(p => p.fromId === start[0].id).length;
  const gates = rows.path.map(p => p.explorationThreshold).filter(Boolean);
  const exits = wild.map(z => z.zoneExitChance).filter(Boolean);
  const factor = explored => e.getScaledZoneExitChance(1, explored);
  const half = X.ZONE_EXIT_SCALING_START;
  assert.deepEqual([factor(half), factor(half + 1) > 1], [1, true]);
  const zones = [
    line('There are', rows.zone.length, rows.zone.length - wild.length, known),
    table(['Difficulty', 'Travel price in turns', 'Turns to explore it completely'], [1, 2, 3, 4, 5].map(d => {
      const at = wild.filter(z => z.difficulty === d);
      const both = key => span(Math.min(...at.map(z => z[key])), Math.max(...at.map(z => z[key])));
      return [d, both('travelCost'), both('turnsToExplore')];
    })),
    line('A path to a new zone', pct(Math.min(...gates) / 100), pct(Math.max(...gates) / 100), pct(Math.min(...exits), 5), pct(Math.max(...exits), 5), pct(half / 100)),
    line('chance = first chance', 1, factor(100) - 1, '²'),
    line('part = (explored', pct(half / 100), pct((100 - half) / 100)),
    table(['Explored', 'Factor'], [50, 60, 70, 80, 90, 99].map(p => [p + '%', x(factor(p))])),
    line('An encounter site loses', leaves),
    line('A resource node loses', X.RESOURCE_NODE_DECAY_RATE_PER_HOUR),
  ];
  return {'exploration/encounter-sites':sites, 'exploration/mob-roles':parts, 'exploration/probability':chances, 'exploration/rooms':rooms,
    'exploration/mob-tiers':steps, 'exploration/zones':zones};
}
