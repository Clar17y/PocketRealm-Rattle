// Node 24. Synthetic campaigns, with all game inputs read from pinned Git blobs.
// land and harvest both take their fixture path from argv[3].
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {reference} from './tactics-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';
import {fixture as smith} from './smith-reference.mjs';

assert.equal(process.argv[2], '--game');
const game = process.argv[3];
assert.ok(game && process.argv.length === 4);
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
// Load durability with upkeep's in-memory database before tactics captures
// the same module for its read-only hit counter.
const {wear} = await upkeep(game);
const {ambush, kit, mobs, templates} = await reference(game);
const land = await import('./land-reference.mjs');
const harvest = await import('./harvest-reference.mjs');
for (const other of [land, harvest]) assert.deepEqual(other.mobs.map(m => m.id), mobs.map(m => m.id));
const {roll} = await smith(game);
const sword = await roll(59, 1, 0, false, 308453279);
assert.deepEqual([sword.kind, sword.rarity, sword.bonusStats], [37, 1, null]);
assert.equal(land.zones[1].travelCost,50);

const files = {
  shared,
  types:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  xp:['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  flee:['packages/game-engine/src/hp/fleeMechanics.ts',
    'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
};
const exportsFrom = key => 'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href) + ';';
const source = pinned(game, files, {
  '@pocketrealm/shared':stub(exportsFrom('shared') + exportsFrom('types') +
    'export const SkillType = undefined, SkillXpResult = undefined;'),
  './gameConstants':'shared',
});
const {applyXpGain, calculateCharacterXpGain, levelFromXp, xpForLevel} = await import(source.urls.xp);
const {calculateFleeResult} = await import(source.urls.flee);
source.close();

const skills = ['melee','ranged','magic'];
const next = seed => (Math.imul(seed,1664525) + 1013904223) >>> 0;
const mixed = [6,34,2,1];
function start(seed, {named=false, crafted=false, hp=60, actions=mixed, weak=false} = {}) {
  const xp = [weak ? 0 : xpForLevel(100),named ? xpForLevel(20) : 0,named ? 79 : 0];
  return {named,crafted,actions,seed,hp,stamina:100,mana:50,gold:119,
    weapon:named ? 42 : crafted ? sword.kind : 0, condition:named ? 1 : crafted ? sword.maximum*100 : 0,
    xp, windows:[weak ? 0 : 3499,named ? 3499 : 0,named ? 79 : 0],
    stock:[1,1,...Array(11).fill(0),crafted ? 2 : 0]};
}

// Only schedules with combat or empty turns are selected. Never discard
// another event from an admitted schedule, even a simultaneous discovery.
function schedule(lane,seed,before) {
  if (lane === 'travel') {
    const [word,...turns] = land.travel(land.zones[1].travelCost,seed);
    return {word,turns};
  }
  const [word,,...masks] = land.roll(lane === 'forest' ? 1 : 2,before,15,false,100,seed);
  if (masks.some(m => m & ~1)) return null;
  return {word,turns:masks.flatMap((m,i) => m ? [i+1] : [])};
}

async function trip(s,lane,tier=1,reset=false) {
  const travel = lane === 'travel', zone = lane === 'world' ? 2 : 1;
  const before = zone === 1 ? 30000 : s.progress ?? 0;
  const tape = schedule(lane,s.seed,before);
  if (!tape) return null;
  const offered = travel ? land.zones[1].travelCost : 100;
  const levels = s.xp.map(levelFromXp);
  const gear = await kit(s.weapon ? [s.weapon] : [],s.weapon && !s.condition ? [s.weapon] : []);
  const profile = [s.named ? 0 : 5,0,0,0,0,0];
  const rotation = s.actions.map(id => [id,0,0,0,50,'-']);
  const fights = [];
  const t = {lane,before,tier:travel ? 0 : tier,offered,spent:offered,levels,reset,fights,character:0,lost:0};
  s.seed = tape.word;
  for (const turn of tape.turns) {
    const [mob,prefix,elite,seed] = land.encounter(zone,before,travel ? null : tier,s.seed);
    const r = await ambush({gear,profile,levels,mob,prefix,elite,seed,rotation,reset,
      hp:s.hp,stamina:s.stamina,mana:s.mana,stock:s.stock});
    assert.deepEqual(r.request.split('\t').slice(34,38).map(Number),[0,0,Number(!reset && s.actions.includes(34)),0]);
    assert.deepEqual([r.choices[0].stamina,r.choices[0].mana,r.choices[0].sick],[s.stamina,s.mana,false]);
    const {outcome,shares,rounds,consumed} = r;
    const f = {turn,mob,prefix,elite,seed,outcome,rounds:rounds.length,shares,paid:[0,0,0],consumed,
      first:rounds[0].reason,locked:rounds.some(r => r.reason === 4),
      fractional:!Number.isInteger(s.stamina) || !Number.isInteger(s.mana),
      enemy:r.final[1],maximum:r.words[8],loot:[],result:1};
    fights.push(f);
    Object.assign(s,r.next);
    if (s.condition) {
      const maximum = templates[s.weapon-1].maxDurability;
      [s.condition] = await wear(s.weapon,s.condition,maximum,r.words[11],r.words[12],Number(!!(prefix || elite)));
    }
    if (outcome === 1) {
      [s.seed,...f.loot] = await harvest.drops(mob,s.seed);
      for (const [i,raw] of shares.entries()) {
        if (!raw) continue;
        const grant = applyXpGain(s.xp[i],levelFromXp(s.xp[i]),s.windows[i],raw,skills[i]);
        f.paid[i] = grant.xpAfterEfficiency;
        s.xp[i] += f.paid[i];
        s.windows[i] += f.paid[i];
        t.character += calculateCharacterXpGain(f.paid[i]);
      }
    } else {
      s.seed = next(s.seed);
      const loss = calculateFleeResult({evasionLevel:0,mobLevel:mobs[mob].level,
        maxHp:s.named ? 100 : 125,currentGold:s.gold},s.seed / 2**32);
      s.hp = loss.remainingHp;
      s.gold -= loss.goldLost;
      t.lost = loss.goldLost;
      t.spent = turn;
      f.result = {knockout:2,wounded_escape:3,clean_escape:4}[loss.outcome];
    }
    f.hp = s.hp;
    if (outcome !== 1) break;
  }
  // Loot enters the bag, never the in-flight supply.
  for (const {loot} of fights) for (let i=0; i<loot.length; i+=2) {
    if (loot[i] === 11) s.stock[0] += loot[i+1];
    else assert.equal(harvest.items[loot[i]].itemType,'resource');
  }
  s.stamina = Math.max(0,Math.floor(s.stamina));
  s.mana = Math.max(0,Math.floor(s.mana));
  t.after = travel ? before : (await land.advance(zone,before,tier,t.spent))[1];
  if (zone === 2) s.progress = t.after;
  t.end = {...structuredClone(s),levels:s.xp.map(levelFromXp)};
  return t;
}

// Fixed seeds selected using only the above oracles. Each row continues
// from the previous action's durable integer pools and post-loot cursor.
const games = [];
async function campaign(name,initial,route) {
  const s = structuredClone(initial);
  const trips = [];
  for (const [lane,tier,reset] of route) {
    assert.ok(s.hp > 0);
    const t = await trip(s,lane,tier,reset);
    assert.ok(t,name + ' unexpected discovery');
    trips.push(t);
  }
  games.push({name,initial:{...initial,levels:initial.xp.map(levelFromXp)},trips});
  return trips;
}
const route = [['forest'],['travel'],['world']];
const legacy = await campaign('legacy',start(643),[...route,['world'],['world',1,true]]);
const named = await campaign('named',start(28,{named:true}),route);
for (const chain of [legacy,named]) {
  for (const t of chain.slice(0,3)) {
    assert.ok(!t.lost && t.fights.length >= 2);
    assert.ok(t.fights.some(f => f.paid.filter(Boolean).length >= 2));
    assert.ok(t.fights.some(f => f.shares.some((n,i) => n > f.paid[i])));
  }
  const first = chain[0];
  const total = first.fights.flatMap(f => f.paid).reduce((a,b) => a+b);
  assert.ok(first.character < calculateCharacterXpGain(total));
}
assert.deepEqual(legacy[0].fights[0].loot,[11,1]);
assert.equal(legacy[0].fights[1].first,6);
assert.equal(legacy[1].fights[0].consumed[0],1);
assert.ok(legacy[1].fights.some(f => f.elite));
assert.equal(legacy[3].fights.length,0);
assert.ok(legacy[4].fights[0].locked);
assert.deepEqual([named[0].end.condition,named[0].end.xp[2]],[0,80]);

const low = {weak:true,hp:35};
const [crafted] = await campaign('crafted',start(524,{...low,crafted:true}),[['forest',2]]);
const [road] = await campaign('road',start(15,low),[['travel']]);
for (const t of [crafted,road]) {
  const [win,loss] = t.fights;
  assert.ok(win.loot.length && win.consumed[0] && win.paid[0] && win.paid[2]);
  assert.ok(loss.first === 6 && loss.result === 2 && loss.enemy > 0 && loss.enemy < loss.maximum);
  assert.ok(t.spent < t.offered && t.lost > 0);
}
assert.equal(crafted.end.stock[0],1);
const [draw] = await campaign('draw',start(20,{weak:true,hp:125,actions:[6,3]}),[['forest']]);
assert.deepEqual([draw.fights[0].outcome,draw.fights[0].rounds,draw.fights[0].result],[3,100,3]);
const [escape] = await campaign('escape',start(22,{weak:true,hp:15,actions:[34,1]}),[['world',1,true]]);
assert.ok(escape.fights[0].locked && escape.fights[0].result === 3);
const [quiet] = await campaign('quiet',start(0),[['forest']]);
assert.equal(quiet.fights.length,0);
const [passage] = await campaign('passage',start(5),[['travel']]);
assert.equal(passage.fights.length,0);
console.log(JSON.stringify({revision,games,sword:{kind:sword.kind,code:sword.code,maximum:sword.maximum}}));
