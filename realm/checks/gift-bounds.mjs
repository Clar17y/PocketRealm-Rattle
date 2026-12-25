// Independent coordinate-wise maxima. Each column may use a different
// loadout. No claim that one RNG stream or campaign reaches every extreme.
import assert from 'node:assert/strict';
import {parseArgs} from 'node:util';
import {pinned, revision, shared} from '../../inventory/pinned.mjs';
import {fixture as forge} from './forge-reference.mjs';
import {stats} from './smith-reference.mjs';
import {fixture} from './gift-reference.mjs';

export async function engine(game) {
  const {urls,close} = pinned(game,{
    shared,
    hp:['packages/game-engine/src/hp/hpCalculator.ts',
      '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
    crit:['packages/game-engine/src/crafting/craftingCrit.ts',
      '2ca7e6693d2a3872963c4394725474ff90f82900770620874da6e72f601d2bd4'],
    rarity:['packages/game-engine/src/items/itemRarity.ts',
      '5868a40c3742ad9b9dfca248032c51a00823d570b7494dd8462555757ebeebb3'],
  },{'@pocketrealm/shared':'shared'});
  // Forge already loaded these same engine modules and their dependencies.
  try {
    return {...await import(urls.crit),...await import(urls.rarity),...await import(urls.hp),
      ...await import(urls.shared)};
  } finally {
    close();
  }
}

export const scale = key => key.startsWith('crit') ? 100 : 1;
function units(key,value) {
  const n = Math.round(value * scale(key));
  assert.ok(n >= 0 && Math.abs(value - n / scale(key)) < 1e-12,key);
  return n;
}

// The original single-pick magnitude is monotone in the percentage draw.
// Its generated-word upper endpoint is in Forge's alphabet. Force the same
// stat four times through the original rarity loop and check the sum too.
export function bonuses(engine, template, piece) {
  const {itemType,baseStats,slot} = template;
  const pool = engine.getEligibleBonusStats(itemType,baseStats,slot);
  if (piece) {
    assert.deepEqual(piece.template,template);
    assert.deepEqual(piece.pool,pool);
  }
  return Object.fromEntries(pool.map((key,i) => {
    const statRolls = Array(4).fill((i+0.5)/pool.length);
    const rolled = engine.rollBonusStatsForRarity({itemType,baseStats,slot,rarity:'legendary',
      statRolls,bonusPercentRolls:Array(4).fill(1)});
    assert.deepEqual(Object.keys(rolled),[key]);
    const bonus = units(key,rolled[key]);
    assert.ok(bonus > 0 && bonus % 4 === 0);
    if (piece) {
      const choices = piece.pairs.filter(p => p && p[0] === stats.indexOf(key)+1);
      assert.equal(bonus,4*Math.max(...choices.map(p => p[1])));
    }
    return [key,bonus];
  }));
}

export async function maximum(f, candidates, key) {
  const best = new Map();
  for (const {kind,template,bonuses} of candidates) {
    // Zero-durability backpacks affect capacity separately. Empty, broken
    // or unavailable slots cannot increase these nonnegative working stats.
    if (!template.maxDurability) continue;
    const {slot,baseStats} = template;
    const base = units(key,baseStats[key] ?? 0), bonus = bonuses[key] ?? 0;
    if (base + bonus > (best.get(slot)?.total ?? 0)) {
      best.set(slot,{kind,base,bonus,total:base+bonus});
    }
  }
  const choices = f.slots.map(slot => best.get(slot)).filter(Boolean);
  const items = choices.map(({kind,bonus}) => {
    const template = f.templates[kind-1];
    return {template,currentDurability:template.maxDurability,
      bonusStats:bonus ? {[key]:bonus / scale(key)} : null};
  });
  const total = choices.reduce((sum,p) => sum + p.total,0);
  assert.equal(units(key,(await f.totals(items))[key]),total);
  for (const [i,p] of choices.entries()) {
    const broken = items.with(i,{...items[i],currentDurability:0});
    const omitted = items.toSpliced(i,1);
    assert.deepEqual(await f.totals(broken),await f.totals(omitted));
    assert.equal(units(key,(await f.totals(omitted))[key]),total-p.total);
  }
  return {total,choices};
}

export async function bounds(f) {
  const {gear} = await forge(f.game);
  const e = await engine(f.game);
  assert.deepEqual(e.ITEM_RARITY_CONSTANTS.ORDER.map(e.getBonusSlotCount),[0,1,2,3,4]);
  assert.equal(e.getNextRarity('legendary'),null);
  const gifts = new Set(f.gifts.values());
  const local = [], vex = [];
  let pools = 0;
  for (const [i,template] of f.templates.entries()) {
    const kind = i+1, piece = gear.get(kind);
    assert.ok(Object.keys(template.baseStats).every(k => f.statNames.includes(k)));
    // No second copy of a gift for a reroll, and no legendary upgrade.
    const picks = gifts.has(kind) ? {} : bonuses(e,template,piece);
    pools += Object.keys(picks).length;
    (piece || gifts.has(kind) ? local : vex).push({kind,template,bonuses:picks});
  }
  assert.deepEqual(vex.map(p => p.template.id),['vex_wayfarer_aegis','vex_spiritbound_aegis']);
  const starters = [...gear.values()].filter(p => !p.recipe);
  assert.deepEqual(starters.map(p => p.kind),[41,42,43,136]);
  assert.deepEqual([gear.size-starters.length,gifts.size,local.length],[137,19,160]);
  const mixed = {}, withVex = {}, examples = {};
  for (const key of f.statNames) {
    const {total,choices} = await maximum(f,local,key);
    mixed[key] = total;
    withVex[key] = (await maximum(f,[...local,...vex],key)).total;
    if (key === 'armor' || key === 'health') examples[key] = choices;
  }
  const limits = Object.fromEntries(f.statNames.filter(k => scale(k) === 1)
    .map(k => [k,k === 'armor' ? 249 : k === 'health' ? 128 : 200]));
  const exceeds = values => Object.keys(limits).filter(k => values[k] > limits[k]);
  const c = e.CHARACTER_CONSTANTS;
  const attributes = c.STARTING_ATTRIBUTE_POINTS + c.MAX_LEVEL - 1 + f.points;
  const hp = equipmentHealthBonus => e.calculateMaxHp({vitalityLevel:attributes,equipmentHealthBonus});
  assert.deepEqual([f.points,attributes,hp(0)],[56,160,900]);
  return {crafted:gear.size-starters.length,starters:starters.length,gifts:gifts.size,
    repeatedStatCases:pools,limits,mixed,exceeds:exceeds(mixed),examples,
    attributes,hpWithGear:hp(mixed.health),hpWithoutGear:hp(0),
    includingUnconfirmedVex:{kinds:vex.map(p => p.kind),withVex,exceeds:exceeds(withVex)},
    scope:'Per-stat sums of slot maxima, including four duplicate picks on non-gifts. ' +
      'Crit in percentage points. Working stats only. Vex producers and joint RNG reachability unverified.'};
}

if (import.meta.main) {
  const {values} = parseArgs({options:{game:{type:'string'}}});
  console.log(JSON.stringify({revision,...await bounds(await fixture(values.game))}));
}
