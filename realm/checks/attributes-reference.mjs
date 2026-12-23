// Node 24. Only hash-checked Git blobs, with serial in-memory Prisma calls.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const files = {
    shared,
    player: ['packages/shared/src/types/player.types.ts',
      'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
    attributes: ['apps/api/src/services/attributesService.ts',
      '914b492c34371eda75287f5e537d554327a2301a792d3c40cb02166b079943e7'],
    ids: ['packages/database/prisma/seed-data/ids.ts',
      'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
    items: ['packages/database/prisma/seed-data/items.ts',
      '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
    equipment: ['apps/api/src/services/equipmentService.ts',
      'a6ed7666b9df257ddbe706a4d0d17daedc38a23f3d62eb4311e147f10e62312c'],
    hp: ['packages/game-engine/src/hp/hpCalculator.ts',
      '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
    math: ['packages/game-engine/src/utils/math.ts',
      '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
    damage: ['packages/game-engine/src/combat/damageCalculator.ts',
      'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  };
  const reexport = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
  const {urls, close} = pinned(game, files, {
    // The type stripper retains two unmarked type-only imports in damageCalculator.
    '@pocketrealm/shared': stub(reexport('shared') + reexport('player') +
      'export const CombatantStats = undefined, MobTemplate = undefined;'),
    '@pocketrealm/database': database, '../middleware/errorHandler': errors,
    './cacheService': stub('export const cachedQuery = (_, read) => read(), invalidateCache = () => {};'),
    crypto: stub('let n = 0; export const randomUUID = () => "fixture-" + ++n;'),
    './ids': 'ids', '../utils/math': 'math',
  });
  const {prisma} = await import(database);
  const {CHARACTER_CONSTANTS: constants} = await import(urls.shared);
  const {ATTRIBUTE_TYPES: names} = await import(urls.player);
  const {allocateAttributePoints, getPlayerProgressionState} = await import(urls.attributes);
  const {getAllItemTemplates} = await import(urls.items);
  const {getEquipmentStats} = await import(urls.equipment);
  const {calculateMaxHp} = await import(urls.hp);
  const {buildPlayerCombatStats, calculateAvoidScore, resolveScalingStat} = await import(urls.damage);
  close();

  assert.deepEqual(names, ['vitality', 'strength', 'dexterity', 'intelligence', 'luck', 'evasion']);
  const start = constants.STARTING_ATTRIBUTE_POINTS;
  assert.deepEqual([start, constants.MAX_LEVEL], [5, 100]);
  const id = 'fixture';
  const templates = getAllItemTemplates();
  const items = ['Rat Hide Gloves', 'Spider Silk Belt', 'Boar Hide Boots', 'Boar Tusk Mace']
    .map(name => templates.find(t => t.name === name));
  assert.deepEqual(items.map(t => t.slot), ['gloves', 'belt', 'boots', 'main_hand']);
  const gear = [];
  for (let mask = 0; mask < 16; mask++) {
    prisma.playerEquipment = {findMany({where}) {
      assert.deepEqual(where, {playerId: id, itemId: {not: null}});
      return items.map((template, i) => ({slot: template.slot, item: {
        template, bonusStats: null, currentDurability: mask & (1 << i) ? 1 : 0,
      }}));
    }};
    gear.push(await getEquipmentStats(id));
  }

  const attributes = stats => Object.fromEntries(names.map((name, i) => [name, stats[i]]));
  const words = state => names.map(name => state.attributes[name]);
  const uint = x => x === (x >>> 0);
  // The five-vitality profile and total budget are local constraints. The
  // original service accepts a typed name and floors non-integer quantities.
  function check(stats, balance = 0) {
    assert.ok(stats.length === 6 && stats.every(uint) && uint(balance));
    const total = stats.reduce((a, b) => a + b, balance);
    assert.ok(stats[0] >= start && total <= start + constants.MAX_LEVEL - 1);
    return total;
  }
  async function allocate(stats, balance, attr, quantity) {
    const total = check(stats, balance);
    assert.ok(uint(attr) && attr < names.length && uint(quantity));
    let row = {characterLevel: 1 + total - start,
      characterXp: 0, attributePoints: balance, attributes: attributes(stats)};
    const before = structuredClone(row);
    let writes = 0;
    prisma.player = {findUnique({where}) {
      assert.deepEqual(where, {id});
      return structuredClone(row);
    }};
    prisma.$transaction = run => run({player: {...prisma.player, update({where, data}) {
      assert.deepEqual(where, {id});
      assert.deepEqual(Object.keys(data).sort(), ['attributePoints', 'attributes']);
      writes++;
      row = {...row, ...structuredClone(data)};
      return structuredClone(row);
    }}});
    assert.deepEqual(await getPlayerProgressionState(id), before);
    let result;
    try {
      result = await allocateAttributePoints(id, names[attr], quantity);
    } catch (error) {
      if (!['INVALID_POINTS', 'INSUFFICIENT_ATTRIBUTE_POINTS'].includes(error.code)) throw error;
      assert.equal(writes, 0);
      assert.deepEqual(await getPlayerProgressionState(id), before);
      return ['ERR', error.code];
    }
    assert.equal(writes, 1);
    assert.deepEqual(await getPlayerProgressionState(id), result);
    const expected = [...stats];
    expected[attr] += quantity;
    assert.deepEqual(row, {...before, attributes: attributes(expected), attributePoints: balance - quantity});
    return ['OK', ...words(result), result.attributePoints];
  }

  function maximum(stats, mask) {
    check(stats);
    assert.ok(uint(mask) && mask < gear.length);
    return calculateMaxHp({vitalityLevel: stats[0], equipmentHealthBonus: gear[mask].health});
  }
  function combat(stats, hp, level, mask) {
    const limit = maximum(stats, mask);
    assert.ok(uint(hp) && hp > 0 && hp <= limit && uint(level) && level >= 1 && level <= 100);
    const style = resolveScalingStat('weapon', mask & 8 ? items[3].requiredSkill : null,
      {melee: level, ranged: 1, magic: 1});
    assert.equal(style, 'melee');
    const p = buildPlayerCombatStats(hp, limit,
      {attackStyle: style, skillLevel: level, attributes: attributes(stats)}, gear[mask]);
    assert.equal(p.damageType, 'physical');
    assert.deepEqual([p.critChance, p.critDamage], [0, 0]); // IEEE bit patterns are also zero.
    return ['OK', 0, p.hp, p.maxHp, p.attack, p.accuracy, p.defence, p.magicDefence,
      p.dodge, p.evasion, p.damageMin, p.damageMax, p.speed, Number(p.damageType === 'magic'),
      p.critChance, p.critDamage, calculateAvoidScore(p)];
  }
  const starter = [start, 0, 0, 0, 0, 0];
  return {starter, allocate, maximum, combat};
}
