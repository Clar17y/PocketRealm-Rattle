// Node 24, serial synthetic transactions. Keep the legacy five-Vitality,
// 104-point preconditions in attributes-reference intact.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {database, errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as badges, source_sha256 as badge_sha256} from './badge-reference.mjs';
import {fixture as fortune} from './fortune-reference.mjs';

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
export const stats_sha256 = createHash('sha256').update(JSON.stringify(files)).digest('hex');
export {badge_sha256};

const id = 'fixture';
const bits = value => {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, value);
  return view.getBigUint64(0);
};

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const claims = await badges(game);
  const {rarity} = await fortune(game);
  const reexport = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
  const {urls, close} = pinned(game, files, {
    '@pocketrealm/shared': stub(reexport('shared') + reexport('player') +
      'export const CombatantStats = undefined, MobTemplate = undefined;'),
    '@pocketrealm/database': database, '../middleware/errorHandler': errors,
    './cacheService': stub('export const cachedQuery = (_, read) => read(), invalidateCache = () => {};'),
    crypto: stub('let n = 0; export const randomUUID = () => "fixture-" + ++n;'),
    './ids': 'ids', '../utils/math': 'math',
  });
  const {prisma} = await import(database);
  const {AppError} = await import(errors);
  const {ATTRIBUTE_TYPES: names} = await import(urls.player);
  const {CHARACTER_CONSTANTS: constants} = await import(urls.shared);
  const {allocateAttributePoints, getPlayerProgressionState} = await import(urls.attributes);
  const {getAllItemTemplates} = await import(urls.items);
  const {getEquipmentStats} = await import(urls.equipment);
  const hp = await import(urls.hp);
  const {buildPlayerCombatStats, calculateAvoidScore, resolveScalingStat} = await import(urls.damage);
  close();
  assert.deepEqual(names, ['vitality','strength','dexterity','intelligence','luck','evasion']);
  const start = constants.STARTING_ATTRIBUTE_POINTS;
  const base = start + constants.MAX_LEVEL - 1;
  assert.deepEqual([start, base], [5,104]);
  const attributes = stats => Object.fromEntries(names.map((name,i) => [name,stats[i]]));

  // permission checks the actual increment on a zero-balance draft, the
  // claimed marker, and a second attempt. Only the opening balance and
  // exclusion of non-point rewards are local to this projection.
  async function basis(index, state, balance) {
    assert.ok(balance >= 0 && balance <= base);
    const result = await claims.permission('CLAIM', index, state);
    if (result[0] === 'ERR') return result;
    const grant = result[1];
    return grant ? ['OK', grant, balance + grant] : ['ERR', 'NO_POINTS'];
  }

  // The caller separates malformed snapshots from service decisions.
  async function allocate(stats, balance, attr, qty, earned) {
    const ordinary = stats.reduce((sum,n) => sum + n, balance) - earned;
    assert.ok(ordinary >= start && ordinary <= base && names[attr]);
    const before = {characterXp:0, characterLevel:1 + ordinary - start,
      attributes:attributes(stats), attributePoints:balance};
    let row = before, writes = 0;
    const player = {
      findUnique({where}) {
        assert.deepEqual(where, {id});
        return structuredClone(row);
      },
      update({where,data}) {
        assert.deepEqual(where, {id});
        assert.deepEqual(Object.keys(data).sort(), ['attributePoints','attributes']);
        writes++;
        row = {...row,...structuredClone(data)};
        return structuredClone(row);
      },
    };
    prisma.player = player;
    prisma.$transaction = run => run({player});
    try {
      const result = await allocateAttributePoints(id, names[attr], qty);
      assert.equal(writes, 1);
      const next = stats.with(attr, stats[attr] + qty);
      assert.deepEqual(row, {...before, attributes:attributes(next), attributePoints:balance - qty});
      assert.deepEqual(await getPlayerProgressionState(id), result);
      return ['OK', ...names.map(key => result.attributes[key]), result.attributePoints];
    } catch (e) {
      if (!(e instanceof AppError)) throw e;
      assert.equal(e.code, qty === 0 ? 'INVALID_POINTS' : 'INSUFFICIENT_ATTRIBUTE_POINTS');
      assert.ok(qty === 0 || qty > balance);
      assert.equal(writes, 0);
      assert.deepEqual(await getPlayerProgressionState(id), before);
      return ['ERR', e.code];
    } finally {
      delete prisma.player;
      delete prisma.$transaction;
    }
  }

  const maximum = (vitalityLevel,equipmentHealthBonus) =>
    hp.calculateMaxHp({vitalityLevel,equipmentHealthBonus});
  function life(vitality, bonus, stored, elapsed, recovering) {
    const cap = maximum(vitality, bonus), rate = hp.calculateRegenPerSecond(vitality);
    const current = hp.calculateCurrentHp(stored, new Date(0), cap, rate, !!recovering, new Date(elapsed));
    return ['OK', cap, current, bits(rate), hp.calculateRecoveryCost(cap), hp.calculateRecoveryExitHp(cap)];
  }

  const templates = getAllItemTemplates();
  const items = ['Rat Hide Gloves','Spider Silk Belt','Boar Hide Boots','Boar Tusk Mace']
    .map(name => templates.find(t => t.name === name));
  assert.deepEqual(items.map(t => t.slot), ['gloves','belt','boots','main_hand']);
  const gear = [];
  for (let mask = 0; mask < 16; mask++) {
    prisma.playerEquipment = {findMany({where}) {
      assert.deepEqual(where, {playerId:id, itemId:{not:null}});
      return items.map((template,i) => ({slot:template.slot, item:{
        template, bonusStats:null, currentDurability:mask & (1 << i) ? 1 : 0,
      }}));
    }};
    gear.push(await getEquipmentStats(id));
  }
  delete prisma.playerEquipment;
  const minimumLevel = mask => mask & 8 ? items[3].requiredLevel : 1;
  const capFor = (stats, mask) => maximum(stats[0], gear[mask].health);
  function combat(stats, current, level, mask) {
    const cap = capFor(stats, mask);
    assert.ok(current > 0 && current <= cap && level >= minimumLevel(mask) && level <= 100);
    const style = resolveScalingStat('weapon', mask & 8 ? items[3].requiredSkill : null,
      {melee:level, ranged:1, magic:1});
    assert.equal(style, 'melee');
    const p = buildPlayerCombatStats(current, cap,
      {attackStyle:style, skillLevel:level, attributes:attributes(stats)}, gear[mask]);
    assert.equal(p.damageType, 'physical');
    assert.deepEqual([p.critChance,p.critDamage], [0,0]);
    return ['OK', 0, p.hp, p.maxHp, p.attack, p.accuracy, p.defence, p.magicDefence,
      p.dodge, p.evasion, p.damageMin, p.damageMax, p.speed, Number(p.damageType === 'magic'),
      p.critChance, p.critDamage, calculateAvoidScore(p)];
  }
  return {claims, basis, allocate, start, base, life, maximum, regen:hp.calculateRegenPerSecond,
    rarity, minimumLevel, capFor, combat};
}
