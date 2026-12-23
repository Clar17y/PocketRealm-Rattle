import { fileURLToPath } from 'node:url';
import { pinned, shared, stub } from '../inventory/pinned.mjs';

const tiers = ['packages/shared/src/utils/tierUtils.ts',
  '2a4cb8be2730ce1dbb992fcb353ef3bd44c123f7f2a9eaccaee85b4f440ff8c6'];
const url = entry => JSON.stringify(new URL('../game/'+entry[0],import.meta.url).href);
const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)), {
  shared,tiers,
  mobs:['packages/game-engine/src/exploration/mobTierFilter.ts',
    'b35ab0410dd767785419cc0630ae4e833d567d32d74ed2fb10b9565e76c033a6'],
  pick:['apps/api/src/utils/pickWeighted.ts',
    'b2a0d9d4d9bbbe0f1872568e4d3e1604c9d7b37cd07e5a9daf29fac525bc4ae8'],
}, {
  '../constants/gameConstants':'shared',
  '@pocketrealm/shared':stub('export * from '+url(shared)+';export * from '+url(tiers)+';'),
});
export const {filterAndWeightMobsByTier,selectTierWithBleedthrough} = await import(source.urls.mobs);
export const {getHighestUnlockedTier,resolveZoneTiers} = await import(source.urls.tiers);
export const {pickWeighted} = await import(source.urls.pick);
export const constants = await import(source.urls.shared);
source.close();

// Synchronous batch. The original picker takes no draw for an empty or
// nonpositive list. Return its actual use separately from the chosen position.
export function withPicker(run) {
  const original = Math.random;
  let draw, used;
  const weight = item => item.encounterWeight;
  try {
    Math.random = () => {
      if (used++) throw Error('Extra selection draw');
      return draw;
    };
    return run((items, value) => {
      draw = value;
      used = 0;
      const chosen = pickWeighted(items,weight);
      return {index:chosen?.index ?? 0,used};
    });
  } finally {
    Math.random = original;
  }
}
