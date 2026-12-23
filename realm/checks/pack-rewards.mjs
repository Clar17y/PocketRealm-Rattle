// Freeze expected grants before starting any native game. The harness
// supplies a local bag of known size. All rolls come from the pinned game.
import assert from 'node:assert/strict';
import {revision} from '../../inventory/pinned.mjs';

const {limitedLoot} = await import('./hunt-reference.mjs');
const {limitedCache, event} = await import('./finds-reference.mjs');
const {limitedChest} = await import('./coffer-reference.mjs');
const {fight, ambushFight} = await import('./wild-reference.mjs');
const {room} = await import('./room-reference.mjs');
const trail = await import('./trail-reference.mjs');
const {keys, rollMobPrefix} = await import('../../prefixes/game.mjs');
const {grouped, pack} = await import('./pack-reference.mjs');

const scenarios = [];
const variant = n => Math.imul(n + 1, 0x9e3779b1) >>> 0;
const word = x => (Math.imul(x, 1664525) + 1013904223) >>> 0;
const occupied = s => s.stock.filter(Boolean).length + s.gear.reduce((a,b) => a + b, 0);
const free = s => 24 - occupied(s);

function initial(seed, available, known) {
  const stock = Array(18).fill(0);
  for (const code of known) stock[code-1] = 2;
  const gear = Array(20).fill(0);
  gear[0] = 24 - available - known.length;
  return {seed, stock, gear, sessions:[], fallback:0, recipe:0};
}

async function defer(s, items) {
  if (items.length) s.sessions.push(await grouped(items));
}

async function grant(s, mob, seed) {
  const r = await limitedLoot(mob, seed, s.stock, free(s));
  s.seed = r.seed;
  s.stock = r.stock;
  await defer(s, r.overflow);
}

function direct(mob, seed) {
  const original = Math.random;
  let prefix;
  try {
    Math.random = () => (seed = word(seed))/2**32;
    prefix = keys.indexOf(rollMobPrefix());
  } finally {
    Math.random = original;
  }
  const battle = fight(mob, prefix, 125, 202, 53, 100, 0, seed);
  assert.equal(battle[0], 1);
  return battle[3];
}

async function journey(s, turns, tape) {
  const [cursor, , ...masks] = tape;
  s.seed = cursor;
  let hp = 125, stamina = 202, mana = 53;
  const caches = [];
  for (const m of masks) {
    if (m & 1) {
      const [mob, prefix, elite, start] = trail.ambush(5400, 1, s.seed);
      const battle = ambushFight(mob, prefix, elite, hp, stamina, mana, 100, start);
      if (battle[0] !== 1) return false;
      [hp, stamina, mana] = battle.slice(4,7);
      await grant(s, mob, battle[3]);
    }
    if (m & 2) s.seed = trail.site(1, s.seed)[3];
    if (m & 4) s.seed = trail.node(s.seed)[2];
    if (m & 8) {
      const [family, end] = trail.cacheFamily(s.seed);
      s.seed = end;
      caches.push(family);
    }
    if (m & 16) s.seed = trail.exit(5400, 0, s.seed)[1];
    if (m & 32) s.seed = event(s.seed)[1];
  }
  assert.equal(masks.length, turns);
  const overflow = [];
  for (const family of caches) {
    const c = await limitedCache(family, 0, s.seed, s.stock.slice(10,13), free(s));
    s.seed = c.seed;
    s.stock.splice(10, 3, ...c.counts);
    if (c.granted >= 0) s.gear[c.granted]++;
    if (c.fallback) s.fallback++;
    overflow.push(...c.waiting);
  }
  await defer(s, overflow);
  return true;
}

async function record(action, arg, before, after) {
  assert.ok(free(after) >= 0, JSON.stringify({action, arg, before, after}));
  const row = {action, arg, before, after};
  if (after.sessions.length) {
    // Discard one pristine glove, then prefer the last entry of the newest
    // session. A duplicate, invalid index and lower priority pick follow it.
    const entries = after.sessions.at(-1);
    const picks = [entries.length + 1, entries.length-1, entries.length-1, 0];
    const [count, ...selected] = await pack(4, entries.length, free(after)+1, picks.length, ...picks);
    assert.equal(selected.length, count);
    row.claim = {picks, selected};
  }
  scenarios.push(row);
}

for (let mob = 0; mob < 11; mob++) {
  for (let i = 0; i < 12; i++) {
    const seed = variant(12*mob+i);
    const before = initial(seed, i%3, i%4 === 1 ? [1,9,14,17] : []);
    const after = structuredClone(before);
    await grant(after, mob, direct(mob, seed));
    await record('hunt', mob, before, after);
  }
}

for (let family = 0; family < 3; family++) {
  const mob = [1,4,8][family];
  let gear = 0, recipe = 0;
  for (let i = 0; i < 3000 && (i < 15 || !gear || !recipe); i++) {
    const seed = variant(5000*family+i);
    const before = initial(seed, i < 15 ? i%3 : 0, i%5 === 2 && i < 15 ? [14,16,18] : []);
    const after = structuredClone(before);
    const battle = room(125, 202, 53, 100, seed, [[mob,0,0],[mob,0,0]]);
    assert.equal(battle[0], 1);
    const result = await limitedChest(family, battle[3], after.stock, free(after));
    const heldBack = result.waiting.some(([key]) => key > 18);
    if (i >= 15 && !heldBack && !result.recipe) continue;
    if (heldBack) gear++;
    if (result.recipe) recipe++;
    after.stock = result.stock;
    after.seed = result.seed;
    after.recipe = result.recipe;
    if (result.granted >= 0) after.gear[result.granted]++;
    await defer(after, result.waiting);
    await record('room', family, before, after);
  }
  assert.ok(gear > 0 && recipe > 0);
}

let trips = 0, double = 0;
for (let i = 0; i < 2500 && (trips < 20 || double < 2); i++) {
  const seed = variant(i);
  const turns = i < 200 ? 500 : 2500;
  const tape = trail.tape(5400, 0, 0, turns, seed);
  const caches = tape.slice(2).filter(m => m & 8).length;
  if (!caches || (trips >= 20 && caches === 1)) continue;
  for (const [slots, existing] of [[0,[]],[0,[11,14]],[1,[]],[2,[12,15]]]) {
    const before = initial(seed, slots, existing);
    const after = structuredClone(before);
    if (await journey(after, turns, tape)) await record('journey', turns, before, after);
  }
  trips++;
  if (caches > 1) double++;
}
assert.ok(trips >= 20 && double >= 2);
assert.ok(scenarios.some(r => r.after.fallback && r.after.sessions.length > 1));
console.log(JSON.stringify({revision, scenarios}));
