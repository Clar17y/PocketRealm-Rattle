// Serial, offline Node 24 fixture. Only the database and cache are simulated.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as outfit} from './outfit-reference.mjs';

const view = new DataView(new ArrayBuffer(8));
function bits(value) {
  assert.ok(Number.isFinite(value));
  view.setFloat64(0, value);
  return view.getBigUint64(0);
}

export async function fixture(game = 'game') {
  const {templates, skills, equip, stats, statNames} = await outfit(game);
  const files = {
    shared,
    player: ['packages/shared/src/types/player.types.ts',
      'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
    attributes: ['apps/api/src/services/attributesService.ts',
      '914b492c34371eda75287f5e537d554327a2301a792d3c40cb02166b079943e7'],
    combat: ['apps/api/src/services/combatStatsService.ts',
      '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
    hp: ['packages/game-engine/src/hp/hpCalculator.ts',
      '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
    math: ['packages/game-engine/src/utils/math.ts',
      '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
    damage: ['packages/game-engine/src/combat/damageCalculator.ts',
      'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  };
  const reexport = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
  const {urls, close} = pinned(game, files, {
    '@pocketrealm/shared': stub(reexport('shared') + reexport('player') +
      'export const CombatantStats = undefined, MobTemplate = undefined;'),
    '@pocketrealm/database': database, '../middleware/errorHandler': errors, '../utils/math': 'math',
  });
  const {prisma} = await import(database);
  const {CHARACTER_CONSTANTS, STARTER_LOADOUT} = await import(urls.shared);
  const {ATTRIBUTE_TYPES: names, DEFAULT_PLAYER_ATTRIBUTES} = await import(urls.player);
  const {allocateAttributePoints, getPlayerProgressionState} = await import(urls.attributes);
  const {getMainHandAttackSkill} = await import(urls.combat);
  const {resolveScalingStat, buildPlayerCombatStats} = await import(urls.damage);
  const hp = await import(urls.hp);
  close();

  const id = 'fixture';
  const words = attributes => names.map(name => attributes[name]);
  const attributes = values => Object.fromEntries(names.map((name, i) => [name, values[i]]));
  const start = words(DEFAULT_PLAYER_ATTRIBUTES), points = CHARACTER_CONSTANTS.STARTING_ATTRIBUTE_POINTS;
  assert.deepEqual(names, ['vitality', 'strength', 'dexterity', 'intelligence', 'luck', 'evasion']);
  assert.deepEqual([...start, points], [0, 0, 0, 0, 0, 0, 5]);

  async function allocate(values, balance, attr, quantity) {
    const before = {characterLevel:1, characterXp:0, attributes:attributes(values), attributePoints:balance};
    let row = before, writes = 0;
    const player = {
      findUnique({where}) {
        assert.deepEqual(where, {id});
        return structuredClone(row);
      },
      update({where, data}) {
        assert.deepEqual(where, {id});
        assert.deepEqual(Object.keys(data).sort(), ['attributePoints', 'attributes']);
        writes++;
        row = {...row, ...structuredClone(data)};
        return structuredClone(row);
      },
    };
    prisma.player = player;
    prisma.$transaction = run => run({player});
    try {
      const result = await allocateAttributePoints(id, names[attr], quantity);
      assert.equal(writes, 1);
      const next = [...values];
      next[attr] += quantity;
      assert.deepEqual(row, {...before, attributes:attributes(next), attributePoints:balance - quantity});
      assert.deepEqual(await getPlayerProgressionState(id), result);
      return ['OK', ...words(result.attributes), result.attributePoints];
    } catch (error) {
      if (!['INVALID_POINTS', 'INSUFFICIENT_ATTRIBUTE_POINTS'].includes(error.code)) throw error;
      assert.equal(writes, 0);
      assert.deepEqual(await getPlayerProgressionState(id), before);
      return ['ERR', error.code];
    } finally {
      delete prisma.player;
      delete prisma.$transaction;
    }
  }

  const buckler = templates[135];
  assert.deepEqual([buckler.id, buckler.slot, buckler.maxDurability, buckler.sellPrice, buckler.baseStats],
    [STARTER_LOADOUT.tutorialOffHandTemplateId, 'off_hand', 40, 0, {accuracy:7, health:4}]);
  assert.equal(await equip(136, 2, 1, 1, 1, 1, 1, 1), 'OK');
  const levels = {melee:1, ranged:1, magic:1};
  const piece = (kind, working) => [kind, 1, working, ...statNames.map(() => 0)];
  const kits = [];
  for (const main of [0, 41, 42, 43]) {
    const weapon = templates[main - 1];
    if (main) {
      const skill = skills[main - 40];
      assert.deepEqual([weapon.id, weapon.requiredSkill], [STARTER_LOADOUT.starterWeaponIds[skill], skill]);
      assert.equal(await equip(main, 1, 1, 1, 1, 1, 1, 1), 'OK');
    }
    prisma.playerEquipment = {findUnique({where}) {
      assert.deepEqual(where, {playerId_slot:{playerId:id, slot:'main_hand'}});
      return main ? {item:{template:weapon}} : null;
    }};
    const required = await getMainHandAttackSkill(id);
    delete prisma.playerEquipment;
    const style = resolveScalingStat('weapon', required, levels);
    assert.equal(style, weapon?.requiredSkill ?? 'melee');
    for (const active of main ? [1, 0] : [0]) {
      for (const shield of [0, 1, 2]) {
        const pieces = [];
        if (main) pieces.push(piece(main, active));
        if (shield) pieces.push(piece(136, Number(shield === 1)));
        const {totals:g} = await stats(0, 0, pieces);
        assert.deepEqual([g.attack, g.rangedPower, g.magicPower, g.accuracy, g.health],
          [active && main === 41 ? 4 : 0, active && main === 42 ? 3 : 0, active && main === 43 ? 5 : 0,
            shield === 1 ? 7 : 0, shield === 1 ? 4 : 0]);
        kits.push({main, active, shield, g, style});
      }
    }
  }

  function snapshot(values, {g, style}, stored, elapsed, recovering) {
    const [vitalityLevel] = values;
    const cap = hp.calculateMaxHp({vitalityLevel, equipmentHealthBonus:g.health});
    const rate = hp.calculateRegenPerSecond(vitalityLevel), heal = hp.calculateHealPerTurn(vitalityLevel);
    const current = hp.calculateCurrentHp(stored, new Date(0), cap, rate, !!recovering, new Date(elapsed));
    const pools = ['OK', g.attack, g.rangedPower, g.magicPower, g.accuracy, g.health, cap, current,
      bits(rate), bits(heal), hp.calculateRecoveryCost(cap), hp.calculateRecoveryExitHp(cap)];
    if (recovering) return pools;
    const rest = hp.calculateRestHealing(current, cap, heal, 1);
    const p = buildPlayerCombatStats(current, cap,
      {attackStyle:style, skillLevel:levels[style], attributes:attributes(values)}, g);
    return [...pools, rest.turnsUsed, bits(rest.healedAmount), bits(rest.newHp),
      skills.indexOf(style) - 1, p.hp, p.maxHp, p.attack, p.accuracy, p.defence, p.magicDefence,
      p.dodge, p.evasion, p.damageMin, p.damageMax, p.speed, Number(p.damageType === 'magic'),
      bits(p.critChance), bits(p.critDamage)];
  }
  return {start, points, allocate, kits, snapshot};
}
