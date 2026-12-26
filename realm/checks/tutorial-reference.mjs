// Node 24. Observe the pinned guide: its texts, the step route, the browser
// hook and the special branch of startExploration, stopped before any combat.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {fileURLToPath} from 'node:url';
import {compileFunction} from 'node:vm';
import {database, errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {mobs, zones} from './land-reference.mjs';

const game = fileURLToPath(new URL('../../game/',import.meta.url));
const web = 'apps/web/src/', hooks = web+'app/game/hooks/', api = 'apps/api/src/';
const files = {
  shared,
  steps:['packages/shared/src/constants/tutorialConstants.ts',
    'c1fa85cf0b3d38c7898b6646cd63add9a76c2b649ea9ad62307478c86a5a60f9'],
  tiers:['packages/shared/src/utils/tierUtils.ts',
    '2a4cb8be2730ce1dbb992fcb353ef3bd44c123f7f2a9eaccaee85b4f440ff8c6'],
  encounter:['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  progress:[api+'services/zoneExplorationService.ts',
    '461154bd6c594c72c052b32a6696952edb5bd993ddbb04c41041f43657816972'],
  start:[api+'services/exploration/startRouteService.ts',
    'c6436ee644589f0fc9eb6b5f37e984d08a2b13625bf05153af12187cf7200765'],
  ambush:[api+'services/explorationOutcome/ambush.ts',
    '2d4cc429d6d94930240a7bb042130d0d500d98be8d8c8670434734c012cd1d00'],
  texts:[web+'lib/tutorial.ts','6d94ad0584e35b48a058c9d3d6b482ba258807e5ae3897333670d0324d0c83f0'],
  hook:[hooks+'useTutorialProgression.ts',
    '3b9291e12e9e0cdae5771e88cae2486df1c15a9eb38d06e207d02067a6c92818'],
};
const excerpts = {
  route:[api+'routes/player.ts','0813a39574a58cdeaee031d4691b1059dff8ae92b229900334835b305a2a0887'],
  travel:[api+'services/zoneRoutesService.ts',
    '4c90675d010c408836f0ce16d66592079cfff798f5e05d0f5e48a2f751335369'],
  explored:[hooks+'useExplorationActions.ts',
    '8ca41759f74f0f5c2212af7b8da87d50779ceabed26364624e927a77eb92a97c'],
  cleared:[web+'app/game/screens/CombatScreen.tsx',
    '9afeb136f380f3085f778d7ec3423bb9f2cb4657e7e81711ee1de8ed35ffbb63'],
  gathered:[hooks+'useGatheringActions.ts',
    '27605cc5552152e3cafc7d2701e31ccf210055ba41a8f89c07cdd7699e137396'],
  arrived:[hooks+'useTravelActions.ts',
    'a52cbec6c63b27b7fff5224ddcff9758ec3184593c951a669275ae01f60a8ecf'],
  crafted:[hooks+'useCraftingActions.ts',
    '8595fbd9143cdba9153142109403cb92aa45d93cfc9b11a9b0b68a7ac38d3824'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify({files,excerpts})).digest('hex');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const text = Object.fromEntries(Object.entries(excerpts).map(([name,[path,digest]]) => {
  const bytes = execFileSync('git',['-C',game,'show',revision+':'+path]);
  assert.equal(hash(bytes),digest,path);
  return [name,bytes.toString()];
}));

// Every value below is supplied by explore(). Modified enemies, a guild tax
// and a Champion would show if the guided branch used any of them.
const local = stub(`
  import {AppError} from '${errors}';
  export const world = {};
  const fail = (code,when) => { if (when) throw new AppError(400,code,code); };
  export const startSchema = {parse:body => body}, routeJson = body => body;
  export function assertCanAct() {
    fail('IS_RECOVERING',world.recovering);
    return {currentHp:world.hp,maxHp:125};
  }
  export const assertInZone = (id,zone) => fail('WRONG_ZONE',world.here !== zone);
  export function spendPlayerTurnsTx(tx,id,turns) {
    fail('INSUFFICIENT_TURNS',world.bank < turns);
    world.paid.push(turns);
  }
  export const refundPlayerTurns = (id,turns) => { world.refund += turns; };
  export const applyGuildTaxTx = (tx,id,turns) => ({postTaxAmount:Math.floor(turns*0.9)});
  export const getHasActivePremiumEntitlement = () => true;
  export const getPlayerProgressionState = () => ({attributes:{luck:0,evasion:0}});
  export const preparePlayerForCombat = () => ({resources:{stamina:103,mana:53},potionPool:[]});
  export const getCombatBuffsWithUses = () => ({buffs:{},uses:{damage:0,defence:0,durability:0}});
  export const getCachedMobTemplatesByZone = zone => world.mobs.filter(m => m.zoneId === zone);
  export const computeZoneModifiers = () => ({mobDamageMultiplier:3,mobHpMultiplier:3});
  export const computeSpawnRateModifiers = () => ({global:3,byFamily:new Map()});
  export const processExplorationOutcomes = (...args) => world.resolve(...args);
  export const persistExplorationResults = row => {
    world.stored = row;
    return {combatLogIds:[],encounterSites:[],resourceDiscoveries:[],logId:'log'};
  };
  export const trackAchievements = (id,counters) => { world.counters = counters; };
  export const trackProgress = (id,key,count) => { world.quest = [key,count]; return []; };
  export function applyEncounterRoleModifiers(mob,role) { throw {mob,role}; }
  export const toMobTemplate = mob => mob, logger = {};
  const none = async () => [], nothing = async () => {};
  export {none as getCachedResourceNodesByZone, none as getCachedZoneMobFamilies,
    none as getUndiscoveredNeighborZones, none as getActiveEventsForZone, none as getActiveWorldWideEvents,
    nothing as checkActivityLockout, nothing as getEquipmentStats, nothing as getMainHandAttackSkill,
    nothing as checkAndSpawnEvents, nothing as getIo, nothing as deductConsumedPotions,
    nothing as setAllResources, nothing as buildStateUpdates, nothing as mergeLootIntoStateUpdates,
    nothing as taxInfoFromResult};
  const excluded = () => { throw Error('Unexpected guided exploration dependency'); };
  export {excluded as toGatheringSkillType, excluded as discoverZone, excluded as getSkillLevel,
    excluded as broadcastZoneDiscoveryActivity, excluded as buildTrackableMobFamiliesByZone,
    excluded as applyCombatBuffs, excluded as buildCombatBuffBadges, excluded as consumeBuffChargesPerMob,
    excluded as broadcastRareLootActivity, excluded as buildCombatLogResult,
    excluded as buildPlayerTemplateCombatant, excluded as processCombatVictoryRewards,
    excluded as mapTemplateCombatLog, excluded as degradeEquippedDurability,
    excluded as resolveExplorationDurabilityMultiplier, excluded as enrichLootWithNames,
    excluded as setHp, excluded as enterRecoveringState, excluded as persistMobHp,
    excluded as applyTrackedFamilyWeightBias, excluded as respawnToHomeTown, excluded as filterEventModifiers,
    excluded as buildPveCombatOptions, excluded as calculateFleeWithGold, excluded as serializeXpGrant,
    excluded as pickWeighted, excluded as formatEncounterMobDisplayName, excluded as buildPlayerCombatStats,
    excluded as mobToTemplateCombatant, excluded as runTemplateCombat};
`);
const browser = stub(`
  export const server = {}, updateTutorialStep = step => server.update(step);
  export const useCallback = run => run, useEffect = () => {}, trackEvent = () => {};
  export const activateTemplate = () => {}, claimStarterWeapon = () => {};
`);
const url = name => JSON.stringify(new URL('../../game/'+files[name][0],import.meta.url).href);
const library = name => JSON.stringify(new URL('../../'+name+'/game.mjs',import.meta.url).href);
const aliases = {
  '@pocketrealm/database':database, '../constants/gameConstants':'shared',
  '@pocketrealm/shared':stub(['shared','steps','tiers','encounter'].map(name => 'export * from '+url(name)+';').join('')+
    'export {formatEncounterMobDisplayName} from '+JSON.stringify(local)+';'),
  '@pocketrealm/game-engine':stub(`
    import {engine} from ${library('exploration')};
    export const {simulateExploration,validateExplorationTurns} = engine;
    export {getScaledZoneExitChance} from ${library('exploration')};
    export {filterAndWeightMobsByTier,selectTierWithBleedthrough} from ${library('spawns')};
    export {applyMobPrefix,applyMobEventModifiers,rollMobPrefix} from ${library('prefixes')};
    import {promotion} from ${library('roles')};
    export const {rollNormalExplorationMobRole} = promotion;
    export {buildPlayerCombatStats,mobToTemplateCombatant,runTemplateCombat} from ${JSON.stringify(local)};`),
  '../../middleware/errorHandler':errors, './helpers':local, '../exploration/helpers':local,
  '../../utils/routeHelpers.js':local, '../../utils/routeServiceResponse':local,
  '../../socket':local, '../../logger':local, '../combatLogMapper':local,
  '@/lib/tutorial':'texts', '@/lib/api':browser, '@/lib/analytics':browser, react:browser,
};
for (const name of ['turnBank','guildTax','progress','resource','resourceProspecting','combatOrchestration',
  'equipment','attributes','zoneDiscovery','worldEvent','eventScheduler','chatActivity','potion','buff',
  'combatStats','expeditionLockout','staticDataCache','explorationTracking','explorationOutcome',
  'explorationPersistence','durability','loot','hp','persistedMob','encounterSiteMobRole']) {
  aliases['../../services/'+name+'Service'] = aliases['../'+name+'Service'] = local;
}
aliases['../../services/stateUpdateHelpers'] = aliases['../../services/premiumEntitlement'] = local;
aliases['../../services/zoneExplorationService'] = 'progress';

const source = pinned(game,files,aliases);
const {prisma} = await import(database);
const {AppError} = await import(errors);
const {world} = await import(local);
const {server} = await import(browser);
const steps = await import(source.urls.steps);
const {TUTORIAL_STEPS,isTutorialActive} = await import(source.urls.texts);
const {useTutorialProgression} = await import(source.urls.hook);
const {startExploration} = await import(source.urls.start);
const {processAmbushOutcome} = await import(source.urls.ambush);
const {getHighestUnlockedTier} = await import(source.urls.tiers);
const {calculateExplorationPercent} = await import(source.urls.progress);
source.close();
const {TUTORIAL_SKIPPED,TUTORIAL_COMPLETED} = steps;
assert.deepEqual([TUTORIAL_SKIPPED,TUTORIAL_COMPLETED],[-1,13]);

// The native wire has no negative numbers. A skip is 14.
export const original = step => step === 14 ? TUTORIAL_SKIPPED : step;
const wire = step => step === TUTORIAL_SKIPPED ? 14 : step;

export function lesson(step) {
  assert.equal(isTutorialActive(original(step)),step in TUTORIAL_STEPS);
  const row = TUTORIAL_STEPS[original(step)];
  return row ? [row.banner,row.dialog?.title,row.dialog?.body,row.pulseTab,row.navigateTo].map(s => s ?? '') : null;
}

function section(name,start,end) {
  const i = text[name].indexOf(start), j = text[name].indexOf(end,i);
  assert.ok(i >= 0 && j > i,start);
  return text[name].slice(i,j);
}
const number = (low,high) => ({int:() => number(low,high), min:n => number(n,high), max:n => number(low,n),
  parse:n => { if (!Number.isInteger(n) || n < low || n > high) throw new AppError(400,'Range','VALIDATION_ERROR'); }});
let change;
const player = {}, awards = [];
const routes = {patch(path,run) { assert.equal(path,'/tutorial'); change = run; }};
const scope = {TUTORIAL_SKIPPED,TUTORIAL_COMPLETED,AppError,playerRouter:routes,asyncHandler:run => run,
  z:{number:() => number(-Infinity,Infinity),
    object:shape => ({parse(body) { for (const key in shape) shape[key].parse(body[key]); return body; }})},
  prisma:{player:{findUnique:() => ({...player}),update:({data}) => Object.assign(player,data)}},
  trackAchievements:(id,counters) => awards.push(counters)};
compileFunction('"use strict";'+stripTypeScriptTypes(section('route','const tutorialSchema =','const starterWeaponSchema =')),
  Object.keys(scope))(...Object.values(scope));

// One request in wire numbers against the unchanged route handler.
export async function submit(step,requested) {
  player.tutorialStep = original(step);
  awards.length = 0;
  let reply;
  try {
    await change({player:{playerId:'P'},body:{step:original(requested)}},{json:body => { reply = body; }});
  } catch (error) {
    if (!(error instanceof AppError)) throw error;
    assert.equal(player.tutorialStep,original(step));
    assert.equal(awards.length,0);
    return {code:error.code};
  }
  assert.equal(reply.tutorialStep,player.tutorialStep);
  assert.deepEqual(awards,requested === 13 ? [{tutorialCompleted:1}] : []);
  return {code:null,step:wire(reply.tutorialStep)};
}

// Each action file names the steps that it reports, in this order.
const calls = [[],...['explored','cleared','gathered','arrived','crafted'].map(name =>
  Array.from(text[name].matchAll(/advanceTutorial(?:\?\.)?\((TUTORIAL_STEP_\w+)\)/g),m => steps[m[1]]))];
assert.deepEqual(calls,[[],[6],[7],[8],[9],[10,11]]);
assert.match(text.cleared,/if \(combatOutcome === 'cleared'\) \{\s+advanceTutorial/);
assert.match(text.arrived,/arrivedInTown = data\.zone\.zoneType === 'town';\s+if \(arrivedInTown\) arrivedInTownRef\.current = true;/);
// A knockout on the way reports the town of the respawn as its zone.
assert.match(text.travel,/zone: \{ id: ambushAbort\.respawn\.townId, name: ambushAbort\.respawn\.townName, zoneType: 'town' \}/);
export const deeds = calls.length;

// The hook keeps its step for the whole action, so two calls move one step.
export async function perform(step,deed) {
  let stored = step;
  server.update = async requested => {
    const {code,step:next} = await submit(stored,wire(requested));
    if (code) return {error:code};
    stored = next;
    return {data:{tutorialStep:original(next)}};
  };
  const {advanceTutorial} = useTutorialProgression({tutorialStep:original(step),setTutorialStep() {}});
  for (const from of calls[deed]) await advanceTutorial(from);
  return stored;
}

const order = zones.map(z => z.id);
export const wild = order.map((id,i) => i).filter(i => zones[i].zoneType === 'wild');
export const first = zone => mobs.findIndex(m => m.zoneId === order[zone]);
export const highest = (zone,progress) => getHighestUnlockedTier(
  calculateExplorationPercent(progress,zones[zone].turnsToExplore),zones[zone].explorationTiers ?? null);

export async function explore({step,zone = 1,turns = 100,tier = 1,progress = 0,won = true,bank = 1e5,
  hp = 125,recovering = false,here = zone}) {
  const id = order[zone] ?? 'missing';
  let draws = 0, gained = 0, walk;
  Object.assign(world,{hp,recovering,bank,mobs,here:order[here],paid:[],refund:0,
    async resolve(ctx,outcomes) {
      const special = ctx.isTutorialExplore, used = draws;
      let enemy = null;
      if (special) {
        assert.equal(outcomes.length,1);
        const args = {ctx,outcome:outcomes[0],buffUsesLeft:ctx.buffUsesLeft,potionPool:[]};
        await assert.rejects(processAmbushOutcome(args),stop => { enemy = stop; return 'role' in stop; });
        assert.equal(draws,used);
      }
      walk = {special,outcomes,enemy,draws};
      const aborted = special && !won;
      return {events:[],pendingCacheLoot:[],hiddenCaches:[],allPotionsConsumed:[],ambushPendingLootSessionIds:[],
        allQuestProgress:[],aborted,abortedAtTurn:aborted ? outcomes[0].turnOccurred : null};
    }});
  Object.assign(prisma,{
    $transaction:run => run(prisma), player:{findUnique:() => ({tutorialStep:original(step)})},
    zone:{findUnique:({where}) => zones.find(z => z.id === where.id) ?? null},
    playerZoneExploration:{findUnique:() => ({turnsExplored:progress+gained}),
      upsert:({update}) => { gained += update.turnsExplored.increment; }},
  });
  const random = Math.random;
  Math.random = () => { draws++; return 0.999999; };
  try {
    await startExploration({player:{playerId:'P',username:'P'},body:{zoneId:id,turns,tier,
      trackingFamilyId:null,prospectingResourceNodeId:null}});
  } catch (error) {
    if (!(error instanceof AppError)) throw error;
    assert.deepEqual([world.paid,world.refund,gained,walk],[[],0,0,undefined]);
    return {code:error.code};
  } finally {
    Math.random = random;
  }
  assert.equal(world.paid.length,1);
  const [paid] = world.paid, {special,outcomes,enemy} = walk;
  if (!special) return {code:null,special,paid,draws};
  const {mob,role} = enemy, base = mobs.find(m => m.id === mob.id);
  assert.deepEqual([outcomes[0].type,mob.mobPrefix,role,mob.hp,draws],['ambush',null,'trash',base.hp,0]);
  const used = paid-world.refund;
  assert.deepEqual([world.stored.turnsToSpend,world.stored.refundAmount],[paid,world.refund]);
  assert.deepEqual([world.counters,world.quest],[{totalTurnsSpent:used},['exploration_turns',used]]);
  assert.equal(gained,tier === highest(zone,progress) ? Math.min(used,zones[zone].turnsToExplore-progress) : 0);
  return {code:null,special,paid,at:outcomes[0].turnOccurred,mob:mobs.indexOf(base),used,gained};
}
