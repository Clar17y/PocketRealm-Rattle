// Node 24. Use the original seed, converter, action engine and durability filter.
// The harness picks explicit opponents. No spawn, loot, flee or storage calls.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {database, pinned, shared, stub} from '../../inventory/pinned.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {converter, damage, runTemplateCombat} = await import('../../measure/combat.mjs');
const {applyEncounterRoleModifiers, applyMobPrefix, keys} = await import('../../prefixes/game.mjs');
// The outfit and kit fixtures bind equipmentService to different Prisma stubs.
// With supplied equipment the caller has already run the outfit service.
const supplied = new URL(import.meta.url).searchParams.has('supplied');
const {kit} = supplied ? {} : await import('./kit-reference.mjs');
const source = pinned(fileURLToPath(new URL('../../game/', import.meta.url)), {
  shared,
  actions: ['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  hp: ['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  stamina: ['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana: ['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  durability: ['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
}, {
  crypto: stub("let id = 0; export const randomUUID = () => 'seed-' + ++id;"),
  './ids':'ids', '@pocketrealm/shared':'shared', './gameConstants':'shared',
  '@pocketrealm/database':database,
  './equipmentService':stub('export function invalidateEquipmentCache() { throw Error("Unexpected write"); }'),
});
const {getAllMobTemplates} = await import(source.urls.mobs);
const {SKILL_POINT_CONSTANTS} = await import(source.urls.shared);
const {ALWAYS_AVAILABLE_ACTION_IDS, BASE_ACTION_DEFINITIONS} = await import(source.urls.actions);
const {calculateMaxHp} = await import(source.urls.hp);
const {calculateMaxStamina, calculateStaminaRegenPerRound} = await import(source.urls.stamina);
const {calculateMaxMana, calculateManaRegenPerRound} = await import(source.urls.mana);
const {countCombatHits} = await import(source.urls.durability);
source.close();

export const mobs = getAllMobTemplates().filter(m => !m.isExpeditionMob);
assert.equal(mobs.length, 107);
assert.deepEqual(mobs.flatMap((m,i) => m.isBoss ? [i] : []), [14,26]);
assert.equal(keys.length, 11);

const sets = [];
for (let mask = 0; !supplied && mask < 16; mask++) {
  const [attack, armor, health, dodge] = await kit(1, mask);
  sets.push({attack, armor, health, dodge, rangedPower:0, magicPower:0, accuracy:0,
    magicDefence:0, critChance:0, critDamage:0, weaponRequiredSkill:mask & 8 ? 'melee' : null});
}
const template = [{id:'default', sortOrder:0, actionId:SKILL_POINT_CONSTANTS.DEFAULT_ACTION_ID}];
const actionDefinitions = Object.fromEntries(Object.entries(BASE_ACTION_DEFINITIONS)
  .filter(([id]) => ALWAYS_AVAILABLE_ACTION_IDS.has(id)));
const starter = {strength:0, dexterity:0, intelligence:0, vitality:5, evasion:0};

function player(hp, stamina, mana, level, equipment, attributes) {
  const maximum = calculateMaxHp({vitalityLevel:attributes.vitality, equipmentHealthBonus:equipment.health});
  const stats = damage.buildPlayerCombatStats(hp, maximum,
    {attackStyle:'melee', skillLevel:level, attributes}, equipment);
  const maxStamina = calculateMaxStamina({
    meleeLevel:level, rangedLevel:1, evasionLevel:1, equipmentStaminaBonus:0,
  });
  const maxMana = calculateMaxMana({magicLevel:1, equipmentManaBonus:0});
  assert.ok(hp > 0 && hp <= stats.maxHp && level > 0 && level <= 100);
  assert.ok(stamina >= 0 && stamina <= maxStamina && mana >= 0 && mana <= maxMana);
  return {
    id:'player', name:'Player', stats, template, actionDefinitions,
    perActionScaling: {
      skillLevels:{melee:level, ranged:1, magic:1}, attributes, weaponPower:equipment,
      equipmentAccuracy:equipment.accuracy, weaponRequiredSkill:equipment.weaponRequiredSkill,
      guildDamageMultiplier:0,
    },
    stamina, maxStamina, staminaRegenPerRound:calculateStaminaRegenPerRound(level, 1, 1),
    mana, maxMana, manaRegenPerRound:calculateManaRegenPerRound(1),
  };
}

// Check the reduction to a single carried effect against every actual rotation,
// including collisions with generated spells and wrap-around at its last slot.
export function checkRotations() {
  let maxHp = 0;
  for (const m of mobs) for (const key of keys) {
    const scaled = applyMobPrefix(m, key);
    maxHp = Math.max(maxHp, applyEncounterRoleModifiers(scaled, 'elite').hp);
    const {template, actionDefinitions} = converter.mobToTemplateCombatant(scaled);
    let expires = 0;
    for (let turn = 1; turn <= 100; turn++) {
      const action = actionDefinitions[template[(turn-1) % template.length].actionId];
      const effect = action.effect;
      if (!effect) continue;
      assert.equal(action.category, 'supportive');
      assert.ok(!effect.damagePerRound && !effect.healPerRound);
      assert.ok(turn + 1 >= expires, m.name + ' has multiple carried effects');
      expires = turn + effect.duration;
    }
  }
  assert.equal(maxHp, 448);
}

// Opcodes 6 and 7 follow armed_replay. Retain rounds even for ambushes.
export function trace(op, mob, prefix, a, b, c, d, e, seed, mask, attributes = starter, equipment = sets[mask],
  prepared) {
  assert.ok(op === 6 || op === 7);
  const [elite,hp,stamina,mana,level,enemy] = op === 7 ? [a,b,c,d,e,0] : [0,a,b,c,d,e];
  assert.ok([mob,prefix,elite,hp,level,enemy,seed,mask].every(x => x === (x >>> 0)));
  assert.ok(mob < mobs.length && prefix < keys.length && elite <= 1 && mask < 16 && equipment);
  assert.ok(enemy <= (mob < 11 ? 160 : 448));
  if (op === 6) assert.ok(Number.isInteger(stamina) && Number.isInteger(mana));
  const hero = prepared ?? player(hp, stamina, mana, level, equipment, attributes);
  const base = applyMobPrefix(mobs[mob], keys[prefix]);
  const scaled = op === 6 ? base : applyEncounterRoleModifiers(base, elite ? 'elite' : 'trash');
  const foe = converter.mobToTemplateCombatant({...scaled, currentHp:enemy || scaled.hp});
  const original = Math.random;
  let used = 0, result;
  try {
    Math.random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      used++;
      return seed / 2**32;
    };
    result = runTemplateCombat(hero, foe, {combatMode:'pve_open_world'});
  } finally {
    Math.random = original;
  }

  const {outcome, totalRounds, log} = result;
  const {playerHitsLanded, mobHitsLanded} = countCombatHits(log);
  const first = log.find(x => x.combatantAAction).actor === 'combatantA';
  const pool = op === 6 ? Math.floor : x => x;
  const out = [{victory:1, defeat:2, draw:3}[outcome], totalRounds, used, seed,
    result.combatantAHpRemaining, pool(result.combatantAStaminaRemaining),
    pool(result.combatantAManaRemaining), result.combatantBHpRemaining,
    result.combatantBMaxHp, scaled.xpReward, Number(first)];
  const rows = Array.from({length:totalRounds}, () => [0,0]);
  for (const entry of log) {
    assert.ok(!entry.tickType);
    if (!entry.combatantAAction) continue;
    const row = rows[entry.round-1];
    row[entry.actor === 'combatantA' ? 0 : 1] += entry.damage ?? 0;
    row[2] = entry.combatantAHpAfter;
    row[3] = entry.combatantBHpAfter;
    row[4] = Math.floor(entry.combatantAStaminaAfter);
    row[5] = Math.floor(entry.combatantAManaAfter);
    row[6] = Number(entry.combatantAAction === 'defend');
    row[7] = Number(entry.combatantBAction.startsWith('mob_spell_'));
  }
  // The killing log entry can precede payment by the second actor.
  rows.at(-1).splice(2, 4, out[4], out[7], Math.floor(out[5]), Math.floor(out[6]));
  for (const row of rows) out.push(...row);
  out.push(playerHitsLanded, mobHitsLanded);
  return {out, log, ...(prepared && {result})};
}
