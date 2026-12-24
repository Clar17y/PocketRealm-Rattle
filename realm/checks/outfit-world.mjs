// Node 24, offline. The services decide eligibility, bonuses, combat, HP,
// prices and repair outcomes. IDs, locations and revisions belong to the port.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {fixture} from './outfit-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}}});
const game = resolve(values.game ?? fileURLToPath(new URL('../../game/', import.meta.url)));
const f = await fixture(game);
const shop = await upkeep(game);
const files = {
  shared,
  player:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  hp:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  math:['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  damage:['packages/game-engine/src/combat/damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  xp:['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
};
const source = pinned(game, files, {
  '@pocketrealm/shared':stub(['shared','player'].map(k =>
    'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[k][0])).href) + ';').join('\n')
    + 'export const CombatantStats = undefined, MobTemplate = undefined, SkillType = undefined, SkillXpResult = undefined;'),
  '../utils/math':'math',
});
const {ATTRIBUTE_TYPES} = await import(source.urls.player);
const {calculateMaxHp, calculateCurrentHp, calculateRegenPerSecond} = await import(source.urls.hp);
const {buildPlayerCombatStats, calculateAvoidScore, resolveScalingStat} = await import(source.urls.damage);
const {xpForLevel, levelFromXp, characterLevelFromXp} = await import(source.urls.xp);
source.close();

const epoch = 1700000000000, now = new Date(epoch), games = [];
const templates = f.templates.slice(0,36).map(t => ({
  name:t.name, slot:f.slots.indexOf(t.slot)+1, required:t.requiredLevel,
  skill:t.requiredSkill ?? 'character', maximum:t.maxDurability, stats:t.baseStats,
}));
const template = kind => templates[kind-1];
const slot = row => template(row.kind).slot;
const key = (kind, rank=1) => 100000088 + (kind-5)*5 + rank-1;
const tracked = (serial, kind, rank=1) => 1000000000 + (serial-1)*1000 + (kind-1)*5 + rank;
const starter = [5,0,0,0,0,0];

function item(id, kind, rank, worn) {
  const {maximum} = template(kind);
  return {id,kind,rank,worn,stored:false,current:100*maximum,maximum};
}

function start(drops, {character=100, melee=100, stats=starter, armed=false}={}) {
  // One copy of each Forest Edge item. Each counted copy is non-stackable.
  const items = [1,2,3,4].map(k => item(1+(k-1)*5,k,1,armed));
  const goods = drops.map(([kind,rank=1,count=1]) => ({id:key(kind,rank),kind,rank,count,stash:0}));
  assert.equal(new Set(goods.map(r => r.id)).size, goods.length);
  assert.ok(goods.every(r => r.kind >= 5 && r.kind <= 36 && r.rank >= 1 && r.rank <= 5));
  return {rev:37, xp:xpForLevel(character), meleeXp:xpForLevel(melee), stats,
    next:1, items, goods, legacy:armed, hp:armed ? 130 : 125, turns:64000, seed:1035, gold:119};
}

async function snapshot(s) {
  const characterLevel = characterLevelFromXp(s.xp), melee = levelFromXp(s.meleeXp);
  const attributes = Object.fromEntries(ATTRIBUTE_TYPES.map((name,i) => [name,s.stats[i]]));
  const attributePoints = characterLevel-1 - s.stats.reduce((n,x,i) => n+x-starter[i],0);
  assert.ok(attributePoints >= 0);
  const gates = {};
  for (const {kind} of [...s.items,...s.goods.filter(r => r.count)]) {
    gates[kind] ??= await f.equip(kind,template(kind).slot,characterLevel,melee,1,1,1,1);
  }
  const worn = s.items.filter(r => r.worn).sort((a,b) => slot(a)-slot(b));
  for (const r of worn) assert.equal(gates[r.kind], 'OK');
  const pieces = worn.map(r => [r.kind,r.rank,Number(r.current > 0),...f.statNames.map(() => 0)]);
  const used = s.items.filter(r => !r.worn && !r.stored).length +
    s.goods.reduce((n,r) => n+r.count,0) + Object.keys(s.vault?.stacks ?? {}).length;
  const {totals,capacity} = await f.stats(0,used,pieces);
  const maxHp = calculateMaxHp({vitalityLevel:attributes.vitality,equipmentHealthBonus:totals.health});
  const regenPerSecond = calculateRegenPerSecond(attributes.vitality);
  const currentHp = calculateCurrentHp(s.hp,now,maxHp,regenPerSecond,false,now);
  const hp = {currentHp,maxHp,regenPerSecond,lastHpRegenAt:now.toISOString(),isRecovering:false,recoveryCost:null};
  const weapon = worn.find(r => slot(r) === 1 && r.current);
  const attackStyle = resolveScalingStat('weapon',weapon ? template(weapon.kind).skill : null,
    {melee,ranged:1,magic:1});
  const combat = buildPlayerCombatStats(currentHp,maxHp,{attackStyle,skillLevel:melee,attributes},totals);
  const profile = {characterLevel,characterXp:s.xp,attributePoints,attributes};
  return {state:structuredClone(s),profile,hp,melee,used,capacity,gates,totals,combat,avoid:calculateAvoidScore(combat)};
}

// Explicit transport and storage refusals have no service counterpart.
// All level checks, including tracked and legacy swaps, come from the fixture.
async function campaign(group,s,requests) {
  const initial = await snapshot(s), steps = [];
  let view = initial;
  for (const request of requests) {
    const {action,fields,restart=false,error=null} = request;
    const form = {rev:s.rev-Number(error === 'STALE_FORM'),...fields};
    const step = {action,form,restart,code:error};
    const balance = action === 'withdraw' ? 'stash' : 'count';
    const row = s.goods.find(r => r.id === form.item && r[balance]) ?? s.items.find(r => r.id === form.item);
    if (!error && action === 'equip') {
      const gate = view.gates[row.kind];
      if (gate !== 'OK') step.code = gate;
      else {
        let selected = row;
        if ('count' in row) {
          row.count--;
          selected = item(tracked(s.next++,row.kind,row.rank),row.kind,row.rank,false);
          s.items.push(selected);
        }
        if (selected.kind <= 4) s.legacy = true;
        for (const r of s.items) if (slot(r) === slot(selected)) r.worn = r === selected;
        step.equipped = selected.id;
      }
    } else if (!error && action === 'unequip') {
      const selected = s.items.find(r => r.worn && (r.kind <= 4 ? r.kind : 100+slot(r)) === form.slot);
      selected.worn = false;
    } else if (!error && action === 'repair') {
      const word = (Math.imul(s.seed,1664525)+1013904223) >>> 0;
      const [cost,draws,current,maximum,destroyed] = await shop.repair(row.kind,row.current,row.maximum,row.rank,word);
      assert.ok(cost <= s.turns && !destroyed);
      if (draws) s.seed = word;
      s.turns -= cost;
      Object.assign(row,{current,maximum});
      step.cost = cost;
    } else if (!error && action === 'sell-gear') {
      assert.ok(!row.worn && !row.stored);
      const max = template(row.kind).maximum;
      const [gold] = await shop.price(row.kind,row.current ?? max*100,row.maximum ?? max,row.rank);
      if (!gold) step.code = 'NOT_SELLABLE';
      else {
        step.gold = gold;
        s.gold += gold;
        if ('count' in row) row.count--;
        else s.items.splice(s.items.indexOf(row),1);
      }
    } else if (!error && ['deposit','withdraw','discard'].includes(action)) {
      const stored = action === 'deposit';
      if (row) {
        assert.ok('count' in row && action !== 'discard');
        row.count += stored ? -1 : 1;
        row.stash += stored ? 1 : -1;
      } else {
        const piece = s.items.find(r => r.id === form.item-18);
        assert.ok(!piece.worn && piece.stored === (action === 'discard' ? !!form.stash : !stored));
        if (action === 'discard') s.items.splice(s.items.indexOf(piece),1);
        else piece.stored = stored;
      }
    } else if (!error) {
      assert.equal(action,'world-room');
      s = request.after;
      step.loot = request.loot;
    }
    if (step.code || step.cost === 0) assert.deepEqual(s,view.state);
    else {
      s.rev++;
      view = step.after = await snapshot(s);
    }
    steps.push(step);
  }
  games.push({group,initial,steps});
  return steps;
}

const equip = (item,error,restart=false) => ({action:'equip',fields:{item},error,restart});
const remove = (slot,error,restart=false) => ({action:'unequip',fields:{slot},error,restart});
const repair = (item,error) => ({action:'repair',fields:{item},error});
const sell = (item,error) => ({action:'sell-gear',fields:{item},error});
const move = (action,item,error) => ({action,fields:{item,quantity:1},error});
const missing = 'NOT_FOUND', stale = 'STALE_FORM';

// Group equal requirements, opposing the irrelevant level at each boundary.
const groups = new Map(), locked = [];
for (let k=5; k<=36; k++) {
  const {required,skill} = template(k);
  if (skill !== 'character' && skill !== 'melee') locked.push(k);
  else {
    const name = skill+'-'+required;
    if (!groups.has(name)) groups.set(name,[]);
    groups.get(name).push(k);
  }
}
assert.deepEqual(locked,[10,11,21,22,30,31,32,35]);
for (const [name,kinds] of groups) {
  const {required,skill} = template(kinds[0]);
  const drops = kinds.map(k => [k,k%5+1]);
  for (const below of [true,false]) {
    const s = start(drops,{character:below ? 100 : 1,melee:below ? 100 : 1,[skill]:required-Number(below)});
    const steps = await campaign(name+(below ? '-below' : '-equal'),s,s.goods.map(r => equip(r.id)));
    for (const step of steps) assert.equal(step.code,below ? 'INSUFFICIENT_LEVEL' : null);
  }
}
const denied = await campaign('locked',start(locked.map(k => [k]),{armed:true}),locked.map(k => equip(key(k))));
for (const step of denied) assert.equal(step.code,'INSUFFICIENT_LEVEL');

const mixed = [24,28,36,15,9,7,29,23,5,33,18,26,8,34];
await campaign('full',start(mixed.map(k => [k]),{armed:true,stats:[24,30,10,10,10,20]}),[
  ...mixed.map(k => equip(key(k))),remove(4,missing,true),equip(16),remove(101,missing),
  equip(1),equip(6),equip(11),remove(2),remove(3),remove(104,null,true),remove(103),
  remove(102),remove(111),remove(109),remove(110),equip(tracked(3,36),null,true),
]);

const glove = key(7,5), first = tracked(1,7,5), second = tracked(2,7,5);
await campaign('copies',start([[7,5,2],[5,1,18]]),[
  equip(glove),equip(glove,stale),equip(glove),equip(glove,missing),equip(second),
  move('deposit',second+18,'ITEM_EQUIPPED'),move('deposit',first+18),equip(first,null,true),
  equip(1),remove(107,missing),equip(first),remove(1,missing),remove(107,null,true),
  sell(first,'ITEM_IN_STASH'),{action:'discard',fields:{item:first+18,quantity:1,stash:1}},
  equip(first,missing,true),equip(second),remove(107),sell(second),
]);

const blade = key(20,3), sword = tracked(1,20,3);
const sale = await campaign('sale',start([[20,3],[29,1,2],[35]]),[
  move('deposit',blade),equip(blade,missing),move('withdraw',blade),repair(blade,missing),
  equip(blade),repair(sword),sell(sword,'ITEM_EQUIPPED'),remove(101),sell(sword),
  equip(sword,missing,true),sell(key(35)),sell(key(29)),equip(key(29)),equip(tracked(2,29),null,true),
]);
assert.equal(sale.at(-2).equipped,tracked(2,29));
await campaign('forms',start([[5]],{character:1,melee:1}),[
  equip(key(5)),equip(16),equip(0,missing),equip(100000248,missing),equip(1000000181,missing),
  equip('01','INVALID_FORM'),equip(4294967296,'INVALID_FORM'),remove(100,'INVALID_SLOT'),
  remove(113,'INVALID_SLOT'),remove(112,missing),equip(1),equip(1,stale,true),remove(1),
]);

// A previously activated, broken chest. Exercise service repair, then show
// the same raw health above and below the cap as the slot is toggled.
const broken = start([],{armed:true});
const chest = tracked(1,36);
broken.items.push({...item(chest,36,1,true),current:0});
broken.next = 2;
await campaign('broken',broken,[remove(2),remove(3),repair(chest),remove(104,null,true),
  equip(chest),repair(chest),remove(104),equip(chest,null,true)]);

// Reuse the original wolf encounter and chest service in its own module
// cache. Only character XP and unspent points change. Cross level 8 with
// the room award, leaving combat level, attributes and rolls untouched.
const vault = JSON.parse(execFileSync(process.execPath,[fileURLToPath(new URL('vault-world.mjs',import.meta.url)),
  '--game',game,'--sample'],{maxBuffer:4*1024*1024}));
assert.equal(vault.revision,revision);
const earned = vault.games.find(g => g.group === 'gear-34');
const fight = earned.steps[0];
const threshold = xpForLevel(template(34).required);
function roomState(v,xp) {
  const s = start(Object.entries(v.gear).map(([k,n]) => [Number(k),1,n]),{armed:true});
  assert.equal(v.mask,15);
  for (const r of s.items) r.current -= v.wear[Number(r.kind === 4)];
  return {...s,vault:v,xp,meleeXp:v.melee.xp,hp:v.hp,turns:v.turns,seed:v.seed,gold:v.gold};
}
const after = roomState(fight.stored,threshold-1+fight.stored.last.character_xp);
assert.deepEqual(fight.stored.gear,{'34':1});
assert.equal(characterLevelFromXp(after.xp),8);
await campaign('earned',roomState(earned.initial,threshold-1),[
  {action:fight.action,fields:{site:fight.form.site},after,loot:fight.result.loot.piece},
  equip(key(34),null,true),equip(key(34),stale),remove(104,null,true),equip(tracked(1,34)),
]);
console.log(JSON.stringify({revision,epoch,templates,slots:f.slots,rarities:f.rarities,games}));
