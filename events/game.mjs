import { fileURLToPath } from 'node:url';
import { database, pinned, shared, stub } from '../inventory/pinned.mjs';

const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  engine: ['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  world: ['apps/api/src/services/worldEventService.ts',
    '6deeaf7bda9bf3432534243ebcad8691840002b090bd81f24f8be73ee4c24097'],
}, {
  '@pocketrealm/database': database, '@pocketrealm/shared': 'shared',
  '../logger': stub('export const logger = {};'),
  './roundTimerRegistry': stub('export const roundTimerRegistry = {};'),
});
export const engine = await import(source.urls.engine);
export const world = await import(source.urls.world);
source.close();

export const effects = ['ignored', 'damage_up', 'damage_down', 'hp_up', 'hp_down',
  'spawn_rate_up', 'spawn_rate_down', 'drop_rate_up', 'drop_rate_down', 'yield_up', 'yield_down'];
export const channels = ['mobDamageMultiplier', 'mobHpMultiplier', 'mobSpawnRateMultiplier',
  'resourceDropRateMultiplier', 'resourceYieldMultiplier'];

// Numerical projection used by the timer. The reference separately exercises
// the service with synthetic storage, tax and side effects.
export function project(turns, capacity, perAction, event) {
  const cost = engine.computeEventTurnCost(event);
  const actions = Math.min(Math.floor(turns / cost), Math.ceil(capacity / perAction));
  if (!actions) return [cost, 0, 0, 0, 0, 0, 0, capacity, 0, 0];
  const unclamped = Math.max(1, Math.floor(actions * perAction));
  const raw = Math.min(capacity, unclamped);
  const quantity = event > 1 ? Math.max(1, Math.floor(raw * event)) : raw;
  return [cost, actions, 1, cost * actions, unclamped, raw, quantity,
    Math.max(0, capacity-quantity), Math.max(0, quantity-capacity), Number(quantity >= capacity)];
}
