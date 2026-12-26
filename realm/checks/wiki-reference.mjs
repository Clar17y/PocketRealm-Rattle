// Node 24. What the pages of the wiki have to say, taken from the constants, the
// engine, the seed data and the services of the pinned game. Nothing here comes
// from the native program. A page is a list of lines and tables in the order in
// which they appear. A line starts with its first words, then follow its numbers.
import assert from 'node:assert/strict';
import {original} from './wiki-original.mjs';
import {numbers, small} from './wiki-pages.mjs';
import {goods} from './wiki-goods.mjs';
import {travels} from './wiki-travels.mjs';
import {battles} from './wiki-battles.mjs';

const engine = 'packages/game-engine/src/', services = 'apps/api/src/services/';

/// Up to five decimals and commas between thousands.
export function n(value) {
  const scaled = Math.round(value * 100_000);
  const digits = String(scaled % 100_000).padStart(5, '0').replace(/0+$/, '');
  return String(Math.floor(scaled / 100_000)).replace(/\B(?=(\d{3})+$)/g, ',') + (digits && '.' + digits);
}
export const x = value => n(value) + '×';
export const pct = (share, places = 0) => n(Math.round(share * 100 * 10 ** places) / 10 ** places) + '%';
export const signed = value => (value < 0 ? '−' : '+') + n(Math.abs(value));
export const word = value => small[value - 2];
export const rounds = value => value + (value === 1 ? ' round' : ' rounds');
export const line = (text, ...values) => ({line:text, numbers:values.map(v => typeof v === 'number' ? n(v) : v)});
export const table = (head, rows) => ({table:[head, ...rows].map(r => r.map(c => typeof c === 'number' ? n(c) : c))});
const plus = (base, name, step) => name + ' = ' + n(base) + ' + ' + step;

/// Runs a rule of the original that rolls dice, with the given draws.
export function drawing(draws, rule) {
  const random = Math.random;
  let at = 0;
  Math.random = () => { assert.ok(at < draws.length, 'one draw too many'); return draws[at++]; };
  try { return rule(); } finally { Math.random = random; }
}

/// How often a rule gives each result while its roll goes from zero to one.
export function shares(rule) {
  const found = new Map(), cells = 4096;
  let from = 0, now = rule(0);
  const close = at => { found.set(now, (found.get(now) ?? 0) + at - from); from = at; };
  for (let i = 1; i <= cells; i++) {
    const end = Math.min(i / cells, 1 - 2 ** -53);
    while (rule(end) !== now) {
      let low = Math.max(from, (i - 1) / cells), high = end;
      for (let half = 0; half < 60; half++) {
        const middle = (low + high) / 2;
        if (rule(middle) === now) low = middle; else high = middle;
      }
      close(high);
      now = rule(high);
    }
  }
  close(1);
  return found;
}

/// The first whole number for which a rule gives more than for zero.
const step = rule => { let i = 1; while (rule(i) <= rule(0)) i++; return i; };

const cost = action => {
  const parts = [['stamina', action.cost.stamina], ['mana', action.cost.mana]].filter(p => p[1] > 0);
  return parts.map(([name, value]) => n(value) + ' ' + name).join(', ') || 'Free';
};

const stats = {attack:'Attack', attackPercent:'Attack', accuracy:'Accuracy', defence:'Defence', magicDefence:'Magic Defence', evasion:'Evasion'};
const change = effect => {
  if (effect.stat === 'pinned') return 'Can only defend';
  if (!effect.modifier) return '';
  return stats[effect.stat] + ' ' + (effect.stat === 'attackPercent' ? signed(effect.modifier * 100) + '%' : signed(effect.modifier));
};
const repeated = effect => {
  if (effect.healPerRound) return 'Heals ' + n(effect.healPerRound) + ' HP';
  if (!effect.damagePerRound && !effect.damagePerRoundPercent) return '';
  // Damage without a type meets Magic Defence, see templateEffects.ts.
  return n(effect.damagePerRound ?? 0) + (effect.dotDamageType === 'physical' ? ' physical' : ' magic') + ' damage'
    + (effect.damagePerRoundPercent ? ' + ' + effect.damagePerRoundPercent + '% of the hit' : '');
};

function special(action, defend) {
  const parts = [];
  if (action.damageReductionPercent) parts.push(pct(defend) + ' less damage');
  if (action.avoidsPhysical) parts.push('Avoids a physical attack');
  if (action.resistsMagic) parts.push('Resists a magic attack');
  if (action.actionType === 'taunt') parts.push('Draws a boss');
  if (action.actionType === 'heal_ally') parts.push('Can help an ally');
  if (action.alwaysHits) parts.push('Never misses');
  if (action.accuracyModifier > 0) parts.push('+' + action.accuracyModifier + ' accuracy');
  if (action.damageType === 'magic') parts.push('Magic damage');
  if (action.defenceReduction) parts.push('Ignores ' + action.defenceReduction + '% of defence');
  if (action.lifeLeechPercent) parts.push('Heals ' + action.lifeLeechPercent + '% of the damage');
  if (action.healPercent) parts.push('Heals ' + pct(action.healPercent) + ' of maximum HP');
  const effect = action.effect;
  if (effect) {
    const each = repeated(effect);
    parts.push(effect.name + ': ' + [change(effect), each && each + ' each round'].filter(Boolean).join(', ') + ' for ' + rounds(effect.duration));
    if (effect.alwaysApplies && effect.isDebuff && action.category === 'offensive') parts.push('Works even on a miss');
  }
  if (action.isChanneling) parts.push('Channeling');
  return parts.join('. ') || '–';
}

function fights(o) {
  const {c, e, fact, text} = o;
  const {COMBAT_CONSTANTS:C, CHARACTER_CONSTANTS:H, COMBAT_ACTION_CONSTANTS:A, HIT_CURVE_CONSTANTS:curves} = c;
  const all = Object.values(c.BASE_ACTION_DEFINITIONS);
  const trees = Object.fromEntries(Object.entries(c.TALENT_TREE_DEFINITIONS).map(([tree, nodes]) =>
    [tree, nodes.filter(t => t.unlocksAction).map(t => c.BASE_ACTION_DEFINITIONS[t.unlocksAction])]));
  const free = all.filter(a => c.ALWAYS_AVAILABLE_ACTION_IDS.has(a.id));
  assert.equal(free.length + Object.values(trees).flat().length, all.length);

  const none = {strength:0, dexterity:0, intelligence:0, evasion:0};
  const bare = {attack:0, rangedPower:0, magicPower:0, accuracy:0, armor:0, magicDefence:0, health:0, dodge:0};
  const hero = (skillLevel, attributes = {}, attackStyle = 'melee') =>
    e.buildPlayerCombatStats(100, 100, {attackStyle, skillLevel, attributes:{...none, ...attributes}}, bare);
  const range = total => { const s = hero(total); return n(s.damageMin) + '–' + n(s.damageMax); };
  const styles = [['Melee', 'Strength'], ['Ranged', 'Dexterity'], ['Magic', 'Intelligence']];
  const gain = (name, what) => styles.map(([style, attribute]) => [style, attribute,
    hero(0, {[attribute.toLowerCase()]:1}, style.toLowerCase())[what] - hero(0, {}, style.toLowerCase())[what]]);
  const talents = Object.values(trees).flat().filter(a => a.category === 'offensive').map(a => a.damageMultiplier);
  const die = fact(engine + 'combat/damageCalculator.ts', /rollD20\(\): number \{\s+return Math\.floor\(Math\.random\(\) \* (\d+)\) \+ 1/);
  const [miss, hit] = fact(engine + 'combat/templateActions/offensive.ts', /attackRoll === (\d+) \|\| attackRoll === (\d+)/);
  assert.deepEqual([miss, hit], [1, die]);
  const power = id => x(c.BASE_ACTION_DEFINITIONS[id].damageMultiplier);
  const damage = [
    table(['Style', 'Attribute', 'Attack per point'], gain('Attack', 'attack')),
    line('lowest', hero(0).damageMin, step(i => hero(i).damageMin)),
    line('highest', hero(0).damageMax, step(i => hero(i).damageMax)),
    table(['Total attack', 'Range'], [10, 25, 50, 100, 200].map(t => [t, range(t)])),
    line('The action scales the roll.', power('light_attack'), power('normal_attack'), power('heavy_attack'),
      x(Math.min(...talents)), x(Math.max(...talents))),
    line('reduction = defence', C.DEFENCE_SCALING_FACTOR),
    table(['Defence', 'Reduction'], [25, 50, 100, 200, 400].map(d => [d, pct(e.calculateDefenceReduction(d))])),
    line('damage = scaled damage', 1, e.calculateFinalDamage(1, 1000, false).damage),
    line('In hunts, ambushes and the Arena both sides roll a', word(die), 1, step(i => hero(0, {evasion:i}).speed)),
  ];

  const curve = (mode, score, avoid) => e.calculateHitChance(mode, score, avoid).hitChance;
  const real = chance => (1 + (die - 2) * chance) / die;
  // Where each kind of fight takes its curve from and whether it rolls a die.
  const kinds = [
    ['Hunts and ambushes', fact(engine + 'combat/templateCombatEngine.ts', /options\?\.combatMode \?\? '(\w+)'/), 'templateActions/offensive.ts'],
    ['Encounter sites', fact(services + 'encounterSiteCombatCore.ts', /resolveRaidRound\(input, undefined, '(\w+)'\)/), 'raidPlayerPhase.ts'],
    ['World bosses', fact(engine + 'combat/bossRoundResolver.ts', /combatMode: '(\w+)'/), 'bossRoundResolver.ts'],
    ['Arena', fact(services + 'pvp/challenge.ts', /combatMode: '(\w+)'/), 'templateActions/offensive.ts'],
    ['Expeditions', fact(engine + 'combat/raidRoundResolver.ts', /combatMode: CombatMode = '(\w+)'/), 'raidPlayerPhase.ts'],
  ].map(([name, mode, file]) => [name, mode, text.get(engine + 'combat/' + file).includes('rollD20')]);
  const hits = [
    line('curve = 1', 1, 1),
    line('In most fights an attack first rolls a', word(die), miss, hit),
    line('hit score = skill level', step(i => hero(i).accuracy)),
    table(['Style', 'Attribute', 'Accuracy per point'], gain('Accuracy', 'accuracy')),
    line('The hit score counts', e.calculateHitChance('pvp', 0, 0).hitScore),
    line('An opponent uses its own', e.calculateHitChance('pvp', 0, -1).avoidScore),
    table(['Fight', 'Lowest', 'Highest', 'Bias', 'Exponent', 'Die', 'Real chance'], kinds.map(([name, mode, rolls]) => {
      const k = curves[mode];
      const [low, high] = [curve(mode, 1, 1_000_000), curve(mode, 1_000_000, 0)];
      assert.deepEqual([low, high], [k.minHitChance, k.maxHitChance]);
      const [least, most] = rolls ? [real(low), real(high)] : [low, high];
      return [name, pct(low), pct(high), k.bias, k.exponent, rolls ? 'Yes' : 'No', pct(least, 1) + '–' + pct(most, 1)];
    })),
    line('Your real chance with the die', word(4)),
    table(['Avoid score', 'Hit 10', 'Hit 25', 'Hit 50', 'Hit 100'], [0, 10, 25, 50, 100].map(avoid =>
      [avoid, ...[10, 25, 50, 100].map(score => pct(real(curve(kinds[0][1], score, avoid))))])),
  ];

  const critical = bonus => { let i = 0; while (i < 100 && drawing([i / 100], () => e.isCriticalHit(bonus))) i++; return i / 100; };
  const bonus = c.CRIT_STAT_CONSTANTS.FIXED_RANGE_BONUS_STATS;
  const crits = [
    line('chance = ', pct(critical(0)), pct(critical(-1)), pct(critical(1))),
    line('multiplier = ', C.CRIT_MULTIPLIER),
    line('The defence lowers the result', 100, 100, e.calculateFinalDamage(100, 100, false).damage, e.calculateFinalDamage(100, 100, true).damage),
    table(['Stat', 'Lowest', 'Highest'], [['Critical chance', bonus.critChance], ['Critical damage', bonus.critDamage]].map(([name, b]) =>
      [name, '+' + pct(b.min), '+' + pct(b.max)])),
  ];

  const list = actions => table(['Action', 'Damage', 'Cost', 'Special', 'Description'], actions.map(a =>
    [a.name, a.category === 'offensive' ? x(a.damageMultiplier) : '–', cost(a), special(a, A.DEFEND_DAMAGE_REDUCTION), a.description]));
  const choices = text.get('packages/shared/src/types/combatAction.types.ts').match(/interface CombatTemplateSlotData \{[^}]*\}/)[0].match(/\w*ctionId\??:/g);
  const actions = [
    line('Your active template decides', word(choices.length)),
    list(free), list(trees.melee), list(trees.ranged), list(trees.magic), list(trees.survival),
    line('Potions leave you with', A.POTION_SICKNESS_ROUNDS),
    line('Who hits a channeling opponent', x(A.CHANNELING_BONUS_DAMAGE)),
    line('Execute promises more damage', power('execute')),
  ];

  const effective = Object.values(trees).flat().filter(a => a.effect);
  const effects = debuff => table(['Action', 'Effect', 'Change', 'Each round', 'Duration'],
    effective.filter(a => a.effect.isDebuff === debuff).map(({name, effect}) =>
      [name, effect.name, change(effect) || '–', repeated(effect) || '–', rounds(effect.duration)]));
  // An effect of three rounds is an example.
  const example = 3;
  const lasting = [
    line('A buff works on you', example, word(example - 1)),
    line('In hunts, ambushes and the Arena the same effect', A.MAX_ACTIVE_BUFFS),
    line('It strikes at the end of every round', e.applyDefenceReduction(1, 1000)),
    line('A potion of any kind', A.POTION_SICKNESS_ROUNDS),
    line('A pinned opponent', A.PINNED_IMMUNITY_ROUNDS),
    effects(false), effects(true),
  ];

  const less = pct(A.DEFEND_DAMAGE_REDUCTION) + ' less damage';
  const defence = [
    line('damage taken = ', 1 - A.DEFEND_DAMAGE_REDUCTION, C.MIN_DAMAGE),
    line('Costs', A.COUNTER_STAMINA_COST),
    line('Costs', A.WARD_MANA_COST),
    table(['Opponent uses', 'Defend', 'Counter', 'Ward'], [['Physical attack', less, 'Avoided', 'Full damage'],
      ['Magic attack', less, 'Full damage', 'Avoided'], ['Buff or healing', 'No use', 'No use', 'No use']]),
    line('scaled damage = roll', A.CHANNELING_BONUS_DAMAGE),
  ];

  const list11 = c.getAllMobPrefixes();
  const total = c.NO_PREFIX_WEIGHT + list11.reduce((sum, p) => sum + p.weight, 0);
  const times = (p, stat) => x(p.statMultipliers[stat] ?? 1);
  const prefixes = [
    table(['Prefix', 'Chance', 'HP', 'Accuracy', 'Defence', 'Magic Defence', 'Evasion', 'Damage', 'XP'],
      [{displayName:'No prefix', weight:c.NO_PREFIX_WEIGHT, statMultipliers:{}, xpMultiplier:1}, ...list11].map(p => {
        assert.equal(p.statMultipliers.damageMin, p.statMultipliers.damageMax);
        return [p.displayName, pct(p.weight / total, 1), times(p, 'hp'), times(p, 'accuracy'), times(p, 'defence'),
          times(p, 'magicDefence'), times(p, 'evasion'), times(p, 'damageMin'), x(p.xpMultiplier)];
      })),
    ...list11.filter(p => numbers(p.description).length).map(p => line(p.displayName + ': ' + p.description, ...numbers(p.description))),
    table(['Prefix', 'Spell', 'First round', 'Then every (rounds)'], list11.filter(p => p.spellTemplate).map(p =>
      [p.displayName, p.spellTemplate.actionName, p.spellTemplate.startRound, p.spellTemplate.interval])),
  ];
  return {'combat/damage':damage, 'combat/hit-chance':hits, 'combat/critical-hits':crits, 'combat/actions':actions,
    'combat/buffs-debuffs':lasting, 'combat/defensive-mechanics':defence, 'combat/mob-prefixes':prefixes};
}

function progress(o) {
  const {c, e} = o;
  const {SKILL_CONSTANTS:S, CHARACTER_CONSTANTS:H, SKILL_POINT_CONSTANTS:P, COMBAT_CONSTANTS:C, PREMIUM_CONSTANTS:M} = c;
  const top = S.MAX_LEVEL;
  assert.equal(H.MAX_LEVEL, top);
  let early = 0;
  while ((early + 1) * S.XP_EARLY_LEVEL_SCALE < S.XP_BASE) early++;
  const levels = [
    line('base = level', S.XP_EARLY_LEVEL_SCALE, S.XP_BASE),
    line('Level 1 needs no experience.', 1, top, word(early)),
    table(['Level', 'Total experience', 'To the next level'], [1, 2, 3, 5, 7, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].map(l =>
      [l, e.xpForLevel(l), l === top ? 'Highest level' : e.xpToNextLevel(e.xpForLevel(l), l)])),
    line('character experience = ', pct(H.XP_RATIO)),
    line('Every gain of a skill', H.MAX_LEVEL),
  ];
  assert.equal(S.XP_EXPONENT, 2);
  assert.equal(S.EFFICIENCY_DECAY_POWER, 2);

  const kinds = [['Combat', c.COMBAT_SKILLS], ['Gathering', c.GATHERING_SKILLS], ['Refining, tanning and weaving', c.PROCESSING_SKILLS], ['Crafting', c.CRAFTING_SKILLS]];
  const limit = skills => { const caps = new Set(skills.map(e.getWindowCap)); assert.equal(caps.size, 1); return caps.values().next().value; };
  const slow = [
    line('A skill learns less and less', 'half'),
    line('efficiency = 1', 1, '²', e.calculateEfficiency(limit(c.COMBAT_SKILLS) * 2, c.COMBAT_SKILLS[0])),
    table(['Limit used', 'Efficiency', 'A gain of 1,000 gives'], [0, 10, 25, 50, 75, 90, 100].map(used => {
      const skill = c.COMBAT_SKILLS[0], before = limit(c.COMBAT_SKILLS) * used / 100;
      return [used + '%', pct(e.calculateEfficiency(before, skill), 1), e.applyXpGain(0, 1, before, 1000, skill).xpAfterEfficiency];
    })),
    line('Each skill has its own window', S.XP_WINDOW_HOURS),
    table(['Skills', 'Limit of a window', 'Two windows a day'], kinds.map(([name, skills]) =>
      [name, limit(skills), limit(skills) * e.getWindowsPerDay()])),
    line('The skills that you used in a fight', pct(C.RESOURCE_XP_WEIGHT)),
  ];
  assert.equal(24 / S.XP_WINDOW_HOURS, 2);

  const trees = c.TALENT_TREE_DEFINITIONS;
  const skills = kinds.flatMap(k => k[1]).length;
  const gate = nodes => { const found = new Set(nodes.map(t => t.skillLevelGate?.level ?? 'None')); assert.equal(found.size, 1); return found.values().next().value; };
  const talents = [
    line('Every new skill level gives a point.', word(Object.keys(trees).length)),
    line('talent points = ', H.STARTING_SKILL_POINTS, P.POINTS_PER_LEVEL),
    line('There are 15 skills.', skills, top, H.STARTING_SKILL_POINTS + skills * (top - 1) * P.POINTS_PER_LEVEL),
    table(['Tier', 'Points', 'Melee, Ranged or Magic level', 'Survival tree'], [1, 2, 3, 4, 5].map(tier => {
      const of = tree => trees[tree].filter(t => t.tier === tier);
      const prices = new Set(Object.keys(trees).flatMap(of).map(t => t.pointCost));
      assert.equal(prices.size, 1);
      return [tier, prices.values().next().value, gate([...of('melee'), ...of('ranged'), ...of('magic')]), gate(of('survival'))];
    })),
    line('Going back costs', P.RESPEC_TURN_COST, word(Object.keys(trees).length)),
    line('An action can be used', M.TEMPLATE_LIMIT_FREE, M.TEMPLATE_LIMIT_CHAMPION),
    ...['melee', 'ranged', 'magic', 'survival'].map(tree => table(['Tier', 'Talent', 'Points', 'Gives', 'Description'],
      trees[tree].map(t => [t.tier, t.name, t.pointCost, t.unlocksAction ? 'Action' : '–', t.description]))),
  ];
  return {'progression/xp-leveling':levels, 'progression/efficiency':slow, 'progression/skill-points':talents};
}

function pools(o) {
  const {c, e, fact} = o;
  const {TURN_CONSTANTS:T, PREMIUM_CONSTANTS:M, HP_CONSTANTS:L, STAMINA_CONSTANTS:S, MANA_CONSTANTS:N, FLEE_CONSTANTS:F, WORLD_EVENT_CONSTANTS:W} = c;
  const full = (rate, cap) => n(e.calculateTimeToCapMs(0, rate, cap) / 3_600_000) + ' hours';
  const turns = [
    table(['Account', 'Turns each second', 'Most turns', 'From empty to full'], [
      ['Everybody', T.REGEN_RATE, T.BANK_CAP, full(T.REGEN_RATE, T.BANK_CAP)],
      ['Champion', M.TURN_REGEN_RATE, M.TURN_BANK_CAP, full(M.TURN_REGEN_RATE, M.TURN_BANK_CAP)]]),
    line('A new adventurer starts', e.calculateCurrentTurns(T.STARTING_TURNS, new Date(0), new Date(0))),
  ];

  const health = [
    line('maximum HP = ', L.BASE_HP, L.HP_PER_VITALITY),
    line('each second = ', L.BASE_PASSIVE_REGEN, L.PASSIVE_REGEN_PER_VITALITY),
    line('each turn of rest = ', L.BASE_REST_HEAL, L.REST_HEAL_PER_VITALITY),
    table(['Vitality', 'Maximum', 'Each second', 'Each turn of rest'], [0, 5, 10, 25, 50, 100].map(v =>
      [v, e.calculateMaxHp({vitalityLevel:v, equipmentHealthBonus:0}), e.calculateRegenPerSecond(v), e.calculateHealPerTurn(v)])),
    line('At 0 HP you wake up', 0),
    line('price = ', e.calculateRecoveryCost(1000) / 1000),
    line('HP afterwards = ', pct(e.calculateRecoveryExitHp(1000) / 1000)),
    line('Below', pct(L.LOW_HP_WARNING_THRESHOLD)),
  ];

  // Three times the average gives any average with the attribute at one.
  const levels = average => [average * 3 - 2, 1, 1];
  const breath = [
    line('average = ', 1, 3),
    line('maximum stamina = ', S.BASE_POOL, S.POOL_PER_SKILL_LEVEL),
    line('each round of a fight = ', S.BASE_REGEN_PER_ROUND, S.REGEN_PER_SKILL_LEVEL),
    line('each second = ', S.PASSIVE_REGEN_PER_SECOND, S.PASSIVE_REGEN_PER_SKILL_LEVEL),
    line('each turn of rest = ', S.REST_HEAL_PER_TURN, S.REST_HEAL_PER_SKILL_LEVEL),
    line('In a fight it comes back', word(2), 1),
    table(['Average', 'Maximum', 'Each second', 'Each round of a fight', 'Each turn of rest'], [1, 5, 10, 25, 50, 67].map(a => {
      const [meleeLevel, rangedLevel, evasionLevel] = levels(a);
      return [a, e.calculateMaxStamina({meleeLevel, rangedLevel, evasionLevel, equipmentStaminaBonus:0}),
        e.calculateStaminaRegenPerSecond(...levels(a)), e.calculateStaminaRegenPerRound(...levels(a)), e.calculateStaminaRestHealPerTurn(...levels(a))];
    })),
  ];
  // Outside of boss fights and expeditions the services pass a fixed one.
  assert.equal(fact(services + 'resourceService.ts', /evasion: map\['evasion'\] \?\? (\d+)/), 1);

  const mana = [
    line('maximum mana = ', N.BASE_POOL, N.POOL_PER_MAGIC_LEVEL),
    line('each round of a fight = ', N.BASE_REGEN_PER_ROUND, N.REGEN_PER_MAGIC_LEVEL),
    line('each second = ', N.PASSIVE_REGEN_PER_SECOND, N.PASSIVE_REGEN_PER_MAGIC_LEVEL),
    line('each turn of rest = ', N.REST_HEAL_PER_TURN, N.REST_HEAL_PER_MAGIC_LEVEL),
    line('In a fight it comes back', word(2)),
    table(['Magic level', 'Maximum', 'Each second', 'Each round of a fight', 'Each turn of rest'], [1, 10, 25, 50, 75, 100].map(l =>
      [l, e.calculateMaxMana({magicLevel:l, equipmentManaBonus:0}), e.calculateManaRegenPerSecond(l), e.calculateManaRegenPerRound(l), e.calculateManaRestHealPerTurn(l)])),
  ];

  const lost = (name, roll) => {
    const r = e.calculateFleeResult({evasionLevel:0, mobLevel:0, maxHp:1000, currentGold:1000}, roll);
    const least = e.calculateFleeResult({evasionLevel:0, mobLevel:0, maxHp:1, currentGold:0}, roll).remainingHp;
    const hp = r.outcome === 'clean_escape' ? pct(r.remainingHp / 1000) + ' of your maximum, at least ' + least : r.remainingHp;
    return [name, hp, pct(r.goldLost / 1000), r.recoveryCost ? n(r.recoveryCost / 1000) + ' turn for each point of maximum HP' : 'Nothing'];
  };
  const wounded = minutes => e.calculatePersistedMobHp(0, 1000, new Date(0), new Date(minutes * 60_000)) / 1000;
  const flee = [
    line('chance = ', pct(F.BASE_FLEE_CHANCE), pct(F.FLEE_CHANCE_PER_LEVEL_DIFF), pct(F.MIN_FLEE_CHANCE), pct(F.MAX_FLEE_CHANCE)),
    table(['Your Evasion against its level', 'Chance to get away'], [
      ...[20, 10, 5].map(d => [d + ' above', pct(e.calculateFleeChance(d, 0))]), ['The same', pct(e.calculateFleeChance(0, 0))],
      ...[5, 10, 20].map(d => [d + ' below', pct(e.calculateFleeChance(0, d))])]),
    table(['Result', 'HP left', 'Gold lost', 'Recovery'], [
      lost('Clean escape', F.BASE_FLEE_CHANCE * 0.9), lost('Wounded escape', 0), lost('Knocked out', F.BASE_FLEE_CHANCE)]),
    line('Of all escapes', pct(1 - F.HIGH_SUCCESS_THRESHOLD)),
    line('An opponent that survived', pct(W.PERSISTED_MOB_REENCOUNTER_CHANCE), pct(wounded(1))),
    line('In an encounter site every opponent', fact(services + 'encounterSiteCombatCore.ts', /mobLevel: (\d+),/)),
  ];
  return {'resources/turns':turns, 'resources/health':health, 'resources/stamina':breath, 'resources/mana':mana, 'resources/flee':flee};
}

export async function reference(game) {
  const o = original(game);
  try {
    const constants = 'packages/shared/src/constants/';
    o.c = {...await o.open('packages/shared/src/index.ts'), ...await o.open(constants + 'combatActionDefinitions.ts'),
      ...await o.open(constants + 'talentTreeDefinitions.ts'), ...await o.open(constants + 'worldEventTemplates.ts'),
      ...await o.open(constants + 'bossTemplateDefinitions.ts')};
    o.e = await o.open('packages/game-engine/src/index.ts');
    const pages = {'':[], ...fights(o), ...progress(o), ...pools(o), ...await goods(o), ...await travels(o), ...await battles(o)};
    const {wikiNavigation} = await o.open('packages/shared/src/wiki/wikiNavigation.ts');
    const address = link => link.replace('/wiki/', '');
    const navigation = wikiNavigation.map(s => ({name:s.label, pages:s.items.map(({label, href}) => ({name:label, address:address(href),
      related:[...o.fact('apps/web/src/app' + href + '/page.tsx', /(?:const \w*[rR]elated\w* = |related=\{)\[([^\]]*)\]/).matchAll(/href: '([^']+)'/g)].map(m => address(m[1]))}))}));
    return {digest:o.digest, navigation, pages:new Map(Object.entries(pages))};
  } finally {
    o.close();
  }
}
