// Node 24. Pinned original world-boss round resolver with assembly matching
// apps/api/src/services/bossEncounter/resolution.ts (lines 164-251).
import assert from 'node:assert/strict';
import {resolve as resolvePath} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {pinned, shared, stub} from '../../inventory/pinned.mjs';
import {poolBits, reference as tacticsReference} from './tactics-reference.mjs';

const files = {
  shared,
  bossRoundResolver:['packages/game-engine/src/combat/bossRoundResolver.ts',
    '306b8d2e5de9c7e6b9d8a1d35bd5ef9dbf07abb67e824d307d810a88e8ce7962'],
  combatHelpers:['packages/game-engine/src/combat/combatHelpers.ts',
    '8635830e897110f02d8affeb29e894fcd3c5c09f58c3fd947379d5b9a5e3798f'],
  threatSystem:['packages/game-engine/src/combat/threatSystem.ts',
    '19e02e441bf768a4e9e1b3c00373c468a4f03f254d1f73b363a4eac8218d9d3a'],
  bossTemplateDefinitions:['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  actionResolver:['packages/game-engine/src/combat/actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  conditionEvaluator:['packages/game-engine/src/combat/conditionEvaluator.ts',
    'b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
  damageCalculator:['packages/game-engine/src/combat/damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  hpCalculator:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  staminaCalculator:['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  manaCalculator:['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  combatActionDefinitions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  math:['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
};

const pools = ['hp', 'stamina', 'mana'];
const conditions = [null, 'resource_below', 'resource_above', 'has_buff', 'has_debuff', 'no_buff',
  'no_debuff', 'any_debuff', 'any_magic_dot'];
const moves = ['boss_physical_attack', 'boss_magic_attack', 'boss_enrage', 'boss_weaken',
  'boss_arcane_storm', 'boss_heal_self'];
const bosses = new Set([14, 26]);
const maxAttributes = 160;
const maxHpInput = 1037;
const sum = xs => xs.reduce((a, b) => a + b, 0);
const isInt = x => Number.isSafeInteger(x);

export {poolBits};

async function load(game) {
  const url = name => JSON.stringify(pathToFileURL(resolvePath(game, files[name][0])).href);
  const aliases = {
    '@pocketrealm/shared': stub(`export * from ${url('shared')};
      export const CombatantStats = undefined, MobTemplate = undefined;`),
    '@pocketrealm/shared/constants/combatActionDefinitions': 'combatActionDefinitions',
    './gameConstants': 'shared',
    './combatHelpers': 'combatHelpers',
    './threatSystem': 'threatSystem',
    './damageCalculator': 'damageCalculator',
    './actionResolver': 'actionResolver',
    './conditionEvaluator': 'conditionEvaluator',
    '../utils/math': 'math',
  };
  const {urls, close} = pinned(game, files, aliases);
  try {
    const modules = {};
    for (const key of ['shared', 'combatActionDefinitions', 'bossTemplateDefinitions',
      'hpCalculator', 'staminaCalculator', 'manaCalculator', 'damageCalculator',
      'threatSystem', 'bossRoundResolver']) {
      Object.assign(modules, await import(urls[key]));
    }
    return modules;
  } finally {
    close();
  }
}

export async function reference(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const {kit, mobs, actions} = await tacticsReference(game);
  const src = await load(game);
  const ids = actions.map(a => a.id);
  const actionIndex = new Map(ids.map((id, i) => [id, i]));
  assert.equal(mobs[14]?.name, 'Alpha Wolf');
  assert.equal(mobs[26]?.name, 'Ancient Spirit');
  for (const b of bosses) assert.ok(src.BOSS_TEMPLATES[mobs[b].name]);

  function slotData(raw, sortOrder) {
    assert.equal(raw.length, 6);
    const [normal, kind, resource, threshold, then, effect] = raw;
    assert.ok(isInt(normal) && normal >= 0 && normal < ids.length);
    assert.ok(isInt(kind) && kind >= 0 && kind < conditions.length);
    assert.ok(isInt(resource) && resource >= 0 && resource < pools.length);
    assert.ok(isInt(threshold) && threshold >= 0 && threshold <= 100);
    const slot = {id: String(sortOrder), sortOrder, actionId: ids[normal]};
    if (kind) {
      assert.ok(isInt(then) && then >= 0 && then < ids.length);
      const condition = {type: conditions[kind]};
      if (kind <= 2) {
        assert.equal(effect, '-');
        Object.assign(condition, {resource: pools[resource], threshold});
      } else if (kind <= 6) {
        assert.ok(typeof effect === 'string' && effect.length > 0 && !/[\t\r\n]/.test(effect));
        condition.effectName = effect;
      } else {
        assert.equal(effect, '-');
      }
      Object.assign(slot, {condition, thenActionId: ids[then]});
    } else {
      assert.equal(then, ids.length);
      assert.equal(effect, '-');
    }
    return slot;
  }

  function resolve({boss, hp, cap, round = 1, seed, members}) {
    assert.ok(bosses.has(boss), 'unknown boss ' + boss);
    assert.ok(isInt(cap) && cap >= 1);
    const bossHp = hp ?? cap;
    // Rescaling can leave a boss without health before the round begins.
    assert.ok(isInt(bossHp) && bossHp >= 0 && bossHp <= cap);
    assert.ok(isInt(round) && round >= 1);
    assert.ok(seed === (seed >>> 0));
    assert.ok(Array.isArray(members) && members.length >= 1 && members.length <= 64);

    const reqWords = [boss, bossHp, cap, round, seed, members.length];
    const participants = [];
    const threats = [];
    const meta = [];

    for (let i = 0; i < members.length; i++) {
      const m = members[i];
      const {gear, profile, levels, rotation = [], turn = 1, threat = 0} = m;
      const {mask, worn, main, weapon, equipment} = gear;
      assert.ok(Array.isArray(profile) && profile.length === 6
        && profile.every(x => isInt(x) && x >= 0) && sum(profile) <= maxAttributes);
      assert.ok(Array.isArray(levels) && levels.length === 3
        && levels.every(x => isInt(x) && x >= 1 && x <= 100));
      const [vitality, strength, dexterity, intelligence, luck, evasion] = profile;
      const [melee, ranged, magic] = levels;
      const attributes = {vitality, strength, dexterity, intelligence, luck, evasion};
      const skillLevels = {melee, ranged, magic};
      assert.ok(!weapon || skillLevels[weapon.requiredSkill] >= weapon.requiredLevel);

      const maxHp = src.calculateMaxHp({vitalityLevel: vitality, equipmentHealthBonus: equipment.health});
      const maxStamina = src.calculateMaxStamina({
        meleeLevel: melee, rangedLevel: ranged, evasionLevel: evasion, equipmentStaminaBonus: 0,
      });
      const maxMana = src.calculateMaxMana({magicLevel: magic, equipmentManaBonus: 0});
      const staminaRegenPerRound = src.calculateStaminaRegenPerRound(melee, ranged, evasion);
      const manaRegenPerRound = src.calculateManaRegenPerRound(magic);

      const curHp = m.hp ?? maxHp;
      const rawStamina = m.stamina ?? maxStamina;
      const rawMana = m.mana ?? maxMana;
      const curStamina = rawStamina === 0 ? 0 : rawStamina;
      const curMana = rawMana === 0 ? 0 : rawMana;
      assert.ok(isInt(curHp) && curHp >= 0 && curHp <= maxHpInput);
      assert.ok(Number.isFinite(curStamina) && curStamina >= 0 && curStamina <= 1000);
      assert.ok(Number.isFinite(curMana) && curMana >= 0 && curMana <= 1000);
      const threatHalf = Math.round(threat * 2);
      assert.ok(isInt(threatHalf) && threatHalf / 2 === threat);
      assert.ok(isInt(turn) && turn >= 1);

      const template = rotation.length
        ? rotation.map((slot, s) => slotData(slot, s))
        : [slotData([0, 0, 0, 0, ids.length, '-'], 0)];
      const attackSkill = weapon?.requiredSkill ?? 'melee';
      const stats = src.buildPlayerCombatStats(maxHp, maxHp,
        {attackStyle: attackSkill, skillLevel: skillLevels[attackSkill], attributes}, equipment);

      participants.push({
        playerId: String(i),
        stats,
        template,
        actionDefinitions: {...src.BASE_ACTION_DEFINITIONS},
        hp: curHp,
        maxHp,
        stamina: curStamina,
        maxStamina,
        staminaRegenPerRound,
        mana: curMana,
        maxMana,
        manaRegenPerRound,
        templateRound: turn,
        activeEffects: [],
      });
      threats.push(threat === 0 ? 0 : threat);
      meta.push({maxHp, maxStamina, maxMana});

      reqWords.push(
        ...profile, ...levels, mask, main, ...worn,
        curHp, poolBits(curStamina), poolBits(curMana), threatHalf, turn,
        rotation.length, ...rotation.flat(),
      );
    }

    const mob = mobs[boss];
    const bossTemplate = src.BOSS_TEMPLATES[mob.name];
    const bossState = {
      hp: bossHp,
      maxHp: cap,
      stats: {
        hp: bossHp,
        maxHp: cap,
        attack: mob.accuracy,
        accuracy: mob.accuracy,
        defence: mob.defence,
        magicDefence: mob.magicDefence,
        dodge: mob.evasion,
        evasion: 0,
        damageMin: mob.damageMin,
        damageMax: mob.damageMax,
        speed: 0,
        damageType: mob.damageType === 'magic' ? 'magic' : 'physical',
      },
      template: bossTemplate.actions,
      actionDefinitions: bossTemplate.actionDefinitions,
      roundNumber: round,
      activeEffects: [],
    };
    const threatTable = src.initThreatTable(participants.map(p => p.playerId));
    for (let i = 0; i < threats.length; i++) threatTable[i].threat = threats[i];

    const originalRandom = Math.random;
    const rolls = [];
    let cursor = seed, used = 0, result;
    const rng = {
      rollD20() {
        const d20 = src.rollD20();
        rolls.push({d20, usedHitRoll: false});
        return d20;
      },
      rollHit() {
        rolls.at(-1).usedHitRoll = true;
        return Math.random();
      },
      rollDamage(min, max) {
        return src.rollDamage(min, max);
      },
      rollCrit(chance) {
        return src.isCriticalHit(chance);
      },
    };
    try {
      Math.random = () => {
        cursor = (Math.imul(cursor, 1664525) + 1013904223) >>> 0;
        used++;
        return cursor / 2**32;
      };
      result = src.resolveBossRound({boss: bossState, participants, threatTable}, rng);
    } finally {
      Math.random = originalRandom;
    }

    const move = moves.indexOf(result.bossActionId);
    assert.ok(move >= 0, result.bossActionId);
    const targetedSet = new Set(result.bossTargetPlayerIds);
    const threatById = new Map(result.threatTableAfter.map(e => [e.playerId, e.threat]));
    const replyWords = ['OK', result.bossHpAfter, cursor, move];
    const decodedMembers = [];
    let rollIdx = 0;

    for (let i = 0; i < participants.length; i++) {
      const r = result.participantResults[i];
      const action = actionIndex.get(r.actionId);
      assert.ok(action !== undefined, r.actionId);
      const exhausted = Number(r.wasExhausted);
      const hit = Number(r.hit);
      const critical = Number(r.isCritical);
      const targeted = Number(targetedSet.has(r.playerId));
      const threatRaw = threatById.get(r.playerId);
      const threatAfter = threatRaw === 0 ? 0 : threatRaw;
      const threatHalf = Math.round(threatAfter * 2);
      assert.ok(isInt(threatHalf) && threatHalf / 2 === threatAfter);

      const def = actions[action];
      if (participants[i].hp > 0 && def.category === 'offensive' && (def.damageMultiplier ?? 0) > 0) {
        const entry = rolls[rollIdx++];
        assert.ok(entry);
        entry.member = i;
        entry.hit = Boolean(hit);
        entry.critical = Boolean(critical);
        if (entry.d20 === 20) assert.deepEqual([entry.usedHitRoll, entry.hit], [false, true]);
        else if (entry.d20 === 1) assert.deepEqual([entry.usedHitRoll, entry.hit], [false, false]);
        else assert.equal(entry.usedHitRoll, true);
      }

      const staminaAfter = r.staminaAfter === 0 ? 0 : r.staminaAfter;
      const manaAfter = r.manaAfter === 0 ? 0 : r.manaAfter;
      replyWords.push(
        meta[i].maxHp, action, exhausted, hit, critical, targeted,
        r.damageDealt, r.healingDone, r.damageTaken, r.damageAbsorbed,
        r.hpAfter, poolBits(staminaAfter), poolBits(manaAfter), threatHalf, r.templateRoundAfter,
      );
      decodedMembers.push({
        cap: meta[i].maxHp,
        maxStamina: meta[i].maxStamina,
        maxMana: meta[i].maxMana,
        action,
        actionId: r.actionId,
        exhausted,
        hit,
        critical,
        targeted,
        damage: r.damageDealt,
        healing: r.healingDone,
        taken: r.damageTaken,
        absorbed: r.damageAbsorbed,
        hp: r.hpAfter,
        stamina: staminaAfter,
        mana: manaAfter,
        threat: threatAfter,
        threatHalf,
        turn: r.templateRoundAfter,
        isDead: r.isDead,
      });
    }
    assert.equal(rollIdx, rolls.length);

    return {
      request: reqWords.join('\t'),
      reply: replyWords.join('\t'),
      bossHp: result.bossHpAfter,
      bossDefeated: result.bossDefeated,
      allPlayersDead: result.allPlayersDead,
      seed: cursor,
      draws: used,
      move,
      bossActionId: result.bossActionId,
      bossTargetMode: result.bossTargetMode,
      rolls,
      members: decodedMembers,
    };
  }

  return {kit, actions, mobs, resolve};
}
