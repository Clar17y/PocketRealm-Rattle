import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  chest: ['packages/game-engine/src/exploration/encounterChest.ts',
    '6f872b08a204a36617296e687cff4bc1ceee99822dbe71988ab98fe1161d5648'],
}, { '@pocketrealm/shared': 'shared' });
export const chest = await import(source.urls.chest);
source.close();
export const sizes = ['small', 'medium', 'large'];
export const ranks = ['common', 'uncommon', 'rare', 'epic', 'legendary'];

// Benchmark the room-count rules and pure projection. The reference calls
// the pinned asynchronous service separately with a recording drop writer.
export function project(rooms, bonus, elites, bosses, signature, eligible, count, known, material, recipe, advanced, pick) {
  const tier = ranks.indexOf(chest.getChestRarityForRoomCount(rooms));
  const rolled = chest.rollChestMaterialRollsByRoomCount(rooms, () => material);
  const factor = 1 + (rooms ? bonus / rooms : 0)*0.5;
  const base = Math.ceil(rolled * factor);
  const reported = Math.ceil(rolled * (factor + (elites*0.2 + bosses*0.5)));
  const extra = eligible ? Math.max(0, reported-base) : 0;
  const signatures = signature ? 1 + elites + 2*bosses : 0;
  const recipeChance = chest.getChestRecipeChanceForRoomCount(rooms) * factor;
  const advancedChance = chest.getChestAdvancedItemChanceForRoomCount(rooms) * factor;
  const passed = recipe < recipeChance;
  const unlocked = passed && known < count;
  const grant = unlocked ? 1 : advanced < advancedChance && count ? 2 : 0;
  const index = unlocked ? 1 + known + Math.floor(pick * (count-known))
    : grant ? 1 + Math.floor(pick * count) : 0;
  return [tier, rolled, factor, base, reported, extra, signatures, recipeChance, advancedChance,
    Number(passed), Number(unlocked), grant, index, unlocked ? 123 : grant ? 1245 : 124];
}
