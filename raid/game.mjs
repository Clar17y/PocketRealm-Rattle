// Project a real resolver call onto the fields specified in CONTRACT.md.
import assert from 'node:assert/strict';
import { resolveRaidRound, BASE_ACTION_DEFINITIONS, BOSS_ACTION_DEFINITIONS } from '../ordered/raid/game.mjs';

const playerId = 'player', mobId = 'opponent';
const template = [{ actionId: 'normal_attack', sortOrder: 0 }];
const actionTemplate = [{ actionId: 'boss_physical_attack', targetMode: 'single_target' }];
const defend = BASE_ACTION_DEFINITIONS.defend;
assert.equal(BASE_ACTION_DEFINITIONS.normal_attack.cost.stamina, 20);
assert.equal(BOSS_ACTION_DEFINITIONS.boss_physical_attack.damageMultiplier, 1);
for (let n = 1; n <= 1024; n++) {
  assert.equal(Math.floor(n * (1 - defend.damageReductionPercent)), Math.floor(n * 65 / 100));
}

function stats(hp, defence) {
  return { hp, maxHp: 4096, attack: 20, accuracy: 3, defence, magicDefence: 0,
    dodge: 0, evasion: 0, damageMin: 1, damageMax: 1024, speed: 0,
    critChance: 0, critDamage: 0, damageType: 'physical' };
}

function effects(dot) {
  return dot ? [{ name: 'Burn', stat: 'hp', modifier: 0, damagePerRound: dot,
    roundsRemaining: 1, dotDamageType: 'magic' }] : [];
}

export function game(row, audit = false) {
  const [hp, mobHp, stamina, mana, defence, armour, threat, taunt, turn,
    playerDot, mobDot, playerRoll, raw, critical, mobRoll, reply] = row;
  const player = { playerId, stats: stats(hp, defence), template, actionDefinitions: BASE_ACTION_DEFINITIONS,
    hp, maxHp: 4096, stamina, maxStamina: 100, staminaRegenPerRound: 10, mana, maxMana: 50,
    manaRegenPerRound: 5, templateRound: turn, activeEffects: effects(playerDot),
    healTargetPlayerId: null, availablePotions: [] };
  const mob = { id: mobId, mobTemplateId: 'opponent', name: 'Opponent', prefix: null,
    hp: mobHp, maxHp: 4096, stats: stats(mobHp, armour), actionTemplate, activeEffects: effects(mobDot) };
  const input = { roundNumber: turn, participants: [player], mobs: [mob],
    threatTable: [{ playerId, threat, tauntRoundsRemaining: taunt }] };

  // Record actual callbacks. Unused inputs do not move the cursor. A tag
  // records both the callback and its role, even when damage ranges coincide.
  let trace = 0;
  const roll = {
    rollHitChance() {
      if (trace === 0 && stamina >= 20) {
        trace = 1;
        return playerRoll / 1000;
      }
      if (trace !== 0 && trace !== 1 && trace !== 123) throw Error('Unexpected hit draw');
      trace = trace * 10 + 4;
      return mobRoll / 1000;
    },
    rollDamage(min, max) {
      if (min !== 1 || max !== 1024) throw Error('Unexpected damage range');
      if (trace === 1) {
        trace = 12;
        return raw;
      }
      if (trace % 10 !== 4) throw Error('Unexpected damage draw');
      trace = trace * 10 + 5;
      return reply;
    },
    rollCrit(bonus) {
      if (trace !== 12 || bonus !== 0) throw Error('Unexpected crit draw');
      trace = 123;
      return critical === 1;
    },
  };
  const result = resolveRaidRound(input, roll);
  const p = result.participantResults[0];
  const m = result.mobActionResults[0];
  const phases = result.roundLog.phases;
  const attack = phases.playerAttacks[0];
  const target = phases.mobActions[0]?.targets[0];
  const action = p.wasExhausted ? 0 : !p.hit ? 1 : p.isCritical ? 3 : 2;
  const response = !m ? 0 : target.dodged ? 1 : 2;
  const counter = m?.damageDealt ?? 0;
  let playerTick = 0, mobTick = 0;
  for (const tick of phases.effectTicks) {
    if (tick.targetType === 'player') playerTick = tick.damage;
    else mobTick = tick.damage;
  }
  const after = result.threatTableAfter[0];
  const mobAfter = result.mobsAfter[0]?.hp ?? 0;
  if (audit) {
    assert.equal(p.actionId, action === 0 ? 'defend' : 'normal_attack');
    assert.equal(attack.entryType, action === 0 ? 'exhausted' : 'attack');
    if (action === 0) assert.equal(attack.reason, 'stamina');
    else {
      assert.equal(attack.hitChance, 0.5);
      assert.equal(attack.hitRollValue, playerRoll / 1000);
      assert.equal(attack.totalDamage ?? 0, p.damageDealt);
      assert.equal(attack.crit, action === 3);
    }
    if (response !== 0) {
      assert.equal(target.hitChance, 0.5);
      assert.equal(target.hitRollValue, mobRoll / 1000);
      assert.equal(target.damageTaken, counter);
      assert.equal(target.knockedOut, counter >= hp);
    }
    assert.equal(phases.effectTicks.length, Number(playerTick > 0) + Number(mobTick > 0));
    for (const tick of phases.effectTicks) {
      assert.equal(tick.hpAfter, tick.targetType === 'player' ? p.hpAfter : mobAfter);
    }
    assert.equal(p.activeEffectsAfter.length, 0);
    assert.equal(result.mobsAfter[0]?.activeEffects.length ?? 0, 0);
    assert.equal(result.mobsAfter.length, Number(mobAfter > 0));
    assert.equal(result.mobActionResults.length, Number(mobHp > p.damageDealt));
    assert.equal(p.isDead, p.hpAfter === 0);
    assert.equal(result.roomCleared, mobAfter === 0);
    assert.equal(result.allPlayersDead, p.isDead);
    assert.equal(phases.outcome.mobsKilled, Number(mobAfter === 0));
    assert.equal(phases.outcome.playersKnockedOut, Number(p.isDead));
    assert.equal(phases.outcome.roomCleared, result.roomCleared);
    assert.equal(phases.outcome.wipe, p.isDead);
  }
  return [action, response, trace, p.damageDealt, counter, playerTick, mobTick, p.damageTaken,
    p.hpAfter, mobAfter, p.staminaAfter, p.manaAfter, after.threat, after.tauntRoundsRemaining,
    p.templateRoundAfter];
}
