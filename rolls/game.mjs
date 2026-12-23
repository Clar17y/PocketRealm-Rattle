// The four engine modules use only pinned code and shared constants.
import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

const game = fileURLToPath(new URL('../game/', import.meta.url));
const source = pinned(game, {
  shared,
  gem: ['packages/game-engine/src/gathering/gatheringCrit.ts',
    '754b6fdcb91442dd733065526d816925a3f8b936821bad4af826ba40dee470d7'],
  craft: ['packages/game-engine/src/crafting/craftingCrit.ts',
    '2ca7e6693d2a3872963c4394725474ff90f82900770620874da6e72f601d2bd4'],
  rarity: ['packages/game-engine/src/items/itemRarity.ts',
    '5868a40c3742ad9b9dfca248032c51a00823d570b7494dd8462555757ebeebb3'],
  math: ['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
}, { '@pocketrealm/shared': 'shared', '../utils/math': 'math', '../crafting/craftingCrit': 'craft' });
export const gem = await import(source.urls.gem);
export const craft = await import(source.urls.craft);
export const rarity = await import(source.urls.rarity);
export const constants = await import(source.urls.shared);
source.close();

export const tiers = constants.ITEM_RARITY_CONSTANTS.ORDER;
export const multiplier = flag => flag ? constants.PREMIUM_CONSTANTS.BONUS_MULTIPLIER : 1;
export const equipment = {
  itemType: 'weapon', slot: 'main_hand', baseStats: { attack: 70, accuracy: 20, luck: 10 },
};
export const resource = { itemType: 'resource', baseStats: null };
