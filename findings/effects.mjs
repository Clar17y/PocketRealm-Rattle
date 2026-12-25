// Which combat effects of the original change a fight, and who reads the bonuses of
// its talents and events?
//
//   node findings/effects.mjs            repeat everything and compare it with effects.json
//   node findings/effects.mjs --write    save the results
//
// Like the other comparisons, this needs a checkout of the original in `game/`.
//
// Every fight is played twice by the pinned engine with the same random numbers,
// once with the effect of the first action and once without it. Group fights are
// the rounds that encounter sites and expeditions use. World bosses have their own
// round. Nothing here is native code.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { pinned, revision, shared } from '../inventory/pinned.mjs';
import { BASE_ACTION_DEFINITIONS, BOSS_ACTION_DEFINITIONS, resolveBossRound, runTemplateCombat } from '../measure/combat.mjs';
import { resolveRaidRound } from '../measure/party.mjs';

const FIGHTS = 400, ROUNDS = 6;
const record = new URL('effects.json', import.meta.url);
const copy = value => JSON.parse(JSON.stringify(value));

function random(seed) {
  let x = seed >>> 0;
  return () => {
    x = (x + 0x6D2B79F5) >>> 0;
    let t = Math.imul(x ^ x >>> 15, 1 | x);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

const stats = (hp, damageMin, damageMax) => ({hp, maxHp: hp, attack: 20, defence: 20, magicDefence: 20,
  accuracy: 40, dodge: 0, evasion: 20, damageMin, damageMax, speed: 0, critChance: .05, critDamage: .5, damageType: 'physical'});
const rolls = next => ({rollHitChance: next, rollHit: next, rollCrit: chance => next() < chance,
  rollD20: () => 1 + Math.floor(next() * 20), rollDamage: (low, high) => low + Math.floor(next() * (high - low + 1))});
const pools = {stamina: 1000, maxStamina: 1000, staminaRegenPerRound: 0, mana: 1000, maxMana: 1000, manaRegenPerRound: 0};
const slots = actions => actions.map((action, sortOrder) => ({id: String(sortOrder), sortOrder,
  ...(typeof action === 'string' ? {actionId: action} : action)}));

/** One player against two enemies, as in an encounter site. Returns every balance after every round. */
function group(actions, definitions, seed, potions = [], rounds = ROUNDS) {
  const roll = rolls(random(seed));
  let player = {playerId: 'p', username: 'p', targetMobId: null, healTargetPlayerId: null, ...pools, hp: 150, maxHp: 200,
    stats: stats(200, 10, 20), template: slots(actions), actionDefinitions: definitions,
    templateRound: 1, activeEffects: [], availablePotions: copy(potions)};
  let mobs = [0, 1].map(i => ({id: 'm' + i, mobTemplateId: 'm' + i, name: 'Rat', prefix: null, hp: 300, maxHp: 300,
    stats: stats(300, 8, 16), activeEffects: [], actionTemplate: ['boss_physical_attack', 'boss_magic_attack']
      .map(actionId => ({actionId, targetMode: 'single_target'}))}));
  let threatTable = [{playerId: 'p', threat: 0, tauntRoundsRemaining: 0}];
  const trace = [];
  for (let roundNumber = 1; roundNumber <= rounds && mobs.length && player.hp > 0; roundNumber++) {
    const round = resolveRaidRound({mobs, participants: [player], threatTable, roundNumber, splashCascade: true}, roll, 'pve_open_world');
    const after = round.participantResults[0];
    trace.push([after.hpAfter, after.staminaAfter, after.manaAfter, ...round.mobsAfter.map(mob => mob.hp)]);
    for (const used of after.potionsConsumed)
      player.availablePotions.splice(player.availablePotions.findIndex(p => p.templateId === used.templateId), 1);
    player = {...player, hp: after.hpAfter, stamina: after.staminaAfter, mana: after.manaAfter,
      templateRound: after.templateRoundAfter, activeEffects: after.activeEffectsAfter};
    mobs = round.mobsAfter; threatTable = round.threatTableAfter;
  }
  return trace;
}

/** The same player against a world boss. As in the original service, every round starts without the player's effects. */
function boss(actions, definitions, seed) {
  const roll = rolls(random(seed));
  let player = {playerId: 'p', ...pools, hp: 150, maxHp: 200, stats: stats(200, 10, 20), template: slots(actions),
    actionDefinitions: definitions, templateRound: 1};
  let enemy = {hp: 300, maxHp: 300, stats: stats(300, 8, 16), actionDefinitions: BOSS_ACTION_DEFINITIONS, activeEffects: [],
    template: ['boss_physical_attack', 'boss_magic_attack'].map(actionId => ({actionId, targetMode: 'single_target'}))};
  let threatTable = [{playerId: 'p', threat: 0, tauntRoundsRemaining: 0}];
  const trace = [];
  for (let roundNumber = 1; roundNumber <= ROUNDS && enemy.hp > 0 && player.hp > 0; roundNumber++) {
    const round = resolveBossRound({boss: {...enemy, roundNumber}, participants: [{...player, activeEffects: []}], threatTable}, roll);
    const after = round.participantResults[0];
    trace.push([after.hpAfter, after.staminaAfter, after.manaAfter, round.bossHpAfter]);
    player = {...player, hp: after.hpAfter, stamina: after.staminaAfter, mana: after.manaAfter, templateRound: after.templateRoundAfter};
    enemy = {...enemy, hp: round.bossHpAfter, activeEffects: round.bossActiveEffectsAfter}; threatTable = round.threatTableAfter;
  }
  return trace;
}

/** The same player in a single fight, as on a hunt. Returns how the fight ended. */
function single(actions, definitions, seed, potions = []) {
  const side = (id, damage, template) => ({id, name: id, ...pools, stats: stats(200, ...damage),
    template: slots(template), actionDefinitions: definitions});
  const original = Math.random;
  Math.random = random(seed);
  try {
    const fight = runTemplateCombat(side('a', [10, 20], actions), side('b', [8, 16], ['normal_attack']),
      {combatMode: 'pve_open_world', potions: copy(potions)});
    return [fight.outcome, fight.combatantAHpRemaining, fight.combatantBHpRemaining, fight.log.length];
  } finally { Math.random = original; }
}

const changed = (one, other) => {
  let count = 0;
  for (let seed = 1; seed <= FIGHTS; seed++)
    if (JSON.stringify(one(seed)) !== JSON.stringify(other(seed))) count++;
  return count;
};
const follow = (first, next, length) => [first, ...Array(length - 1).fill(next)];

const effects = {};
for (const [id, action] of Object.entries(BASE_ACTION_DEFINITIONS)) {
  if (!action.effect) continue;
  const bare = copy(BASE_ACTION_DEFINITIONS);
  delete bare[id].effect;
  // A lower magic defence shows only if a spell follows.
  const next = action.effect.stat === 'magicDefence' ? 'fire_bolt' : 'normal_attack';
  const compare = (fight, length) => changed(seed => fight(follow(id, next, length), BASE_ACTION_DEFINITIONS, seed),
    seed => fight(follow(id, next, length), bare, seed));
  effects[id] = {effect: action.effect.name, single: compare(single, 30), group: compare(group, ROUNDS), boss: compare(boss, ROUNDS)};
}
for (const [id, name, potionType, value] of [
  ['use_elixir_of_power', 'Elixir of Power', 'buff_attack', .25], ['use_resist_potion', 'Resist Potion', 'buff_defence', 25]]) {
  const potion = buffValue => [{templateId: 'x', name, potionType, buffValue, buffDuration: 5, healAmount: 0}];
  const play = (fight, length, amount) => seed => fight(follow(id, 'normal_attack', length), BASE_ACTION_DEFINITIONS, seed, potion(amount));
  // The boss round has no potions, so there is nothing to compare.
  effects[id] = {effect: name, single: changed(play(single, 30, value), play(single, 30, 0)),
    group: changed(play(group, ROUNDS, value), play(group, ROUNDS, 0))};
}

// A tactic asks for a health potion below 95% health and for Defend otherwise. The player has no potion.
const fallback = {actionId: 'defend', condition: {type: 'resource_below', resource: 'hp', threshold: 95}, thenActionId: 'use_hp_potion'};
const lost = action => {
  let sum = 0;
  for (let seed = 1; seed <= FIGHTS; seed++) sum += 150 - group([action], BASE_ACTION_DEFINITIONS, seed, [], 1)[0][0];
  return sum;
};

// The game shows these bonuses. The search covers the whole pinned source except its tests.
const game = fileURLToPath(new URL('../game/', import.meta.url)), constants = 'packages/shared/src/constants/';
const {urls, close} = pinned(game, {numbers: shared,
  talents: [constants + 'talentTreeDefinitions.ts', '6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
  events: [constants + 'worldEventTemplates.ts', '3c755e696355608aa4e096811b19d5dff8ae4fc8b5e75960ffcb819759dac433']}, {});
const {getAllTalentNodes} = await import(urls.talents), {WORLD_EVENT_TEMPLATES} = await import(urls.events);
const {TURN_CONSTANTS} = await import(urls.numbers);
close();
const files = word => execFileSync('git', ['-C', game, 'grep', '-lw', word, revision, '--', 'apps', 'packages'], {encoding: 'utf8'})
  .trim().split('\n').map(line => line.slice(revision.length + 1)).filter(path => !path.includes('.test.'));
const passive = getAllTalentNodes().filter(talent => talent.passiveBonus);
const bonuses = {
  talents: getAllTalentNodes().length, passive_talents: passive.length,
  passive_talents_named_outside_their_definition: passive.filter(talent => files(talent.id).length > 1).length,
  files_with_the_talent_bonus: files('passiveBonus'),
  event_templates: WORLD_EVENT_TEMPLATES.length,
  drop_rate_templates: WORLD_EVENT_TEMPLATES.filter(event => event.effectType.startsWith('drop_rate')).length,
  files_with_the_drop_rate: files('resourceDropRateMultiplier')};

const result = {revision, fights: FIGHTS, rounds: ROUNDS, effects,
  missing_potion: {
    single_fights_unlike_defend: changed(s => single([fallback], BASE_ACTION_DEFINITIONS, s), s => single(['defend'], BASE_ACTION_DEFINITIONS, s)),
    health_lost_in_one_group_round: {defend: lost('defend'), defend_after_missing_potion: lost(fallback), no_defence: lost('eagle_eye')}},
  bonuses, turns: {new_account: TURN_CONSTANTS.STARTING_TURNS, free_limit: TURN_CONSTANTS.BANK_CAP},
  observed: 'Pinned single fight engine, group round and boss round with their own action definitions. Pinned tables of talents, events and turns.',
  supplied: 'One player with 1,000 stamina and mana, equal opponents, tactics and random numbers. No site, expedition or database.'};
const text = JSON.stringify(result, null, 1) + '\n';
if (process.argv.includes('--write')) writeFileSync(record, text);
else if (readFileSync(record, 'utf8') !== text) { console.error('The original no longer gives effects.json'); process.exit(1); }
for (const kind of ['single', 'group', 'boss']) {
  const played = Object.keys(effects).filter(id => kind in effects[id]), idle = played.filter(id => !effects[id][kind]);
  console.log(`${kind}: ${idle.length} of ${played.length} effects change no fight. ${idle.join(', ')}`);
}
