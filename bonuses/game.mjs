import { craft, rarity, tiers } from '../rolls/game.mjs';

export const stats = ['attack', 'magicPower', 'rangedPower', 'armor', 'health', 'dodge',
  'accuracy', 'luck', 'magicDefence', 'critChance', 'critDamage', 'inventorySlots'];
export const slots = [undefined, 'main_hand', 'off_hand', 'head', 'chest', 'legs', 'boots',
  'gloves', 'neck', 'belt', 'ring', 'charm', 'backpack'];
const kinds = ['resource', 'weapon', 'armor'];
const ids = new Map(stats.map((name, i) => [name, i+1]));

export function item(kind, slot, base) {
  const baseStats = {};
  for (let i = 0; i < 9; i++) baseStats[stats[i]] = base[i];
  baseStats.inventorySlots = base[9];
  return { itemType: kinds[kind], slot: slots[slot], baseStats };
}

// Only synchronous game functions run here. Install the callback once per
// batch and replace its input before each independent item.
export function replay(fn) {
  const original = Math.random;
  let tape = [], cursor = 0;
  const reset = draws => { tape = draws; cursor = 0; };
  const count = () => cursor;
  try {
    Math.random = () => {
      if (cursor >= tape.length) throw Error('Exhausted tape');
      return tape[cursor++];
    };
    return fn(reset, count);
  } finally {
    Math.random = original;
  }
}

// The timed game projection calls the original per-pick helper once for
// each active slot. The untimed reference also calls the whole rarity helper.
export function project(kind, slot, tier, supplied, base, draws, reset, count) {
  const input = item(kind, slot, base);
  const pool = craft.getEligibleBonusStats(input.itemType, input.baseStats, input.slot);
  const n = pool.length ? rarity.getBonusSlotCount(tiers[tier]) : 0;
  const output = new Array(24).fill(0);
  output[0] = pool.reduceRight((acc, key) => acc * 16 + ids.get(key), 0);
  output[1] = pool.length;
  output[2] = n;
  reset(draws);
  for (let i = 0; i < n; i++) {
    const pick = craft.rollBonusStat(pool, input.baseStats, supplied ? {
      statRoll: draws[2*i], bonusPercentRoll: draws[2*i+1],
    } : undefined);
    const key = ids.get(pick.stat);
    if (!key) throw Error('Unknown stat');
    output[4+2*i] = key;
    output[5+2*i] = pick.value;
    output[11+key] += pick.value;
  }
  output[3] = count();
  return output;
}
