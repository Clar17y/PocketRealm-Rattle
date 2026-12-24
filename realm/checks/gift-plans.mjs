// Offline inputs for gift_restart.py. No native catalogue, saves or responses.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture as badges} from './badge-reference.mjs';
import {fixture as outfit} from './outfit-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';

process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const {values:{game, seed}} = parseArgs({options:{game:{type:'string'}, seed:{type:'string'}}});
assert.ok(game && Number.isInteger(+seed));
const api = await badges(game);
const f = await outfit(game);
const {price, wear} = await upkeep(game);
const gifts = api.catalogue.flatMap((d,id) => {
  const [,,kind] = api.reward(d);
  if (!kind) return [];
  const t = f.templates[kind-1];
  assert.deepEqual([d.category,d.threshold,d.rewards[0].itemTemplateId,t.maxDurability,t.sellPrice],
    ['family',5000,t.id,200,0]);
  return [[id,kind]];
});
assert.deepEqual(gifts, Array.from({length:19}, (_,i) => [54+3*i,144+i]));
const [id,kind] = gifts[0];
const t = f.templates[kind-1], slot = f.slots.indexOf(t.slot)+1;
assert.deepEqual([t.id,slot,f.rarities[4]], ['achievement_vermin_gloves',7,'legendary']);
const metric = api.metrics[id];
assert.deepEqual(await api.check(metric,4999,false), [52,53]);
assert.deepEqual(await api.check(metric,5000,false), [52,53,54]);
// permission checks the original insert (owner, template, rarity, quantity)
// and the complete in-memory transaction state, including a second attempt.
assert.deepEqual(await api.permission('CLAIM',id,0), ['ERR','NOT_UNLOCKED']);
assert.deepEqual(await api.permission('CLAIM',id,1), ['OK',0,0,kind]);
assert.deepEqual(await api.permission('CLAIM',id,2), ['ERR','ALREADY_CLAIMED']);
assert.deepEqual(await price(kind,20000,200,5), [0]);
assert.equal(await f.equip(kind,slot,100,1,1,1,1,1), 'OK');
const {totals,capacity} = await f.stats(0,0,[[kind,5,1,...f.statNames.map(() => 0)]]);
assert.deepEqual([totals.attack,totals.dodge,capacity], [5,3,24]);
assert.equal((await f.stats(0,capacity+1,[])).availableSlots,0);

// The normal Field Mouse tape from hunt_bench.mouse with the two changed
// inputs to damageCalculator (Melee 1 plus attack, zero evasion plus dodge).
// Also run unarmed so Python can compare every roll outcome to the old tape.
function mouse(attack,dodge) {
  let word = +seed;
  function draw() {
    word = (Math.imul(word,1664525) + 1013904223) >>> 0;
    return word / 2**32;
  }
  const low = 1 + Math.floor((1+attack)/5), high = 5 + Math.floor((1+attack)/2);
  function strike(player) {
    const chance = player ? .25 : 1 / (1 + ((3+dodge)/8)**1.5);
    const face = 1 + Math.floor(20*draw());
    if (face === 1 || (face !== 20 && draw() >= chance)) return 0;
    const raw = player ? low + Math.floor(draw()*(high-low+1)) : 1 + Math.floor(draw()*3);
    let hit = player ? Math.floor(raw*.6) : raw;
    if (draw() < .05) hit = Math.floor(hit*1.5);
    return Math.max(1, player ? Math.floor(hit*(1-1/101)) : hit);
  }
  assert.ok(draw()*156 < 100);
  const initiative = word, first = Math.floor(draw()*20) >= Math.floor(draw()*20);
  const rounds = [];
  let hp = 125, enemy = 8, dealt = 0, taken = 0;
  for (let n=1; n<=100 && enemy && hp>0; n++) {
    const before = hp, mob = enemy;
    if (!first) hp -= strike(false);
    if (hp>0) enemy = Math.max(0,enemy-strike(true));
    if (first && enemy) hp -= strike(false);
    dealt += Number(enemy < mob);
    taken += Number(hp < before);
    rounds.push([n,hp,enemy]);
  }
  assert.ok(hp > 0 && !enemy);
  const drops = [.5,.3].map(p => {
    if (draw() >= p) return 0;
    draw();
    return 1;
  });
  return {initiative,rounds,drops,word,dealt,taken};
}
const plain = mouse(0,0), fight = mouse(totals.attack,totals.dodge);
const [current] = await wear(kind,20000,200,fight.dealt,fight.taken,0);
assert.ok(current > 0 && current < 20000);
console.log(JSON.stringify({revision,gifts,title:api.catalogue[id].title,name:t.name,slot,capacity,plain,fight,current}));
