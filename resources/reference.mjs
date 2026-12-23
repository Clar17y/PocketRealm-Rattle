import assert from 'node:assert/strict';
import { openSync, writeSync, closeSync } from 'node:fs';
import { hp, stamina, mana, tax, restProbe } from './game.mjs';

function grid(name) {
  const nameBase = 'ordered/resources/' + name;
  const a = openSync(nameBase + '.in', 'w'), b = openSync(nameBase + '.expected', 'w');
  let rows = 0, inputs = '', outputs = '';
  function flush() {
    if (writeSync(a, inputs) !== inputs.length || writeSync(b, outputs) !== outputs.length) throw Error('Short write');
    inputs = outputs = '';
  }
  return {
    write(input, result) {
      ++rows;
      inputs += rows + '\t' + input.join('\t') + '\n';
      outputs += rows + '\t' + result.join('\t') + '\n';
      if (inputs.length > 131072) flush();
    },
    close() { flush(); closeSync(a); closeSync(b); return rows; },
  };
}

const view = new DataView(new ArrayBuffer(8));
function bits(value) {
  if (!Number.isFinite(value)) throw Error('Unexpected non-finite output');
  view.setFloat64(0, value, false);
  return view.getBigUint64(0, false);
}

const pools = grid('pools');
const start = new Date(0), end = new Date(0);
const healRates = [
  l => hp.calculateHealPerTurn(l),
  l => stamina.calculateStaminaRestHealPerTurn(l, l, l),
  l => mana.calculateManaRestHealPerTurn(l),
];
function maximum(kind, a, b, c, bonus) {
  if (!kind) return hp.calculateMaxHp({ vitalityLevel: a, equipmentHealthBonus: bonus });
  if (kind === 1) return stamina.calculateMaxStamina({ meleeLevel: a, rangedLevel: b,
    evasionLevel: c, equipmentStaminaBonus: bonus });
  return mana.calculateMaxMana({ magicLevel: a, equipmentManaBonus: bonus });
}
function pool(kind, a, b, c, bonus, stored, elapsed, recovering) {
  const cap = maximum(kind, a, b, c, bonus);
  const level = kind === 1 ? Math.floor((a + b + c) / 3) : a;
  let passive, combat, current, rest;
  end.setTime(elapsed);
  if (kind === 0) {
    passive = hp.calculateRegenPerSecond(a);
    combat = 0;
    rest = hp.calculateHealPerTurn(a);
    current = hp.calculateCurrentHp(stored, start, cap, passive, Boolean(recovering), end);
  } else if (kind === 1) {
    passive = stamina.calculateStaminaRegenPerSecond(a, b, c);
    combat = stamina.calculateStaminaRegenPerRound(a, b, c);
    rest = stamina.calculateStaminaRestHealPerTurn(a, b, c);
    current = stamina.calculateCurrentStamina(stored, start, cap, passive, end);
  } else {
    passive = mana.calculateManaRegenPerSecond(a);
    combat = mana.calculateManaRegenPerRound(a);
    rest = mana.calculateManaRestHealPerTurn(a);
    current = mana.calculateCurrentMana(stored, start, cap, passive, end);
  }
  pools.write([kind, a, b, c, bonus, stored, elapsed, recovering],
    [level, cap, bits(passive), bits(combat), bits(rest), current,
      kind ? 0 : hp.calculateRecoveryCost(cap), kind ? 0 : hp.calculateRecoveryExitHp(cap)]);
}

// All 101 cubed stamina skill triples plus independent boundary combinations.
for (let a = 0; a <= 100; ++a) for (let b = 0; b <= 100; ++b) for (let c = 0; c <= 100; ++c) {
  pool(1, a, b, c, 7, 9, 1667, 0);
}
for (const k of [0, 1, 2]) for (let l = 0; l <= 100; l++) for (const bonus of [0, 21, 65535]) {
  const cap = maximum(k, l, l, l, bonus);
  for (const stored of [0, 1, cap-1, cap, cap+1, 1_000_000])
  for (const ms of [0, 1, 499, 500, 999, 1000, 1001, 1499, 1500, 1667, 2**32, 31_536_000_999])
  for (const recovering of [0, 1]) pool(k, l, l, l, bonus, stored, ms, recovering);
}

const rests = grid('rest');
const ceiling = [0, 0, 0];
const examples = [null, null, null];
let fractional = 0;
function rest(k, l, cap, current, turns, sweep) {
  const rate = healRates[k](l);
  const result = k === 0 ? hp.calculateRestHealing(current, cap, rate, turns)
    : k === 1 ? stamina.calculateStaminaRestHealing(current, cap, turns, rate)
    : mana.calculateManaRestHealing(current, cap, turns, rate);
  const restored = result.newHp ?? result.newStamina ?? result.newMana;
  if (!Number.isInteger(restored)) fractional++;
  if (sweep && result.turnsUsed > turns) {
    ceiling[k]++;
    examples[k] ??= { level: l, turns, rate, healed: result.healedAmount, charged: result.turnsUsed };
  }
  rests.write([k, l, cap, current, turns], [result.turnsUsed, bits(result.healedAmount), bits(restored)]);
}
for (const k of [0, 1, 2]) for (let l = 0; l <= 100; l++) {
  for (let t = 1; t <= 1000; t++) rest(k, l, 1_000_000, 0, t, true);
  for (const cap of [50, 300, 1_000_000]) for (const current of [0, 1, cap-5, cap-1, cap])
  for (const t of [0, 1, 2, 4, 5, 9, 10, 14, 15, 16, 31, 63, 100, 95_042]) {
    if (cap === 1_000_000 && current === 0 && t >= 1 && t <= 1000) continue;
    rest(k, l, cap, current, t, false);
  }
}

const taxes = grid('tax');
let floorChanges = 0, ceilChanges = 0;
let floorExample = null, ceilExample = null;
function conversion(turns, rate) {
  const net = tax.calculateEffectiveTurns(turns, rate);
  const price = tax.calculateInflatedCost(turns, rate);
  taxes.write([turns, rate], [net, price]);
  const idealNet = Math.floor(turns * (100 - rate) / 100);
  const idealPrice = Math.ceil(turns * 100 / (100 - rate));
  if (idealNet !== net) {
    assert.equal(net, idealNet - 1);
    floorChanges++;
    floorExample ??= { turns, rate, net, idealNet };
  }
  if (idealPrice !== price) {
    assert.equal(price, idealPrice + 1);
    ceilChanges++;
    ceilExample ??= { turns, rate, price, idealPrice };
  }
}
for (let rate = 0; rate <= 20; rate++) {
  for (let t = 0; t <= 95_042; t++) conversion(t, rate);
  conversion(1_000_000, rate);
}

const probes = {
  stamina: await restProbe({ turns: 15, currentStamina: 10 }),
  mana: await restProbe({ turns: 15, currentMana: 1, magic: 8 }),
  exactBank: await restProbe({ turns: 15, currentStamina: 10, bank: 15 }),
  lostUpdate: await restProbe({ turns: 15, currentStamina: 10, match: false }),
  hp: await restProbe({ turns: 1, currentHp: 10 }),
  full: await restProbe({ turns: 1 }),
  invalid: await restProbe({ turns: 0 }),
  recovery: await restProbe({ turns: 5, recovering: true }),
};
assert.deepEqual(probes.stamina, { turns: 15, charged: 16, proposed: [105, 94, 53], turnsLeft: 84 });
assert.deepEqual(probes.mana, { turns: 15, charged: 16, proposed: [105, 106, 70], turnsLeft: 84 });
assert.equal(probes.exactBank.code, 'INSUFFICIENT_TURNS');
assert.equal(probes.lostUpdate.code, 'HP_STATE_CHANGED');
assert.equal(probes.lostUpdate.proposedCharge, 16);
assert.equal(probes.hp.proposed[0], 12.2);
assert.equal(probes.full.code, 'FULLY_RESTED');
assert.equal(probes.invalid.code, 'INVALID_TURNS');
assert.equal(probes.recovery.code, 'IS_RECOVERING');
console.log(JSON.stringify({ pools: pools.close(), rest: rests.close(), tax: taxes.close(),
  sweepPerKind: 101000, ceiling, examples, fractional, floorChanges, ceilChanges, floorExample, ceilExample, probes }, null, 2));
