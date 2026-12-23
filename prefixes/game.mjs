import { fileURLToPath } from 'node:url';
import { pinned, shared, stub } from '../inventory/pinned.mjs';

const defs = ['packages/shared/src/constants/mobPrefixes.ts',
  'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'];
const ids = ['packages/shared/src/types/encounter.types.ts',
  'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'];
const exportsFor = ([path]) => 'export * from '+JSON.stringify(new URL('../game/'+path,import.meta.url).href)+';';
const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)),{
  shared,defs,ids,
  prefixes:['packages/game-engine/src/combat/mobPrefixes.ts',
    'e938b5682e4b9a084479aff91c9163c913254c979a53106c1d60aa6d66f4c4cd'],
  raid:['packages/game-engine/src/exploration/encounterRaidMob.ts',
    'f68fa6e514f950c189265cc2a289808f744a9350bdc7c912ee54dec01cae6012'],
  events:['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  roles:['apps/api/src/services/encounterSiteMobRoleService.ts',
    '981c10413627ddeb264f04c7c69c419733dab7d8c9f44c2d2dcc27978b20e498'],
},{'@pocketrealm/shared':stub([shared,defs,ids].map(exportsFor).join(''))});
export const {getAllMobPrefixes} = await import(source.urls.defs);
export const {rollMobPrefix, applyMobPrefix, generatePrefixSpells} = await import(source.urls.prefixes);
export const {buildEncounterRaidMob} = await import(source.urls.raid);
export const {applyMobEventModifiers} = await import(source.urls.events);
export const {applyEncounterRoleModifiers,resolveEncounterRoleActionTemplate} = await import(source.urls.roles);
source.close();

export const definitions = getAllMobPrefixes();
export const keys = [null,...definitions.map(x=>x.key)];

// Each trial calls the original selector exactly once. The stat and
// schedule builders must not take any further random values.
export function withPrefix(run) {
  const original = Math.random;
  let draw,used;
  try {
    Math.random = () => {
      if (used++) throw Error('Unexpected extra draw');
      return draw;
    };
    return run((mob,value) => {
      draw = value;
      used = 0;
      const key = rollMobPrefix();
      const result = applyMobPrefix(mob,key);
      if (used !== 1) throw Error('Expected one prefix draw');
      return result;
    });
  } finally {
    Math.random = original;
  }
}
