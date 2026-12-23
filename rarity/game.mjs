// Reuse the pinned synchronous engine functions loaded for the roll experiment.
import { rarity, craft, tiers } from '../rolls/game.mjs';
export { rarity, craft, tiers };

// This projection is for the numeric benchmark. The untimed reference
// invokes the actual upgrade route and observes calls on a synthetic store.
export function project(k, luck, skill, need, known, buff, protection, draw) {
  const name = tiers[k];
  const slots = rarity.getBonusSlotCount(name);
  const next = rarity.getNextRarity(name);
  const base = rarity.getForgeUpgradeCost(name) ?? 0;
  const reroll = rarity.getForgeRerollCost(name) ?? 0;
  const cost = known ? rarity.calculateCraftingTurnDiscount(base, skill, need) : base;
  const chance = rarity.calculateForgeUpgradeSuccessChance(name, luck) ?? 0;
  const adjusted = buff ? Math.min(1, chance * (buff / 100)) : chance;
  const code = !next ? 0 : draw < adjusted ? 1 : protection ? 2 : 3;
  const after = code === 3 ? 5 : k + Number(code === 1);
  const consumed = code ? Number(buff > 0) + (code === 2 ? 2 : 0) : 0;
  const reported = !code ? 0 : code === 2 ? 2 : buff ? 1 : 2 * protection;
  return [slots, next ? tiers.indexOf(next) : 5, base, reroll, cost, chance, adjusted,
    code, after, Number(code !== 0), code === 1 ? 3 : Number(code !== 0), consumed, reported];
}
