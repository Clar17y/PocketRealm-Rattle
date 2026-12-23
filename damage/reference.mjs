import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { rarity } from '../rolls/game.mjs';
import { damage, styles, withRolls } from './game.mjs';

const make = key => grid('ordered/damage/' + key);
const players = make('player'), mobs = make('mob'), strikes = make('strike');
const edges = make('edge');
const next = generator(20261222);
const unit = () => ((next() >>> 5) * 67108864 + (next() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1)-1n);
const summary = { critical:0, ties:0, floorChanges:0, exactChanges:0, checksum:0,
  meleeTies:0, rangedTies:0, playerCapped:0, mobUncapped:0 };
const examples = {};
let playerRows = 0, mobRows = 0, strikeRows = 0;

function player(data, bonus, critDamage) {
  const [mode,weapon,melee,ranged,magic,attack,rangedPower,magicPower,strength,dexterity,intelligence,
    accuracy,hp,maxHp,armor,magicDefence,dodge,evasion] = data;
  const skillLevels = {melee,ranged,magic};
  const weaponRequiredSkill = weapon === 3 ? null : styles[weapon];
  const type = damage.resolveScalingStat(styles[mode], weaponRequiredSkill, skillLevels);
  const attributes = {strength,dexterity,intelligence,evasion};
  const scaling = damage.resolveActionDamageStats(styles[mode], {weaponRequiredSkill, skillLevels, attributes,
    weaponPower:{attack,rangedPower,magicPower}, equipmentAccuracy:accuracy});
  const stats = damage.buildPlayerCombatStats(hp,maxHp,
    {attackStyle:type,skillLevel:skillLevels[type],attributes},
    {attack,rangedPower,magicPower,accuracy,armor,magicDefence,dodge,health:123,
      critChance:bonus,critDamage});
  assert.deepEqual(scaling, {damageMin:stats.damageMin,damageMax:stats.damageMax,accuracy:stats.accuracy});
  const code = styles.indexOf(type);
  if (mode === 3 && weapon === 3) {
    summary.meleeTies += Number(code === 0 && (melee === ranged || melee === magic));
    summary.rangedTies += Number(code === 1 && ranged === magic);
  }
  summary.playerCapped += Number(hp > maxHp);
  playerRows = players.write([...data,bits(bonus ?? 0),bits(critDamage ?? 0)],
    [code, stats.hp,stats.maxHp,stats.attack,stats.accuracy,stats.defence,stats.magicDefence,stats.dodge,
      stats.evasion,stats.damageMin,stats.damageMax,stats.speed,Number(stats.damageType === 'magic'),
      bits(stats.critChance),bits(stats.critDamage)]);
  return stats;
}

function enemy(row) {
  const [hp,hasCurrent,current,hasCap,cap,accuracy,defence,magicDefence,evasion,damageMin,damageMax,magic] = row;
  const m = damage.mobToCombatantStats({hp,currentHp:hasCurrent ? current : undefined,
    maxHp:hasCap ? cap : undefined, accuracy,defence,magicDefence,evasion,damageMin,damageMax,
    damageType:magic ? 'magic' : 'physical'});
  summary.mobUncapped += Number(m.hp > m.maxHp);
  mobRows = mobs.write(row,[m.hp,m.maxHp,m.attack,m.accuracy,m.defence,m.magicDefence,m.dodge,m.evasion,
    m.damageMin,m.damageMax,m.speed,Number(m.damageType === 'magic')]);
}

withRolls(run => {
  function encode(row, out, target) {
    const values = out.map((x,i) => i === 4 || i === 5 ? bits(x) : x);
    const id = target.write([...row.slice(0,5),...row.slice(5).map(bits)], values);
    return {id,values};
  }

  function strike(row) {
    const out = run(...row);
    const [die,initiative,raw,crit,factor,reduction,avoid,normal,hit] = out;
    assert.ok(die>=1 && die<=20 && initiative>row[2] && initiative<=row[2]+20);
    assert.ok(raw>=row[0] && raw<=row[1] && avoid === row[3]+row[4]);
    assert.ok(normal >= 1 && hit >= 1);
    if (crit) summary.critical++;
    if (row[11] === Math.min(1, Math.max(0,0.05+row[6]))) summary.ties++;
    const late = Math.max(1,Math.floor(raw*factor*(1-reduction)));
    if (late !== hit) {
      summary.floorChanges++;
      examples.floor ??= {id:strikeRows+1, raw, factor, reduction, hit, late};
    }
    if (Number.isInteger(row[5]) && row[5] >= 0) {
      const exact = Math.max(1,Math.floor(Math.floor(raw*factor)*100/(100+row[5])));
      if (exact !== hit) {
        summary.exactChanges++;
        examples.exact ??= {id:strikeRows+1, raw, defence:row[5],factor,hit,exact};
      }
    }
    const {id,values} = encode(row,out,strikes);
    strikeRows = id;
    for (const x of values) summary.checksum += typeof x === 'bigint' ? Number((x >> 32n) ^ (x & 0xffffffffn)) : x;
    return out;
  }

  // Four explicit selections of the gloves' first stat. Only the order of
  // the amount draws changes. Pass the result directly into the player builder.
  examples.gloves = [];
  for (const amounts of [[0.5,0.99,0.99,0.99],[0.99,0.99,0.99,0.5]]) {
    const bonus = rarity.rollBonusStatsForRarity({itemType:'armor',slot:'gloves',baseStats:{},rarity:'legendary',
      statRolls:[0,0,0,0],bonusPercentRolls:amounts});
    const p = player([0,3,50,1,1,150,0,0,0,0,0,0,100,100,0,0,0,0],bonus.critChance,undefined);
    const result = strike([p.damageMin,p.damageMax,p.speed,0,0,0,p.critChance,p.critDamage,0,0,0.91,0.24]);
    examples.gloves.push({amounts, bonus:p.critChance, threshold:0.05+p.critChance, result});
  }
  assert.deepEqual(examples.gloves.map(ex => ex.result[8]),[100,150]);

  // The pinned API normalizes exceptional bonuses and defence to zero.
  // These are separate caller checks, outside the finite-input grid.
  const ordinary = run(100,100,0,0,0,0,0,0,0,0,0,0.04);
  for (const x of [undefined,NaN,Infinity,-Infinity]) {
    assert.deepEqual(run(100,100,0,0,0,x,x,x,0,0,0,0.04),ordinary);
    assert.deepEqual(run(100,100,0,0,0,x,0,0,0,0,0,0.04),ordinary);
    assert.deepEqual(run(100,100,0,0,0,0,x,0,0,0,0,0.04),ordinary);
    assert.deepEqual(run(100,100,0,0,0,0,0,x,0,0,0,0.04),ordinary);
  }
  assert.equal(damage.calculateAvoidScore({dodge:17}),17);
  const at = [0,1,2,3,10,20,99,100,999,1000000];
  for (const mode of [0,1,2,3]) for (const weapon of [0,1,2,3])
  for (const a of at) for (const b of at) for (const c of at) {
    player([mode,weapon,a,b,c,7,8,9,3,2,1,11,120,100,7,5,3,10],undefined,undefined);
  }
  while (playerRows < 100000) {
    player([next()%4,next()%4,...Array.from({length:16},() => next()%1000001)],unit(),unit());
  }
  for (const a of at) for (const b of at) for (const c of at) {
    for (const x of [0,1]) for (const y of [0,1]) for (const z of [0,1]) {
      enemy([a,x,b,y,c,1,2,3,4,0,5,z]);
    }
  }
  while (mobRows < 50000) {
    const low = next()%1001;
    enemy([next()%1000001,next()%2,next()%1000001,next()%2,next()%1000001,next()%1000001,
      next()%1000001,next()%1000001,next()%1000001,low,low+next()%900000,next()%2]);
  }
  for (const raw of [0,1,2,3,5,7,15,30,100,120,1000,1000000])
  for (const defence of [-1000000,-1,0,0.5,1,2,4,20,25,50,100,200,500,1000,1000000])
  for (const chance of [-10,-0.05,0,0.03,0.19,0.95,1,10])
  for (const bonus of [-10,-1.5,-1.1,0,0.1,0.15,1,10]) {
    const p = Math.min(1,Math.max(0,0.05+chance));
    for (const draw of new Set([0,top,...(p>0 ? [fromBits(bits(p)-1n)] : []),...(p<1 ? [p] : [])])) {
      strike([raw,raw,1000000,1,1000000,defence,chance,bonus,top,0,0.5,draw]);
    }
  }
  for (let i=1; i<20; i++) for (const d of [bits(i/20)-1n,bits(i/20),bits(i/20)+1n]) {
    strike([1,20,0,0,0,0,0,0,...Array(4).fill(fromBits(d))]);
  }
  summary.directed = strikeRows;
  while (strikeRows < 200000) {
    const low = next()%1000;
    strike([low,low+next()%1001,next()%101,next()%201,next()%1001,
      next()%2001,(next()%111-10)/100,(next()%251-150)/100,unit(),unit(),unit(),unit()]);
  }
  // A separate, untimed grid preserves the original random sequence.
  for (let mask=0; mask<128; mask++) {
    const row = [100,100,0,0,0,...Array.from({length:7},(_,i) => mask & (1<<i) ? -0 : 0)];
    const out = run(...row);
    assert.equal(bits(out[5]), 0n);
    encode(row,out,edges);
  }
  examples.damageGloves = [];
  for (const amounts of [[0,0,0.5,0.8],[0.8,0.5,0,0]]) {
    const bonus = rarity.rollBonusStatsForRarity({itemType:'armor',slot:'gloves',baseStats:{},rarity:'legendary',
      statRolls:[0.5,0.5,0.5,0.5],bonusPercentRolls:amounts});
    const p = player([0,3,50,1,1,150,0,0,0,0,0,0,100,100,0,0,0,0],undefined,bonus.critDamage);
    const row = [p.damageMin,p.damageMax,p.speed,0,0,0,p.critChance,p.critDamage,0,0,0.91,0];
    const result = run(...row);
    encode(row,result,edges);
    examples.damageGloves.push({amounts,bonus:p.critDamage,result});
  }
  assert.deepEqual(examples.damageGloves.map(ex => ex.result[8]),[203,202]);
});
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify({player:players.close(),mob:mobs.close(),strike:strikes.close(),edge:edges.close(),
  ...summary,examples},null,2));
