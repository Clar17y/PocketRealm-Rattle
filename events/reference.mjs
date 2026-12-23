import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { channels, effects, engine, world, project } from './game.mjs';
import { gather } from './service.mjs';

const next = generator(20261222);
const make = name => grid('ordered/events/' + name);
const target = make('target'), lists = make('effects'), mobs = make('mob'), batches = make('gather');
const nameOf = n => n ? String(n) : undefined;
const context = (family, resource) => ({mobFamilyId: nameOf(family), resourceType: nameOf(resource)});
function event([tag, percent, family, resource]) {
  return { effectType: effects[tag], effectValue: percent / 100, targetFamily: nameOf(family),
    targetResource: nameOf(resource), title: effects[tag] };
}
const neighbors = n => [fromBits(bits(n)-1n), n, fromBits(bits(n)+1n)];
const summary = { matches: 0, orderChanges: 0, costChanges: 0, identity: 0, overshoot: 0,
  unflaggedExcess: 0, denied: 0, deletions: 0, updates: 0, checksum: 0 };
const examples = {};
for (const family of [0,1,2,65535]) for (const resource of [0,1,2,65535])
for (const who of [0,1,2,65535]) for (const what of [0,1,2,65535]) {
  const effect = event([9, 50, family, resource]);
  const m = world.computeZoneModifiers([effect], [], context(who, what));
  const hit = Number(m.resourceYieldMultiplier === 1.5);
  summary.matches += hit;
  target.write([family, resource, who, what], [hit]);
}

function chain(who, what, split, rows) {
  const all = rows.map(event), ctx = context(who, what);
  const mods = world.computeZoneModifiers(all.slice(0, split), all.slice(split), ctx);
  // Use the service's own target filter with no type-specific badge exclusions.
  const included = world.filterEventModifiers(all.slice(0, split), all.slice(split), ctx);
  const yieldFactor = engine.computeResourceYieldMultiplier(included);
  assert.equal(yieldFactor, mods.resourceYieldMultiplier);
  const cost = engine.computeEventTurnCost(yieldFactor);
  const answer = channels.map(k => bits(mods[k]));
  const id = lists.write([who, what, split, rows.length, ...rows.flat()], [...answer, bits(cost)]);
  const reversed = engine.computeResourceYieldMultiplier([...included].reverse());
  if (yieldFactor !== reversed) {
    summary.orderChanges++;
    examples.order ??= { id, yieldFactor, reversed };
  }
  const changed = engine.computeEventTurnCost(reversed);
  if (cost !== changed) {
    summary.costChanges++;
    examples.cost ??= { id, yieldFactor, reversed, cost, changed, rows };
  }
}
chain(0, 0, 0, []);
for (const tag of effects.keys()) for (const pct of [0,1,10,20,25,30,50,75,90,91,100,1000]) {
  chain(1,2,1,[[tag,pct,0,0]]);
}
for (const a of [1,10,20,25,30,33,40,50,60,75,80,90,99,100])
for (const b of [1,10,20,25,30,33,40,50,60,75,80,90,99,100])
for (const c of [1,10,20,25,30,33,40,50,60,75,80,90,99,100])
for (const first of [9,10]) {
  chain(1, 2, 2, [[first,a,0,0],[10,b,0,0],[10,c,0,0]]);
}
for (let i = 0; i < 50000; i++) {
  const n = next()%9;
  const rows = Array.from({length:n}, () =>
    [next()%effects.length, next()%101, next()%3 ? 0 : next()%3+1, next()%3 ? 0 : next()%3+1]);
  chain(next()%4, next()%4, next()%(n+1), rows);
}
chain(1, 1, 2048, Array.from({length:4096}, (_,i) => [i === 2047 ? 10 : 0, 25, 0, 0]));
// A second long list actively updates all channels, with one pair split
// across the zone/world boundary. Keep it separate from realistic lengths.
chain(1, 1, 2047, Array.from({length:4096}, (_,i) =>
  [2 * (Math.floor(i/2) % 5) + 1 + i%2, i%2 ? 13 : 15, 0, 0]));

const multipliers = [0, ...neighbors(0.1), 0.25, 0.5, 0.7, 0.75, 0.8,
  ...neighbors(1), 1.1, 1.2, 1.25, 1.5, 1.75, 2, 16];
for (const hp of [0,1,2,3,5,7,10,15,25,50,100,999,1000000])
for (const low of [0,1,5,10,99,100,999999])
for (const h of multipliers) for (const d of multipliers) {
  const original = Object.freeze({ id: 'mob', hp, damageMin: low, damageMax: low+1 });
  const out = engine.applyMobEventModifiers(original, {mobHpMultiplier:h, mobDamageMultiplier:d});
  assert.equal(out.id, original.id);
  const same = Number(out === original);
  summary.identity += same;
  mobs.write([hp, low, low+1, bits(h), bits(d)], [same, out.hp, out.damageMin, out.damageMax]);
}

let rows = 0;
function record(input, output) {
  const [turns, capacity, per, factor] = input;
  assert.ok(per >= 0.1 && per <= 100000 && factor >= 0.01 && factor <= 16);
  assert.equal(output[7]-output[8], capacity-output[6]);
  rows = batches.write([turns, capacity, bits(per), bits(factor)], output);
  for (const field of output) summary.checksum += field;
}
async function route(request) {
  const r = await gather(request);
  const {inputs, result, error, steps, capacityLimited} = r;
  record(inputs, result);
  if (error) summary.denied++;
  else if (result[9]) summary.deletions++;
  else summary.updates++;
  if (result[8]) {
    summary.overshoot++;
    if (!capacityLimited) summary.unflaggedExcess++;
    examples.excess ??= { row: rows, inputs, result, steps, capacityLimited };
  }
}
const bonus = {effectType:'yield_up', effectValue:0.5, title:'More ore', targetResource:'ore'};
const shortage = {effectType:'yield_down', effectValue:0.3, title:'Wood shortage', targetResource:'wood'};
await route({turns:30, capacity:4, base:4, zone:[bonus]});
const label = await gather({turns:30, capacity:8, base:2, zone:[shortage, bonus]});
assert.equal(label.inputs[3], 1.5);
assert.equal(label.title, 'Wood shortage');
examples.label = label;
const conflict = await gather({turns:30, capacity:8, conflict:true});
assert.deepEqual(conflict, {error:'NODE_STATE_CHANGED', steps:'spend-update'});
const last = await gather({turns:30, capacity:1, conflict:true});
assert.deepEqual(last, {error:'NODE_STATE_CHANGED', steps:'spend-delete'});
const zones = [[], [bonus], [shortage], [shortage, bonus],
  [{effectType:'yield_down', effectValue:0.25}], [{effectType:'yield_down', effectValue:0.3}],
  [{effectType:'yield_down', effectValue:0.95}], [{effectType:'yield_up', effectValue:0.25}]];
for (const zone of zones)
for (const turns of [30,31,39,40,42,43,60,90,150,300,95040])
for (const capacity of [1,2,3,4,10,11,100,101,1000,1000000])
for (const base of [1,2,5,10])
for (const level of [1,2,4,11,99])
for (const champion of [0,1]) {
  await route({zone, turns, capacity, base, level, champion});
}
while (rows < 100000) {
  await route({zone:zones[next()%zones.length],world:next()%2 ? [bonus] : [],
    turns:30+next()%95011,capacity:1+next()%1000000,base:1+next()%100,level:1+next()%100,
    bonus:next()%51,champion:next()%2});
}
const requests = rows;
for (const turns of [0,1,29,30,31,60,1000,95040])
for (const capacity of [1,2,3,7,100,999,1000000])
for (const per of [0.1,0.5,1,1.1,1.25,1.5,2.25,10,100000])
for (const factor of [0.01,0.1,0.3,0.5,0.6,0.7,0.75,0.8,0.9,...neighbors(1),1.1,1.5,2,16]) {
  const input = [turns,capacity,per,factor];
  record(input, project(...input));
}
while (rows < 160000) {
  const input = [next()%95041,1+next()%1000000,(10+next()%1000000)/100,(1+next()%1600)/100];
  record(input, project(...input));
}
assert.ok(Number.isSafeInteger(summary.checksum));
assert.equal(rows,160000);
console.log(JSON.stringify({target:target.close(), effects:lists.close(), mob:mobs.close(), gather:batches.close(),
  requests, ...summary, examples, conflict, last}, null, 2));
