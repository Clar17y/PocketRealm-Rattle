// Node 24. Explorations and journeys fought by the pinned original, for
// patrol-plans.mjs and tutorial-plans.mjs. land and harvest both take their
// fixture path from argv[3].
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
export const sword = await roll(59, 1, 0, false, 308453279);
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
export const {applyXpGain, calculateCharacterXpGain, levelFromXp, xpForLevel} = await import(source.urls.xp);
const {calculateFleeResult} = await import(source.urls.flee);
source.close();

const skills = ['melee','ranged','magic'];
const next = seed => (Math.imul(seed,1664525) + 1013904223) >>> 0;
const mixed = [6,34,2,1];
export function start(seed, {named=false, crafted=false, hp=60, actions=mixed, weak=false} = {}) {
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

// The original's guided exploration meets this creature of the region.
function weakest(zone) {
  const local = mobs.filter(m => m.zoneId === land.zones[zone].id);
  return mobs.indexOf(local.find(m => m.name === 'Field Mouse') ?? local[0]);
}

// It draws nothing before its fight on turn 50.
async function trip(s,lane,tier=1,reset=false,guided=false) {
  const travel = lane === 'travel', zone = lane === 'world' ? 2 : 1;
  const before = zone === 1 ? s.forest ?? 30000 : s.progress ?? 0;
  const tape = guided ? {word:s.seed,turns:[50]} : schedule(lane,s.seed,before);
  if (!tape) return null;
  const offered = travel ? land.zones[1].travelCost : 100;
  const levels = s.xp.map(levelFromXp);
  const gear = await kit([s.weapon,s.shield && 136].filter(Boolean),s.weapon && !s.condition ? [s.weapon] : []);
  const profile = s.profile ?? [s.named ? 0 : 5,0,0,0,0,0];
  const rotation = s.actions.map(id => [id,0,0,0,50,'-']);
  const fights = [];
  const maxHp = 100+5*profile[0]+gear.equipment.health;
  const t = {lane,before,tier:travel ? 0 : tier,offered,spent:offered,levels,reset,fights,character:0,lost:0};
  if (guided) t.maximum = maxHp;
  s.seed = tape.word;
  for (const turn of tape.turns) {
    const [mob,prefix,elite,seed] = guided ? [weakest(zone),0,0,s.seed] :
      land.encounter(zone,before,travel ? null : tier,s.seed);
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
    if (s.shield) [s.shield] = await wear(136,s.shield,40,r.words[11],r.words[12],Number(!!(prefix || elite)));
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
      const loss = calculateFleeResult({evasionLevel:0,mobLevel:mobs[mob].level,maxHp,currentGold:s.gold},s.seed / 2**32);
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

// Each trip continues from the previous action's durable integer pools and
// post-loot cursor.
export async function campaign(name,initial,route) {
  const s = structuredClone(initial);
  const trips = [];
  for (const leg of route) {
    assert.ok(s.hp > 0);
    const t = await trip(s,...leg);
    assert.ok(t,name + ' unexpected discovery');
    trips.push(t);
  }
  return {name,initial:{...initial,levels:initial.xp.map(levelFromXp)},trips};
}
