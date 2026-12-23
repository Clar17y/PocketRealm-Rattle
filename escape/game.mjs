import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  flee: ['packages/game-engine/src/hp/fleeMechanics.ts',
    'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
  mob: ['packages/game-engine/src/combat/persistedMobRegen.ts',
    'c45b11713c034da669ac821795842b528e560460e8794a5f67be5e6936d8e4e5'],
  boss: ['packages/game-engine/src/combat/bossContribution.ts',
    'd048f90ec782cba53bd18d10202b8d4d51e56438be70289600e9b2cdb0fbe6d2'],
}, { '@pocketrealm/shared': 'shared' });
export const flee = await import(source.urls.flee);
export const mob = await import(source.urls.mob);
export const boss = await import(source.urls.boss);
source.close();
export const outcomes = ['knockout', 'wounded_escape', 'clean_escape'];
