// Node 24. Synthetic campaigns, with all game inputs read from pinned Git blobs.
import assert from 'node:assert/strict';
import {revision} from '../../inventory/pinned.mjs';
import {calculateCharacterXpGain, campaign as play, start, sword} from './patrol-reference.mjs';

// Fixed seeds selected using only the oracles of patrol-reference.mjs.
const games = [];
async function campaign(...args) {
  games.push(await play(...args));
  return games.at(-1).trips;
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
