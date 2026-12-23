import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

const folder = 'packages/game-engine/src/exploration/';
const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)), {
  shared,
  engine: [folder+'probabilityModel.ts','98fbc716317381c17040ca28e2ca9261abec4b1103b682f3010003a4ef1adad1'],
  scaling: [folder+'zoneExitScaling.ts','23f376a2f33f9bf9bce32eebf775cf6f80f2e074cacf5fe4c69d75680deb4835'],
}, {'@pocketrealm/shared':'shared'});
export const engine = await import(source.urls.engine);
export const {getScaledZoneExitChance} = await import(source.urls.scaling);
export const constants = await import(source.urls.shared);
source.close();
