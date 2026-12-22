// Keep the source edits identical in the model comparison and Vitest runs.
export const mutations = [
  ['round-elapsed', 'Math.floor(elapsedMs', 'Math.round(elapsedMs'],
  ['lose-carry', '+ regenProgress + elapsedSeconds', '+ elapsedSeconds'],
  ['round-wait-down', 'Math.ceil(scaledTurnsNeeded', 'Math.floor(scaledTurnsNeeded'],
  ['reject-exact-spend', 'currentTurns < amount', 'currentTurns <= amount'],
  ['equivalent-on-grid', 'storedTurns >= bankCap', 'storedTurns > bankCap'],
];
