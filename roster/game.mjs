import { filterAndWeightMobsByTier as filter, getHighestUnlockedTier } from '../spawns/game.mjs';
export { withPicker } from '../spawns/game.mjs';

// The travel caller keeps the full filtered list. The synchronous picker
// returns the original one-based position stored on the selected item.
export function travel(progress, draw, config, mobs, pick) {
  const top = getHighestUnlockedTier(progress, config);
  const kept = filter(mobs, progress, config);
  const {index, used} = pick(kept, draw);
  const chosen = index || kept[0]?.index || 0;
  let total = 0;
  let hit = 0;
  for (let i=0; i<kept.length; i++) {
    const m = kept[i];
    total += Math.max(0, m.encounterWeight);
    if (index === m.index) hit = i+1;
  }
  return {top, kept, total, hit, chosen, used};
}
