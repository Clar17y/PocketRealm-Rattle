import { craft,rarity,tiers,multiplier } from '../rolls/game.mjs';
import { item,stats,replay } from '../bonuses/game.mjs';
export { craft,rarity,tiers,item,stats,replay };

export const key = name => stats.indexOf(name)+1;
export const poolCode = pool => pool.reduceRight((n,stat)=>16*n+key(stat),0);
export const floats = i => (i>=2 && i<=4) || i===6 || i>=10;

export function input(kind,slot,base,skill,need,luck,champion) {
  return {...item(kind,slot,base),skillLevel:skill,requiredLevel:need,luckStat:luck,
    championMultiplier:multiplier(champion)};
}

// Mimic the two consecutive calculations before the non-stackable inventory write.
export function chain(data,tape,reset,count,out,start=0) {
  reset(tape);
  const first = craft.calculateCraftingCrit(data);
  const initial = count();
  const kept = rarity.rollBonusStatsForRarity({itemType:data.itemType,slot:data.slot,
    baseStats:data.baseStats,rarity:first.rarity});
  const tier = tiers.indexOf(first.rarity);
  out[start] = tier;
  out[start+1] = +first.isCrit;
  out[start+2] = first.critChance;
  out[start+3] = first.rareCraftChance;
  out[start+4] = first.epicCraftChance;
  out[start+5] = key(first.bonusStat);
  out[start+6] = first.bonusValue??0;
  out[start+7] = initial;
  out[start+8] = count();
  out[start+9] = kept ? rarity.getBonusSlotCount(first.rarity) : 0;
  for (let i=0;i<stats.length;i++) out[start+10+i] = kept?.[stats[i]]??0;
}
