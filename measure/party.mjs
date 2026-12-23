// The numerical helpers and action tables are the same objects used by
// the boss and template probes. Bind the raid modules to those pinned exports.
import { fileURLToPath } from 'node:url';
import { pinned, shared, stub } from '../inventory/pinned.mjs';
import './combat.mjs';

const path = 'packages/game-engine/src/combat/';
const names = ['packages/shared/src/utils/mobUtils.ts',
  '0d00ac451855954db7f26f8ad27e0d6a704935057347b86fe89c77b79fe46875'];
const url = name => JSON.stringify(new URL(name,import.meta.url).href);
const known = stub(`
  import { helpers,damage } from ${url('./combat.mjs')};
  import { threat } from ${url('../threat/game.mjs')};
  export { BOSS_ACTION_DEFINITIONS } from ${url('./combat.mjs')};
  export const {resolveParticipantActions,resolveSupportiveActions,resolvePlayerBuffActions,
    applyResourceCosts,getEffectiveStatValue} = helpers;
  export const {addDamageThreat,applyTaunt,getSingleTarget,tickTaunts} = threat;
  export const {rollDamage,isCriticalHit,resolveHitCheck,guaranteedHitResult,
    calculateAvoidScore,calculateFinalDamage,applyDefenceReduction} = damage;
`);
const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)),{
  shared,names,
  prefixes:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  selection:[path+'potionSelection.ts','c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  raid:[path+'raidRoundResolver.ts','86cfa7dcc6cd145d0e88ea038186db1b8a5e5d0f7537dbc3dd511dff68170bf5'],
  player:[path+'raidPlayerPhase.ts','debcbdd56f783b2dd473d535b34e904df0a505059f56a7991f82b990ee65df4e'],
  npc:[path+'raidMobPhase.ts','55ae7cc8696ba72ae56c46da8add406a77865ab83dae2bb0aeb1e044a4ea8719'],
  outcome:[path+'raidRoundResolver/outcomePhases.ts','4eb84e0b04e705282490f14fbdd1d13149c6787d02d1f7a93d2a57d182bebc86'],
},{
  '@pocketrealm/shared':stub('export * from '+url('../game/'+shared[0])+';export * from '+url('../game/'+names[0])+';'),
  '@pocketrealm/shared/constants/bossTemplateDefinitions':known, '../constants/mobPrefixes':'prefixes',
  './combatHelpers':known, '../combatHelpers':known, './damageCalculator':known, '../damageCalculator':known,
  './threatSystem':known, '../threatSystem':known, './raidPlayerPhase':'player', '../raidPlayerPhase':'player',
  './raidRoundResolver/outcomePhases':'outcome', '../raidMobPhase':'npc', '../potionSelection':'selection',
});
export const {resolveRaidRound} = await import(source.urls.raid);
export const {checkPhaseTransition} = await import(source.urls.player);
source.close();
