// Node 24. Run with [--game PATH] [--reference-only | path/to/probe].
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {poolBits, reference} from './bossfight-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals: true, options: {
  game: {type: 'string'}, 'reference-only': {type: 'boolean'},
}});
const compared = !values['reference-only'];
assert.equal(positionals.length, Number(compared),
  'usage: node realm/checks/bossfight_replay.mjs [--game PATH] (--reference-only | PROBE)');
const probe = positionals[0];

const {kit, actions, mobs, resolve} = await reference(values.game);
const random = Math.random;
const ALPHA = 14, SPIRIT = 26;
assert.deepEqual([mobs[ALPHA].name, mobs[SPIRIT].name], ['Alpha Wolf', 'Ancient Spirit']);

const before = word => Math.imul(word - 1013904223, 4276115653) >>> 0;
const slots = (...xs) => xs.map(x => typeof x === 'number' ? [x, 0, 0, 0, 50, '-'] : x);
const below = (pool, pct, yes, no) => [no, 1, pool, pct, yes, '-'];
const above = (pool, pct, yes, no) => [no, 2, pool, pct, yes, '-'];
const effect = (kind, name, yes, no) => [no, kind, 0, 0, yes, name];
const member = (gear, profile, levels, rotation = [], extra) => ({gear, profile, levels, rotation, ...extra});

// Real equipment kits covering unarmed, broken, melee, ranged and magic main hands (serial: Prisma fixture).
const bare = await kit([]), old = await kit([1, 2, 3, 4]);
const sword = await kit([41]), bow = await kit([42]), staff = await kit([43]);
const wolfBlade = await kit([33, 14, 28, 36, 3, 2, 1]);
const wraithBow = await kit([30, 24, 28, 36, 3, 2]);
const lichStaff = await kit([32, 24, 28, 36, 3, 2]);
const brokenMace = await kit([4, 1, 2, 3], [4]), brokenSword = await kit([41, 14], [41]);
const brokenBow = await kit([42, 14], [42]), brokenStaff = await kit([43, 24], [43]);
const handCycle = [bare, sword, bow, staff, wolfBlade, wraithBow, lichStaff, old,
  brokenMace, brokenSword, brokenBow, brokenStaff];

// Attribute profiles bounded by starting 5 + 99 level + 56 achievement = 160.
const starter = [5, 0, 0, 0, 0, 0], evaOne = [5, 0, 0, 0, 0, 1], fragile = [0, 5, 0, 0, 0, 0];
const tank = [104, 0, 0, 0, 0, 0], maxVit = [160, 0, 0, 0, 0, 0];
const swift104 = [0, 0, 0, 0, 0, 104], swift155 = [5, 0, 0, 0, 0, 155], swift160 = [0, 0, 0, 0, 0, 160];
const bruiser = [30, 110, 0, 0, 20, 0], archer = [30, 0, 110, 0, 20, 0];
const mage = [30, 0, 0, 110, 20, 0], balanced = [25, 30, 25, 30, 20, 30];
const novice = [1, 1, 1], mid = [30, 30, 30], veteran = [85, 93, 97], capLvl = [100, 100, 100];

const requests = [], answers = [], executed = new Set();
const counts = {
  alphaSlot0: 0, alphaSlot1: 0, alphaSlot2: 0, alphaSlot3: 0,
  spiritSlot0: 0, spiritSlot1: 0, spiritSlot2: 0, spiritSlot3: 0,
  size1: 0, size2: 0, size5: 0, size8: 0, size33: 0, size64: 0,
  nat20: 0, nat1: 0, ordinaryHit: 0, ordinaryMiss: 0, critical: 0,
  overkill: 0, overkillFollowup: 0, bossDefeated: 0,
  exhaustedStamina: 0, exhaustedMana: 0, exhaustedBoth: 0, staminaPotionBelowCost: 0,
  counterVsPhysical: 0, counterVsMagic: 0, wardVsMagic: 0, wardVsPhysical: 0,
  tauntSingle: 0, tauntMulti: 0, threatTie: 0, negativeThreatIn: 0, negativeThreatOut: 0,
  healAllyLowest: 0, healAllyTie: 0, healAllySolo: 0, negativeHealing: 0, minorHealFull: 0,
  stackedDefenceBuffs: 0, weakenMinDamage: 0, areaAttack: 0, arcaneStorm: 0,
  bossHealBelowCap: 0, bossHealAtCap: 0, bossStartsBeaten: 0, bothSidesDown: 0,
  deadBeforeRound: 0, roundDeaths: 0, fullWipe: 0,
  poolAboveMax: 0, fractionalCondition: 0,
  condNoBuff: 0, condNoDebuff: 0, condHasBuff: 0, condHasDebuff: 0, condAnyDebuff: 0, condAnyMagicDot: 0,
  templateWrap: 0,
  handUnarmed: 0, handBroken: 0, handMelee: 0, handRanged: 0, handMagic: 0,
  evasionAbove100: 0, chainRounds: 0,
};
const condKeys = {3: 'condHasBuff', 4: 'condHasDebuff', 5: 'condNoBuff',
  6: 'condNoDebuff', 7: 'condAnyDebuff', 8: 'condAnyMagicDot'};
let totalMembers = 0;

function isWorkingMainHand(gear) {
  if (!gear.main) return false;
  return gear.main <= 4 ? Boolean(gear.mask & (1 << (gear.main - 1))) : gear.worn[0] === gear.main;
}

function intendedAction(slot, hp, maxHp, stamina, maxStamina, mana, maxMana) {
  const [normal, kind, pool, pct, then] = slot;
  if (!kind) return normal;
  if (kind === 5 || kind === 6) return then;
  if (kind === 1 || kind === 2) {
    const [cur, max] = pool === 0 ? [hp, maxHp] : pool === 1 ? [stamina, maxStamina] : [mana, maxMana];
    const ratio = max > 0 ? (cur / max) * 100 : 0;
    return (kind === 1 ? ratio < pct : ratio > pct) ? then : normal;
  }
  return normal;
}

function record(args, isChain = false) {
  const seed = args.seed ?? (Math.imul(requests.length + 1, 0x9e3779b1) >>> 0);
  const full = {...args, seed};
  const out = resolve(full);
  requests.push(out.request);
  answers.push(out.reply);
  totalMembers += full.members.length;
  if (isChain) counts.chainRounds++;

  counts[(full.boss === ALPHA ? 'alphaSlot' : 'spiritSlot') + ((full.round - 1) % 4)]++;
  const sizeKey = 'size' + full.members.length;
  if (sizeKey in counts) counts[sizeKey]++;

  for (const r of out.rolls) {
    if (r.d20 === 20) counts.nat20++;
    else if (r.d20 === 1) counts.nat1++;
    else counts[r.hit ? 'ordinaryHit' : 'ordinaryMiss']++;
  }

  let runningBossHp = full.hp ?? full.cap, totalDmg = 0;
  let aliveBefore = 0, aliveTaunters = 0, rallies = 0, fortifies = 0, enhFortitudes = 0;
  const aliveCandidates = [], aliveTaunterThreats = [];

  for (let i = 0; i < full.members.length; i++) {
    const m = full.members[i], om = out.members[i];
    const prevHp = m.hp ?? om.cap, prevStam = m.stamina ?? om.maxStamina, prevMana = m.mana ?? om.maxMana;
    const prevThreat = m.threat ?? 0, prevTurn = m.turn ?? 1, rot = m.rotation ?? [];

    if (om.critical) counts.critical++;
    if (prevThreat < 0) counts.negativeThreatIn++;
    if (om.threat < 0) counts.negativeThreatOut++;
    if (om.healing < 0) counts.negativeHealing++;
    if (prevStam > om.maxStamina || prevMana > om.maxMana) counts.poolAboveMax++;
    if (m.profile[5] > 100 && Math.floor((m.levels[0] + m.levels[1] + m.profile[5]) / 3) > 100) {
      assert.ok(om.maxStamina > 400);
      counts.evasionAbove100++;
    }

    if (!m.gear.main) counts.handUnarmed++;
    else if (!isWorkingMainHand(m.gear)) counts.handBroken++;
    else counts['hand' + m.gear.weapon.requiredSkill[0].toUpperCase() + m.gear.weapon.requiredSkill.slice(1)]++;

    if (prevHp <= 0) {
      assert.equal(om.action, 3);
      assert.equal(om.turn, prevTurn + 1);
      if (om.stamina > prevStam || om.mana > prevMana) counts.deadBeforeRound++;
      continue;
    }

    aliveBefore++;
    if (om.hp === 0) counts.roundDeaths++;
    if (!om.exhausted) executed.add(om.action);
    if (prevTurn > Math.max(1, rot.length)) counts.templateWrap++;

    const slot = rot.length ? rot[(prevTurn - 1) % rot.length] : [0, 0, 0, 0, 50, '-'];
    const [, kind, pool, pct] = slot;
    if (condKeys[kind]) counts[condKeys[kind]]++;
    if ((kind === 1 || kind === 2) && pool > 0) {
      const [x, max] = pool === 1 ? [prevStam, om.maxStamina] : [prevMana, om.maxMana];
      const met = v => kind === 1 ? (v / max) * 100 < pct : (v / max) * 100 > pct;
      if (met(x) !== met(Math.floor(x))) counts.fractionalCondition++;
    }

    if (om.exhausted) {
      assert.equal(om.action, 3);
      const {stamina: sCost, mana: mCost} = actions[intendedAction(slot, prevHp, om.cap,
        prevStam, om.maxStamina, prevMana, om.maxMana)].cost;
      const lackS = prevStam < sCost, lackM = prevMana < mCost;
      if (lackS && lackM) counts.exhaustedBoth++;
      else if (lackS) counts.exhaustedStamina++;
      else if (lackM) counts.exhaustedMana++;
    } else {
      if (om.action === 7 && prevStam < actions[7].cost.stamina) counts.staminaPotionBelowCost++;
      if (om.action === 36 && prevHp === om.cap) { assert.equal(om.healing, 0); counts.minorHealFull++; }
      if (om.action === 47) { aliveTaunters++; aliveTaunterThreats.push(om.threat); }
      if (om.action === 49) rallies++;
      if (om.action === 48) fortifies++;
      if (om.action === 39) enhFortitudes++;
    }

    if (runningBossHp <= 0 && actions[om.action].category === 'offensive'
        && (actions[om.action].damageMultiplier ?? 0) > 0) counts.overkillFollowup++;
    runningBossHp -= om.damage;
    totalDmg += om.damage;

    if (om.targeted) {
      const bossIsMagic = out.move === 1 || out.move === 3 || out.move === 4;
      if (om.action === 4) {
        assert.ok(bossIsMagic ? om.taken > 0 : om.taken === 0);
        counts[bossIsMagic ? 'counterVsMagic' : 'counterVsPhysical']++;
      }
      if (om.action === 5) {
        assert.ok(bossIsMagic ? om.taken === 0 : om.taken > 0);
        counts[bossIsMagic ? 'wardVsMagic' : 'wardVsPhysical']++;
      }
      if (out.move === 3 && om.action !== 5) { assert.equal(om.taken, 1); counts.weakenMinDamage++; }
    }
    aliveCandidates.push(om.threat);
  }

  // Classify Heal Ally target patterns on alive casters (pre-heal HP snapshot).
  const simHp = full.members.map((m, i) => m.hp ?? out.members[i].cap);
  for (let i = 0; i < full.members.length; i++) {
    const om = out.members[i];
    if (simHp[i] <= 0 || om.exhausted) continue;
    if (om.action === 36 || om.action === 45) simHp[i] += om.healing;
    else if (om.action === 42) {
      const others = simHp.map((h, j) => [j, h]).filter(([j, h]) => j !== i && h > 0);
      if (!others.length) { counts.healAllySolo++; simHp[i] += om.healing; }
      else {
        const minHp = Math.min(...others.map(([, h]) => h));
        const tied = others.filter(([, h]) => h === minHp);
        if (tied.length > 1) counts.healAllyTie++;
        else if (others.length > 1) counts.healAllyLowest++;
        simHp[tied[0][0]] += om.healing;
      }
    }
  }

  if (totalDmg > (full.hp ?? full.cap)) counts.overkill++;
  if (out.bossDefeated) {
    assert.ok(out.members.every(m => !m.targeted && m.taken === 0));
    counts.bossDefeated++;
  } else {
    if (out.move === 0 && out.bossTargetMode === 'aoe' && aliveBefore > 1) counts.areaAttack++;
    if (out.move === 4 && aliveBefore > 0) counts.arcaneStorm++;
    if (out.move === 5) {
      const hpAfterAttacks = Math.max(0, (full.hp ?? full.cap) - totalDmg);
      if (hpAfterAttacks < full.cap) { assert.ok(out.bossHp > hpAfterAttacks); counts.bossHealBelowCap++; }
      else { assert.equal(out.bossHp, full.cap); counts.bossHealAtCap++; }
    }
    if (out.move === 0 || out.move === 1 || out.move === 3 || out.move === 4) {
      if (aliveTaunters === 1) counts.tauntSingle++;
      else if (aliveTaunters >= 2) counts.tauntMulti++;
      const pool = aliveTaunters > 0 ? aliveTaunterThreats : aliveCandidates;
      if (pool.length >= 2 && pool.filter(x => x === Math.max(...pool)).length >= 2) counts.threatTie++;
    }
    if (rallies >= 2 && fortifies >= 1 && enhFortitudes >= 1 && out.bossTargetMode === 'aoe') {
      counts.stackedDefenceBuffs++;
    }
  }
  if (aliveBefore > 0 && out.allPlayersDead) counts.fullWipe++;
  return out;
}

// 0. Verify resolve() does not mutate caller arguments.
{
  const args = {boss: ALPHA, hp: 300, cap: 300, round: 1, seed: 12345,
    members: [member(wolfBlade, [...bruiser], [...mid], slots(47, 49, 48),
      {hp: 200, stamina: 80, mana: 50, threat: 12.5, turn: 2})]};
  const snap = JSON.stringify(args);
  record(args);
  assert.equal(JSON.stringify(args), snap, 'resolve mutated caller arguments');
}

// 1. Both bosses across every rotation slot (0..3), plus boss heal_self at and near cap.
for (const boss of [ALPHA, SPIRIT]) {
  for (const round of [1, 2, 3, 4]) {
    record({boss, hp: 1000, cap: 1200, round, members: [
      member(wolfBlade, bruiser, mid, slots(4)), member(wraithBow, archer, mid, slots(5)),
      member(lichStaff, mage, mid, slots(3)), member(bare, starter, novice, slots(0)),
      member(old, tank, mid, slots(1)),
    ]});
  }
}
for (const hp of [600, 590]) {
  record({boss: SPIRIT, hp, cap: 600, round: 4, members: [member(bare, starter, novice, slots(3))]});
}

// 2. Deterministic Natural 1 (misses max accuracy) and Natural 20 (hits min accuracy).
assert.equal(record({boss: ALPHA, hp: 500, cap: 500, round: 1, seed: before(0),
  members: [member(wolfBlade, bruiser, capLvl, slots(2))]}).members[0].hit, 0);
assert.equal(record({boss: SPIRIT, hp: 500, cap: 500, round: 1, seed: before(0xffffffff),
  members: [member(bare, starter, novice, slots(0))]}).members[0].hit, 1);

// 3. Every one of the 50 actions executed at least once across both bosses and all hand types.
for (const [batch, boss] of [[0, ALPHA], [25, SPIRIT]]) {
  const members = Array.from({length: 25}, (_, k) => {
    const id = batch + k;
    return member(handCycle[id % handCycle.length], [bruiser, archer, mage, balanced, tank][id % 5],
      capLvl, slots(id), {hp: 150, stamina: 250, mana: 250});
  });
  record({boss, hp: 5000, cap: 5000, round: 1, members});
}

// 4. Overkill of the boss (damage beyond HP counts, later members still attack, boss does not act).
for (const [boss, round] of [[ALPHA, 4], [SPIRIT, 3], [SPIRIT, 4]]) {
  const out = record({boss, hp: 5, cap: 600, round, seed: before(0xffffffff), members: [
    member(wolfBlade, bruiser, capLvl, slots(22)), member(wraithBow, archer, capLvl, slots(33)),
    member(lichStaff, mage, capLvl, slots(43)), member(brokenMace, bruiser, capLvl, slots(20)),
    member(brokenStaff, mage, capLvl, slots(46)),
  ]});
  assert.deepEqual([out.bossDefeated, out.bossHp], [true, 0]);
}

// 5. Exhausted fallback (lack of stamina, mana, both) and stamina potion below its cost.
const exhaustOut = record({boss: ALPHA, hp: 500, cap: 500, round: 1, members: [
  member(bare, starter, novice, slots(0), {stamina: 9.5, mana: 50}),
  member(staff, starter, novice, slots(34), {stamina: 100, mana: 14.5}),
  member(sword, starter, novice, slots(21), {stamina: 24, mana: 14}),
  member(bow, starter, novice, slots(48), {stamina: 14.9, mana: 9.9}),
  member(bare, starter, novice, slots(7), {stamina: 2.5, mana: 0}),
  member(bare, starter, novice, slots(7), {stamina: 0, mana: 0}),
  member(bare, starter, novice, slots(6), {stamina: 4, mana: 50}),
  member(bare, starter, novice, slots(49), {stamina: 24, mana: 15}),
]});
assert.deepEqual(exhaustOut.members.map(m => [m.action, m.exhausted]),
  [[3, 1], [3, 1], [3, 1], [3, 1], [7, 0], [7, 0], [3, 1], [3, 1]]);

// 6. Taunt alone, multi-taunt (unequal and tied), threat ties, negative threat.
const singleTaunt = record({boss: ALPHA, hp: 500, cap: 500, round: 1, members: [
  member(bare, tank, novice, slots(3), {threat: 2000}),
  member(bare, tank, novice, slots(47), {threat: 0}),
]});
assert.deepEqual(singleTaunt.members.map(m => m.targeted), [0, 1]);
assert.equal(singleTaunt.members[1].threat, 500);

assert.deepEqual(record({boss: SPIRIT, hp: 500, cap: 500, round: 1, members: [
  member(bare, tank, novice, slots(47), {threat: 10}),
  member(bare, tank, novice, slots(47), {threat: 25.5}),
  member(bare, tank, novice, slots(3), {threat: 5000}),
]}).members.map(m => m.targeted), [0, 1, 0]);

assert.deepEqual(record({boss: ALPHA, hp: 500, cap: 500, round: 1, members: [
  member(bare, tank, novice, slots(47), {threat: 15}),
  member(bare, tank, novice, slots(47), {threat: 15}),
]}).members.map(m => m.targeted), [1, 0]);

assert.deepEqual(record({boss: SPIRIT, hp: 500, cap: 500, round: 1, members: [
  member(bare, tank, novice, slots(3), {hp: 0, threat: 999}),
  member(bare, tank, novice, slots(3), {threat: -25}),
  member(bare, tank, novice, slots(3), {threat: -10.5}),
  member(bare, tank, novice, slots(3), {threat: -10.5}),
  member(bare, tank, novice, slots(3), {threat: -30}),
]}).members.map(m => m.targeted), [0, 0, 1, 0, 0]);

// 7. Heal Ally (lowest other, ties, only caster alive), Minor Heal at full HP, negative healing (hp > cap).
const healLowest = record({boss: ALPHA, hp: 500, cap: 500, round: 3, members: [
  member(staff, tank, mid, slots(42), {hp: 50, mana: 100}),
  member(bare, tank, mid, slots(3), {hp: 300}),
  member(bare, tank, mid, slots(3), {hp: 120}),
  member(bare, tank, mid, slots(3), {hp: 200}),
  member(staff, starter, mid, slots(36), {hp: 125, mana: 100}),
]});
assert.ok(healLowest.members[0].hp === 50 && healLowest.members[2].hp > 120 && healLowest.members[4].healing === 0);

const healTie = record({boss: ALPHA, hp: 500, cap: 500, round: 3, members: [
  member(staff, tank, mid, slots(42), {hp: 100, mana: 100}),
  member(bare, tank, mid, slots(3), {hp: 0}),
  member(bare, tank, mid, slots(3), {hp: 150}),
  member(bare, tank, mid, slots(3), {hp: 150}),
  member(bare, tank, mid, slots(3), {hp: 250}),
]});
assert.ok(healTie.members[2].hp > 150 && healTie.members[3].hp === 150);

assert.ok(record({boss: ALPHA, hp: 500, cap: 500, round: 3,
  members: [member(staff, tank, mid, slots(42), {hp: 200, mana: 100})]}).members[0].healing > 0);
const healSolo2 = record({boss: ALPHA, hp: 500, cap: 500, round: 3, members: [
  member(staff, tank, mid, slots(42), {hp: 200, mana: 100}),
  member(bare, tank, mid, slots(0, 1), {hp: 0, stamina: 20, mana: 10, turn: 3}),
]});
assert.ok(healSolo2.members[0].healing > 0 && healSolo2.members[1].turn === 4);

const negHeal = record({boss: ALPHA, hp: 500, cap: 500, round: 3, members: [
  member(staff, starter, mid, slots(42), {hp: 500, mana: 100}),
  member(bare, starter, mid, slots(3), {hp: 300}),
  member(staff, starter, mid, slots(36), {hp: 400, mana: 100}),
  member(staff, starter, mid, slots(45), {hp: 350, mana: 100}),
  member(bare, starter, mid, slots(3), {hp: 1037}),
]});
assert.deepEqual(negHeal.members.map(m => m.healing), [-175, 0, -275, -225, 0]);
assert.deepEqual(negHeal.members.map(m => m.hp), [500, 125, 125, 125, 1037]);
assert.deepEqual(negHeal.members.map(m => m.threat), [-87.5, 0, -137.5, -112.5, 0]);

// 8. Stacked Rally + Fortify + Enhanced Fortitude against physical AoE and Arcane Storm.
for (const [boss, round] of [[ALPHA, 4], [SPIRIT, 3]]) {
  record({boss, hp: 1000, cap: 1000, round, members: [
    member(sword, balanced, mid, slots(49), {stamina: 100, mana: 100}),
    member(bow, balanced, mid, slots(49), {stamina: 100, mana: 100}),
    member(staff, balanced, mid, slots(49), {stamina: 100, mana: 100}),
    member(old, balanced, mid, slots(48), {stamina: 100, mana: 100}),
    member(lichStaff, balanced, mid, slots(39), {stamina: 100, mana: 100}),
  ]});
}

// 9. Deaths during the round, pre-dead member regenerating & advancing, and full wipe.
assert.equal(record({boss: ALPHA, hp: 500, cap: 500, round: 4, members: [
  member(bare, fragile, novice, slots(3), {hp: 1}),
  member(bare, fragile, novice, slots(0), {hp: 1}),
  member(bare, fragile, novice, slots(0, 1, 2), {hp: 0, stamina: 10, mana: 5, turn: 5}),
]}).allPlayersDead, true);

// 10. Fractional pool conditions, pools above max, evasion > 100, effect conditions, template wrap.
const condOut = record({boss: ALPHA, hp: 1000, cap: 1000, round: 3, members: [
  member(bare, evaOne, novice, slots(above(1, 34, 0, 3)), {stamina: 35.2, mana: 50}),
  member(bare, evaOne, novice, slots(below(1, 34, 3, 0)), {stamina: 35.2, mana: 50}),
  member(staff, evaOne, novice, slots(above(2, 17, 1, 3)), {stamina: 50, mana: 9.15}),
  member(staff, evaOne, novice, slots(below(2, 17, 3, 1)), {stamina: 50, mana: 9.15}),
  member(bare, starter, novice, slots(above(1, 100, 0, 3)), {stamina: 950.5, mana: 1000}),
  member(bare, swift104, capLvl, slots(3), {stamina: 390}),
  member(bare, swift155, capLvl, slots(22), {stamina: 454}),
  member(bare, swift160, capLvl, slots(3), {stamina: 500, mana: 400}),
]});
assert.deepEqual(condOut.members.slice(0, 5).map(m => m.action), [0, 0, 1, 1, 0]);
assert.deepEqual([condOut.members[4].stamina, condOut.members[4].mana], [100, 53]);
assert.deepEqual(condOut.members.slice(5).map(m => m.maxStamina), [403, 454, 460]);
assert.equal(condOut.members[7].stamina, 460);

const effOut = record({boss: SPIRIT, hp: 1000, cap: 1000, round: 1, members: [
  member(bare, balanced, mid, slots(3, effect(5, 'Battle Cry', 1, 3), 3), {turn: 5}),
  member(bare, balanced, mid, slots(effect(6, 'Weakened', 2, 3), 3), {turn: 7}),
  member(bare, balanced, mid, slots(3, effect(3, 'Battle Cry', 3, 12)), {turn: 4}),
  member(bow, balanced, mid, slots(3, effect(4, 'Weakened', 3, 23)), {turn: 6}),
  member(staff, balanced, mid, slots(effect(7, '-', 3, 34), 3), {turn: 9}),
  member(staff, balanced, mid, slots(3, effect(8, '-', 3, 37)), {turn: 10}),
  member(bare, starter, novice, [], {turn: 4}),
  member(brokenBow, archer, mid, slots(23, 26), {turn: 3}),
]});
assert.deepEqual(effOut.members.map(m => m.action), [1, 2, 12, 23, 34, 37, 0, 23]);

// 11. Party size 33 across both bosses.
{
  const members = Array.from({length: 33}, (_, i) => member(
    handCycle[i % handCycle.length], [bruiser, archer, mage, balanced, swift155, maxVit][i % 6],
    i % 3 ? veteran : capLvl,
    [slots(0, 1, 2), slots(12, 23, 34), slots(47, 48, 49), slots(42, 36, 5), slots(4, 21, 32)][i % 5],
    {turn: 1 + (i % 7), threat: i % 5 === 0 ? -i / 2 : i * 3.5},
  ));
  record({boss: ALPHA, hp: 9900, cap: 9900, round: 4, members});
  record({boss: SPIRIT, hp: 19800, cap: 19800, round: 2, members});
}

// 12. Multi-round chains: whole fights of both bosses with parties of 1, 5 and 64 (max 40 rounds).
function makeParty(size, boss) {
  if (size === 1) {
    return [member(boss === ALPHA ? wolfBlade : staff,
      boss === ALPHA ? [40, 100, 0, 0, 20, 0] : [20, 0, 0, 60, 0, 80],
      boss === ALPHA ? mid : novice,
      boss === ALPHA ? slots(12, 1, 17, 4) : slots(34, 3, 5, 36))];
  }
  const rots = boss === ALPHA
    ? [slots(12, 1, 17, 4), slots(47, 48, 0, 4), slots(23, 26, 31, 49), slots(34, 42, 36, 49),
      slots(above(1, 25, 22, 7), below(0, 60, 36, 2), 14, 3)]
    : [slots(34, 5, 5, 43), slots(47, 42, 5, 12), slots(23, 5, 5, 31),
      slots(below(0, 75, 42, 34), 39, 5, 46), slots(above(2, 20, 37, 8), 1, 5, 21)];
  const kits = [wolfBlade, old, wraithBow, lichStaff, sword, bow, staff, bare, brokenSword];
  const profs = [bruiser, tank, archer, mage, balanced, swift155];
  return Array.from({length: size}, (_, i) =>
    member(kits[i % kits.length], profs[i % profs.length], i % 4 === 0 ? capLvl : mid, rots[i % rots.length]));
}

const chainCaps = {[ALPHA]: {1: 220, 5: 1500, 64: 19200}, [SPIRIT]: {1: 600, 5: 3000, 64: 38400}};
for (const boss of [ALPHA, SPIRIT]) {
  for (const size of [1, 5, 64]) {
    const cap = chainCaps[boss][size];
    let bossHp = cap, seed = Math.imul(boss * 100 + size, 0x9e3779b1) >>> 0;
    let members = makeParty(size, boss);
    for (let round = 1; round <= 40; round++) {
      const out = record({boss, hp: bossHp, cap, round, seed, members}, true);
      bossHp = out.bossHp;
      seed = out.seed;
      members = members.map((m, i) => ({...m, hp: out.members[i].hp, stamina: out.members[i].stamina,
        mana: out.members[i].mana, threat: out.members[i].threat, turn: out.members[i].turn}));
      if (out.bossDefeated || out.allPlayersDead) break;
    }
  }
}

// 13. A boss that rescaling left without health. The living still act, then it falls without a move.
for (const boss of [ALPHA, SPIRIT]) {
  for (const round of [1, 2, 3, 4]) {
    const out = record({boss, hp: 0, cap: 600, round, members: [
      member(wolfBlade, bruiser, capLvl, slots(22)), member(lichStaff, mage, capLvl, slots(36), {hp: 40, mana: 100}),
      member(bare, starter, novice, slots(47)), member(bare, tank, novice, slots(0), {hp: 0, turn: 3}),
    ]});
    assert.deepEqual([out.bossDefeated, out.allPlayersDead, out.bossHp], [true, false, 0]);
    assert.ok(out.draws > 0 && out.members[1].healing > 0 && out.members[2].threat === 500);
    counts.bossStartsBeaten++;
    const down = record({boss, hp: 0, cap: 600, round, members: [
      member(bare, starter, novice, slots(0), {hp: 0}), member(sword, starter, novice, slots(1), {hp: 0}),
    ]});
    assert.deepEqual([down.bossDefeated, down.allPlayersDead, down.bossHp, down.draws], [true, true, 0, 0]);
    counts.bothSidesDown++;
  }
}

assert.equal(Math.random, random);
assert.equal(executed.size, 50, 'Missing executed actions: ' +
  [...actions.keys()].filter(i => !executed.has(i)).join(','));
for (const [key, count] of Object.entries(counts)) assert.ok(count > 0, 'Missing coverage for ' + key);

// 14. Native refusal requests (sent in the same single probe process).
const sample = resolve({boss: ALPHA, hp: 300, cap: 300, round: 1, seed: 1,
  members: [member(bare, starter, novice, slots(0))]}).request.split('\t');
assert.deepEqual([sample.length, sample[29], sample[33], sample[34]], [41, '125', '1', '1']);
const memberTail = sample.slice(6);
const withField = (idx, val) => { const a = [...sample]; a[idx] = String(val); return a.join('\t'); };
const withSlot = slot => [...sample.slice(0, 35), ...slot].join('\t');
const refusalRequests = [
  [ALPHA, 300, 300, 1, 1, 0].join('\t'),
  [ALPHA, 300, 300, 1, 1, 65, ...Array(65).fill(memberTail).flat()].join('\t'),
  withField(0, 0), withField(0, 107),
  [ALPHA, 0, 0, 1, 1, 1, ...memberTail].join('\t'), withField(1, 301),
  withField(3, 0), withField(33, 0), withField(29, 1038),
  withField(30, poolBits(NaN)), withField(31, poolBits(NaN)),
  withField(30, poolBits(Infinity)), withField(31, poolBits(-Infinity)),
  withField(30, poolBits(-1)), withField(31, poolBits(-0.5)),
  withField(30, poolBits(1001)), withField(31, poolBits(1000.5)),
  withSlot([50, 0, 0, 0, 50, '-']), withSlot([0, 9, 0, 0, 1, '-']),
  withSlot([0, 1, 0, 101, 1, '-']), withSlot([0, 1, 0, 50, 50, '-']),
  sample.slice(0, -1).join('\t'), sample.join('\t') + '\t0', withField(0, 'x'),
];

const allRequests = [...requests, ...refusalRequests];
const allExpected = [...answers, ...refusalRequests.map(() => 'ERR')];
const headerFields = ['bossHp', 'seed', 'move'];
const memberFields = ['cap', 'action', 'exhausted', 'hit', 'critical', 'targeted',
  'damage', 'healing', 'taken', 'absorbed', 'hp', 'staminaBits', 'manaBits', 'threat', 'turn'];

function compare(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(), '', 'missing final LF');
  assert.equal(lines.length, allExpected.length, 'probe row count');
  for (let i = 0; i < allExpected.length; i++) {
    const expected = allExpected[i], line = lines[i];
    if (expected === 'ERR') {
      if (line.startsWith('ERR\t') && line.length > 4) continue;
      throw Error('row ' + (i + 1) + ' status expected ERR got ' + JSON.stringify(line) +
        ' input [' + allRequests[i].slice(0, 120) + ']');
    }
    if (line === expected) continue;
    const actual = line.split('\t'), wanted = expected.split('\t');
    let j = 0;
    while (j < wanted.length && wanted[j] === actual[j]) j++;
    const offset = j - 1 - headerFields.length;
    const field = j === 0 ? 'status' : offset < 0 ? headerFields[j - 1]
      : 'member ' + (1 + Math.floor(offset / memberFields.length)) + ' ' + memberFields[offset % memberFields.length];
    throw Error('row ' + (i + 1) + ' ' + field + ' expected ' + wanted[j] + ' got ' + actual[j] +
      ' input [' + allRequests[i].slice(0, 120) + ']' + (actual[0] === 'ERR' ? ' ' + line : ''));
  }
}

const input = allRequests.join('\n') + '\n';
const expectedDigestText = allExpected.join('\n') + '\n';
if (compared) {
  compare(execFileSync(probe, [], {
    input, encoding: 'utf8', timeout: 120000, env: {}, maxBuffer: 64 * 1024**2,
  }));
}

// 15. Negative controls on compare().
const controlLines = [...answers, ...refusalRequests.map(() => 'ERR\trefused')];
const controlOutput = controlLines.join('\n') + '\n';
compare(controlOutput);

let controls = 0;
const expectControl = (mutated, pattern) => { assert.throws(() => compare(mutated), pattern); controls++; };
const mutateField = (rowIdx, colIdx, replacement) => {
  const copy = [...controlLines], parts = copy[rowIdx].split('\t');
  parts[colIdx] = replacement;
  copy[rowIdx] = parts.join('\t');
  return copy.join('\n') + '\n';
};
expectControl(controlOutput.slice(0, -1), /missing final LF/);
expectControl(controlOutput.slice(controlOutput.indexOf('\n') + 1), /probe row count/);
for (const [col, name] of [[1, 'bossHp'], [2, 'seed'], [3, 'move']]) {
  expectControl(mutateField(0, col, '999999999'), new RegExp('row 1 ' + name + ' expected'));
}
for (const name of ['action', 'damage', 'healing', 'absorbed', 'hp', 'staminaBits', 'manaBits', 'threat']) {
  expectControl(mutateField(0, 4 + memberFields.indexOf(name), '999999999'),
    new RegExp('row 1 member 1 ' + name + ' expected'));
}
const firstRefusalRow = answers.length;
expectControl(mutateField(firstRefusalRow, 0, 'OK'), new RegExp('row ' + (firstRefusalRow + 1) + ' status expected ERR'));
expectControl(controlLines.with(firstRefusalRow, 'ERR').join('\n') + '\n',
  new RegExp('row ' + (firstRefusalRow + 1) + ' status expected ERR'));

const hash = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({
  revision, compared, rows: requests.length, members: totalMembers,
  refusals: refusalRequests.length, controls, actionsExecuted: executed.size, counts,
  input_sha256: hash(input), output_sha256: hash(expectedDigestText),
}));
