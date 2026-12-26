// Node 24. The original site services with the raid engine and the player
// preparation behind them. The database, the session store, the clock and the
// services of the settlement are stubs that record what they were asked for.
// The original event service turns the supplied world events into factors.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture as eventService} from './event-reference.mjs';
import {names, poolBits, reference as hunts} from './tactics-reference.mjs';
import {services} from './styles-gear.mjs';

const combat = 'packages/game-engine/src/combat/', api = 'apps/api/src/services/';
const files = {
  shared,
  manual:[api+'encounterSiteManualCombat.ts',
    '1e3da9175f0b1348639803e0b617a75b06ad8400e54321f732bc5fd49b75c182'],
  automatic:[api+'encounterSiteCombatService.ts',
    '4540203d8769ec6bcc4a3bdf0b792d9cabc362aed8c5f6a3aff1cfd2aa9163eb'],
  core:[api+'encounterSiteCombatCore.ts',
    'd12605d597e509e681385a2201fd556d391ad5920608c98ca63c4b9c52c5f7db'],
  progress:[api+'encounterSiteProgressService.ts',
    '32d5533b354e05420f23a737703dd8ec60d45dc384379e3278115f86871be99b'],
  roles:[api+'encounterSiteMobRoleService.ts',
    '981c10413627ddeb264f04c7c69c419733dab7d8c9f44c2d2dcc27978b20e498'],
  lockout:[api+'expeditionLockoutService.ts',
    '049900dba9e64db7d184e1895651ddbb773aacf37b33c1719fc21db58454c57c'],
  sites:[api+'combat/helpers.ts',
    'b77ebed743d55dd6ebb4ba87dce277d437f03ad3a75d9fd724551ba0a5feac5b'],
  routes:['apps/api/src/utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  preparation:[api+'combatOrchestrationService.ts',
    '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  potionService:[api+'potionService.ts',
    'f5016f623518401c07c6d10db759e86c70569b5aa88cf193f8fb60db93ce1a44'],
  raid:[combat+'raidRoundResolver.ts',
    '86cfa7dcc6cd145d0e88ea038186db1b8a5e5d0f7537dbc3dd511dff68170bf5'],
  outcome:[combat+'raidRoundResolver/outcomePhases.ts',
    '4eb84e0b04e705282490f14fbdd1d13149c6787d02d1f7a93d2a57d182bebc86'],
  player:[combat+'raidPlayerPhase.ts',
    'debcbdd56f783b2dd473d535b34e904df0a505059f56a7991f82b990ee65df4e'],
  mob:[combat+'raidMobPhase.ts',
    '55ae7cc8696ba72ae56c46da8add406a77865ab83dae2bb0aeb1e044a4ea8719'],
  helpers:[combat+'combatHelpers.ts',
    '8635830e897110f02d8affeb29e894fcd3c5c09f58c3fd947379d5b9a5e3798f'],
  threat:[combat+'threatSystem.ts',
    '19e02e441bf768a4e9e1b3c00373c468a4f03f254d1f73b363a4eac8218d9d3a'],
  actionResolver:[combat+'actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  damage:[combat+'damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  potions:[combat+'potionSelection.ts',
    'c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  prefixes:[combat+'mobPrefixes.ts',
    'e938b5682e4b9a084479aff91c9163c913254c979a53106c1d60aa6d66f4c4cd'],
  convert:['packages/game-engine/src/exploration/encounterRaidMob.ts',
    'f68fa6e514f950c189265cc2a289808f744a9350bdc7c912ee54dec01cae6012'],
  events:['packages/game-engine/src/events/applyEventModifiers.ts',
    '6eb8d0c0974c111d6836ff448a85c1a7b4e18498ad658e5e517e26b05b047c83'],
  hp:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  stamina:['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana:['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  actions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  moves:['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  prefixDefs:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  encounter:['packages/shared/src/types/encounter.types.ts',
    'fe326423c7c35076e9510123f67b031a15e9b1387df9d67bf6479ee459c75eef'],
  mobNames:['packages/shared/src/utils/mobUtils.ts',
    '0d00ac451855954db7f26f8ad27e0d6a704935057347b86fe89c77b79fe46875'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  families:['packages/database/prisma/seed-data/families.ts',
    '226e98d8342f623fa260d0a1d37978028f4dc69ea392e4a858fadbd85728d1fa'],
};

export const HOUR = 3_600_000, START = Date.UTC(2026,0,1);
export const roles = ['trash','elite','mini_boss'];
const conditions = [null,'resource_below','resource_above','has_buff','has_debuff','no_buff',
  'no_debuff','any_debuff','any_magic_dot'];
const pools = ['hp','stamina','mana'], skills = ['melee','ranged','magic'];
const reasons = {stamina:1, mana:2, stamina_and_mana:3, invalid_action:4};
export const kinds = {
  boss_physical_attack:0, boss_magic_attack:0, boss_enrage:1, boss_frenzy:2, boss_root:3, boss_smoke_bomb:4,
  boss_wither:5, boss_weaken:6, mini_boss_root:3, mini_boss_smoke_bomb:4, mini_boss_wither:5, mini_boss_weaken:6,
  mini_boss_execution_strike:12, mini_boss_arcane_spike:12, pinned:14,
};
for (const [name,code] of Object.entries({venom_strike:7, maul:8, crushing_blow:9, arcane_lance:10,
  draining_strike:11, backstab:13})) kinds['elite_'+name] = kinds['mini_boss_'+name] = code;

export async function reference(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  const {kit, mobs, prefixes, actions} = await hunts(game);
  const {state} = await import(services);
  const url = name => JSON.stringify(pathToFileURL(resolve(game,files[name][0])).href);
  const all = (...keys) => keys.map(key => 'export * from ' + url(key) + ';').join('\n');
  const world = stub(`
    import {AppError} from ${JSON.stringify(errors)};
    export const db = {}, Prisma = {};
    const own = ({where}) => db.site && where.id === db.site.id && where.playerId === 'player';
    export const prisma = {
      encounterSite:{
        findFirst:async query => own(query) ? structuredClone(db.site) : null,
        update:async ({data}) => { Object.assign(db.site,structuredClone(data)); },
        deleteMany:async query => { if (own(query)) db.site = null; },
      },
      player:{
        findUnique:async () => ({...db.player}),
        update:async ({data}) => { Object.assign(db.player,data); },
        updateMany:async ({data}) => { Object.assign(db.player,data); return {count:1}; },
      },
      guildExpeditionMember:{findFirst:async () => null},
      mobTemplate:{findMany:async ({where}) => db.mobs.filter(m => where.id.in.includes(m.id))},
      activityLog:{create:async ({data}) => { db.log = data; }},
      item:{
        findMany:async ({where}) => db.bag.filter(row => row.template.id === where.templateId && row.quantity),
        update:async ({where,data}) => { db.bag[where.id].quantity = data.quantity; },
        delete:async ({where}) => { db.bag[where.id].quantity = 0; },
      },
      async $transaction(run) {
        const before = structuredClone({site:db.site, turns:db.turns, bag:db.bag});
        try { return await run(prisma); } catch (error) { Object.assign(db,before); throw error; }
      },
    };
    export const redis = {
      get:async key => db.sessions.get(key) ?? null,
      set:async (key,data,mode,seconds) => { db.sessions.set(key,data); db.ttl = [mode,seconds]; },
      del:async key => { db.sessions.delete(key); },
      exists:async key => Number(db.sessions.has(key)),
    };
    export const spendPlayerTurnsTx = async (tx,id,n) => {
      if (db.turns < n) throw new AppError(400,'Insufficient turns','INSUFFICIENT_TURNS');
      db.turns -= n;
      db.asked.turns = n;
    };
    export const getHpState = async () => ({currentHp:db.hp, maxHp:db.endCap ?? db.cap, isRecovering:db.recovering});
    export const setHp = async (id,hp) => { db.hp = hp; };
    export const enterRecoveringState = async (id,cap) => { db.asked.recovery = cap; };
    // The original runs both checks side by side. Recovery is known first here.
    export const assertNotOverEncumbered = async () => {
      await new Promise(done => setImmediate(done));
      if (db.heavy) throw new AppError(400,'Over-encumbered','OVER_ENCUMBERED');
    };
    export const setAllResources = async (id,...pools) => { db.asked.pools = pools; };
    export const grantEncounterSiteChestRewardsTx = async (tx,ask) => {
      db.asked.chest = ask;
      return {overflow:[]};
    };
    export const getInventoryState = async () => ({availableSlots:20});
    export const degradeEquippedDurabilityByHits = async (id,...hits) => { db.asked.hits = hits; return []; };
    export const trackProgress = async (id,type,count,of) => { db.asked.quests.push([type,count,of?.prefix]); return []; };
    export const calculateFleeResult = ask => {
      db.asked.flee = ask;
      return {outcome:'escaped', remainingHp:1, goldLost:0, recoveryCost:null};
    };
    export const getActiveEventsForZone = async zone => { db.eventZone = zone; return []; };
    export const getActiveWorldWideEvents = async () => [];
    export const computeZoneModifiers = (zone,world,{mobFamilyId}) => db.modifiers(mobFamilyId);
    const chain = () => z;
    export const z = {object:chain, enum:chain, string:chain, uuid:chain, number:chain, int:chain, min:chain,
      max:chain, optional:chain, nullable:chain, default:chain, coerce:{number:chain}};
    const excluded = () => { throw Error('Unexpected site dependency'); };
    export {excluded as storePendingLoot, excluded as incrementStats, excluded as checkAchievements,
      excluded as emitAchievementNotifications, excluded as respawnToHomeTown, excluded as pickWeighted,
      excluded as degradeEquippedDurability, excluded as grantSkillXp};
  `);
  // Keep the resolver itself. Only its inputs, choices and results are copied.
  const engine = stub(`
    import * as raid from ${url('raid')};
    ${all('raid','convert','damage','threat','prefixes','events')}
    export {calculateFleeResult} from ${JSON.stringify(world)};
    import {db} from ${JSON.stringify(world)};
    export function resolveRaidRound(input,...rest) {
      const before = structuredClone(input), at = db.choices.length;
      const result = raid.resolveRaidRound(input,...rest);
      if (db.choices.length !== at+1) throw Error('Expected one choice');
      db.seen.push({before, choice:db.choices[at], result:structuredClone(result), cursor:db.cursor, rest});
      return result;
    }
  `);
  const chooser = stub(`
    import * as real from ${url('actionResolver')};
    import {db} from ${JSON.stringify(world)};
    export * from ${url('actionResolver')};
    export function resolveAction(...args) {
      const choice = real.resolveAction(...args);
      db.choices.push(choice);
      return choice;
    }
  `);
  const aliases = {
    '@pocketrealm/shared':stub(all('shared','encounter','prefixDefs','mobNames') +
      'export const CombatantStats = undefined, MobTemplate = undefined;'),
    '@pocketrealm/shared/constants/combatActionDefinitions':'actions',
    '@pocketrealm/shared/constants/bossTemplateDefinitions':'moves',
    '@pocketrealm/game-engine':engine, '../middleware/errorHandler':errors, '../middleware/errorHandler.js':errors,
    './combatOrchestrationService':'preparation', './potionService':'potionService', './equipmentService':services,
    './attributesService':services, './encounterSiteCombatCore':'core', './encounterSiteManualCombat':'manual',
    './encounterSiteProgressService':'progress', './encounterSiteMobRoleService':'roles', './combat/helpers':'sites',
    '../utils/routeHelpers':'routes', './raidRoundResolver/outcomePhases':'outcome', '../raidMobPhase':'mob',
    './raidPlayerPhase':'player', '../raidPlayerPhase':'player', '../potionSelection':'potions',
    './damageCalculator':'damage', '../damageCalculator':'damage', './combatHelpers':'helpers',
    '../combatHelpers':'helpers', './threatSystem':'threat', '../threatSystem':'threat', './actionResolver':chooser,
    './ids':'ids', './gameConstants':'shared', '../constants/gameConstants':'shared', '../constants/mobPrefixes':'prefixDefs',
    crypto:stub("export const randomUUID = () => { throw Error('Unexpected random name'); };"),
  };
  for (const name of ['@pocketrealm/database','zod','../redis','./turnBankService','./hpService','./resourceService',
    './chestService','./inventoryService','./durabilityService','./worldEventService','./pendingLootService',
    './progressService','../services/hpService.js','../services/inventoryService.js','../services/statsService.js',
    '../services/achievementService.js','../services/zoneDiscoveryService.js','../../services/durabilityService',
    '../../services/xpService','../../utils/routeHelpers.js','../../utils/pickWeighted.js']) aliases[name] = world;
  // The helpers read only the page limits of the route module.
  aliases['../../utils/routeHelpers.js'] = stub('export const paginationSchema = {};');

  const {urls, close} = pinned(game,files,aliases);
  const load = {};
  try {
    for (const key of ['automatic','manual','core','lockout','sites','encounter','hp','stamina','mana','items','families','shared']) {
      Object.assign(load,await import(urls[key]));
    }
  } finally {
    close();
  }
  const {db} = await import(world);
  const {AppError} = await import(errors);
  const members = load.getAllMobFamilyMembers(), clans = load.getAllMobFamilies();
  const family = mobs.map(m => clans.find(f => f.id === members.find(x => x.mobTemplateId === m.id).mobFamilyId));
  const kin = family.map(f => clans.indexOf(f)), {templates:happenings, names:called, under} = await eventService(game);
  assert.deepEqual(clans.map(f => f.name),clans.map((_,i) => called.family(i)));

  // Every event that can change the enemies of this creature's zone, first
  // those of the zone and then those everywhere, as [template, target].
  function events(mob) {
    const near = new Set(mobs.flatMap((m,i) => m.zoneId === mobs[mob].zoneId ? [kin[i]] : []));
    const possible = (scope,families) => happenings.flatMap((t,i) => t.scope !== scope || t.type === 'resource' ? []
      : t.targeting === 'zone' ? [[i,0]] : families.flatMap(k => !t.fixedTarget || t.fixedTarget === clans[k].name ? [[i,k]] : []));
    return [possible('zone',[...near]),possible('world',clans.map((_,i) => i))];
  }
  const kindOf = ([i]) => happenings[i].effectType;
  const groups = mobs.map((m,i) => m.zoneId + '/' + family[i].id);
  const drinks = names.map(name => load.getAllItemTemplates().find(t => t.name === name && t.itemType === 'consumable'));
  const ids = actions.map(a => a.id);
  db.mobs = mobs;

  function slotData([normal,kind,resource,threshold,then,effect],sortOrder) {
    const slot = {id:String(sortOrder), sortOrder, actionId:ids[normal]};
    if (kind) {
      const condition = {type:conditions[kind]};
      if (kind <= 2) Object.assign(condition,{resource:pools[resource], threshold});
      if (kind >= 3 && kind <= 6) condition.effectName = effect;
      Object.assign(slot,{condition, thenActionId:ids[then]});
    }
    assert.ok(slot.actionId && (!kind || slot.thenActionId));
    return slot;
  }
  // No active template means one Light Attack, as in the template service.
  const template = slots => (slots.length ? slots : [[0,0,0,0,50,'-']]).map(slotData);

  // Fixed clock and the native stream. Every call to Math.random is one draw.
  async function at(now, run) {
    const {Date:real} = globalThis, {random} = Math;
    globalThis.Date = class extends real {
      constructor(...args) { super(...(args.length ? args : [now])); }
      static now() { return now; }
    };
    Math.random = () => {
      db.cursor = (Math.imul(db.cursor,1664525)+1013904223) >>> 0;
      return db.cursor / 2**32;
    };
    try {
      return await run();
    } finally {
      globalThis.Date = real;
      Math.random = random;
    }
  }

  // Party is the first room in slot order, as [mob, prefix, role]. Later rooms
  // hold ordinary copies of its first enemy.
  function stage({gear, profile, levels, hp, stamina, mana, stock = Array(14).fill(0), party, later = 0,
    strategy = [], turns = 10_000, recovering = false, heavy = false, away = false, seed = 0, events:marks = []}) {
    const [vitality,strength,dexterity,intelligence,luck,evasion] = profile;
    const [melee,ranged,magic] = levels;
    const cap = load.calculateMaxHp({vitalityLevel:vitality, equipmentHealthBonus:gear.equipment.health});
    const maxStamina = load.calculateMaxStamina({meleeLevel:melee, rangedLevel:ranged, evasionLevel:1, equipmentStaminaBonus:0});
    const maxMana = load.calculateMaxMana({magicLevel:magic, equipmentManaBonus:0});
    hp ??= cap;
    stamina ??= maxStamina;
    mana ??= maxMana;
    assert.ok(hp >= 0 && hp <= cap && stamina >= 0 && stamina <= maxStamina && mana >= 0 && mana <= maxMana);
    const group = groups[party[0][0]], [code] = party[0];
    assert.ok(party.length <= 5 && party.every(([mob]) => groups[mob] === group), 'mixed families');
    const bag = stock.map((quantity,id) => ({id, template:drinks[id], quantity}));
    Object.assign(state,{weapon:gear.weapon, equipment:gear.equipment, unlocked:[], rows:bag,
      attributes:{vitality,strength,dexterity,intelligence,luck,evasion}, levels:{melee,ranged,magic}, pools:{
        stamina:{current:stamina, max:maxStamina, regenPerRound:load.calculateStaminaRegenPerRound(melee,ranged,1)},
        mana:{current:mana, max:maxMana, regenPerRound:load.calculateManaRegenPerRound(magic)},
      }});
    const slots = [...party.map(triple => [...triple,1]), ...Array.from({length:later},(_,i) => [code,0,0,i+2])]
      .map(([mob,prefix,role,room],slot) => ({slot, mobTemplateId:mobs[mob].id, prefix:prefixes[prefix],
        role:roles[role], room, status:'alive'}));
    const known = under(marks);
    Object.assign(db,{hp, cap, endCap:null, turns, recovering, heavy, bag, log:null, ttl:null, sessions:new Map(),
      modifiers:id => known.enemy(clans.findIndex(f => f.id === id)), eventZone:null,
      choices:[], seen:[], asked:{quests:[]}, cursor:seed,
      player:{currentZoneId:away ? 'elsewhere' : mobs[code].zoneId, activeEncounterSiteId:null, gold:0},
      site:{id:'site', playerId:'player', zoneId:mobs[code].zoneId, mobFamilyId:family[code].id, name:'Site',
        size:'large', discoveredAt:new Date(START), mobs:{mobs:slots}, currentRoom:1, totalRooms:1+later,
        roomStrategy:strategy.map((mode,i) => ({room:-i, mode, bonusEligible:mode === 'auto'})),
        zone:{name:'Zone'}, mobFamily:{name:family[code].name}}});
    return {cap, maxStamina, maxMana, hp, stamina, mana, slots};
  }

  const code = error => { assert.ok(error instanceof AppError,error.stack); return error.code; };
  // Only the refusal of a new fight.
  async function start(args, hours = 0) {
    stage(args);
    state.template = template([]);
    if (args.unknown) db.site.id = 'other';
    return at(START+hours*HOUR, () => load.startManualEncounterRoom('player','site','Player').then(() => 'OK',code));
  }

  // Whether another activity is refused and whether the mark survives.
  async function lock(args, {marked, gone, away}) {
    stage({...args, away});
    db.player.activeEncounterSiteId = marked ? 'site' : null;
    if (gone) db.site = null;
    const refused = await load.checkActivityLockout('player').then(() => false,error => code(error) === 'ENCOUNTER_SITE_LOCKED');
    return {refused, mark:db.player.activeEncounterSiteId !== null};
  }

  function round({before, choice, result, cursor}, order) {
    const [hero] = before.participants, [after] = result.participantResults;
    const {phases} = result.roundLog;
    const place = id => { const i = order.indexOf(id); assert.ok(i >= 0); return i+1; };
    const action = ids.indexOf(after.actionId), chosen = ids.indexOf(choice.action.id);
    const intended = ids.indexOf(choice.intendedActionId ?? choice.action.id);
    const rooted = hero.activeEffects.some(e => e.stat === 'rooted');
    const [drink] = after.potionsConsumed;
    assert.ok(after.potionsConsumed.length <= 1 && action >= 0 && chosen >= 0 && intended >= 0);
    let reason = choice.exhaustedReason ? reasons[choice.exhaustedReason] : 0;
    if (rooted) reason = 5;
    else if (choice.action.potionType && !drink) reason = choice.alternateAction ? 6 : 7;
    else assert.equal(action,chosen);
    assert.equal(after.wasExhausted,!rooted && reason > 0 && reason < 5);
    if (reason === 6) assert.equal(choice.alternateAction.id,after.actionId);
    const words = [intended, action, reason, drink ? names.indexOf(drink.name) : 14, after.healingDone,
      after.hpAfter, poolBits(after.staminaAfter), poolBits(after.manaAfter), cursor];

    const strikes = [];
    for (const entry of phases.playerAttacks) {
      if (entry.entryType === 'exhausted') {
        assert.deepEqual([entry.intendedActionId,entry.fallbackActionId,reasons[entry.reason]],
          [ids[intended],'defend',reason]);
        continue;
      }
      assert.equal(entry.actionId,after.actionId);
      const blow = (foe,jumped,{hit,crit,damageRoll,totalDamage}) =>
        [foe, jumped, Number(hit), Number(hit && crit), hit ? damageRoll : 0, hit ? totalDamage : 0];
      if (!entry.splashCascade) {
        strikes.push(blow(place(entry.targetMobId),0,entry));
        continue;
      }
      strikes.push(blow(place(entry.targetMobId),0,{hit:false}));
      const others = before.mobs.filter(m => m.id !== entry.targetMobId);
      for (const [i,jump] of entry.splashCascade.entries()) strikes.push(blow(place(others[i].id),1,jump));
      assert.equal(entry.hit,entry.splashCascade.some(jump => jump.hit));
    }
    assert.equal(strikes.reduce((sum,s) => sum+s[5],0),after.damageDealt);
    words.push(strikes.length,...strikes.flat());

    assert.equal(phases.mobActions.length,result.mobActionResults.length);
    words.push(phases.mobActions.length);
    for (const [i,{mobId,actionId,targets}] of phases.mobActions.entries()) {
      assert.ok(targets.length <= 1 && Object.hasOwn(kinds,actionId),actionId);
      const [target] = targets;
      words.push(place(mobId), kinds[actionId], target ? target.blocked ? 1 : target.dodged ? 2 : 3 : 0,
        target?.damageRoll ?? 0, target?.damageTaken ?? 0, result.mobActionResults[i].healingDone);
    }
    words.push(phases.effectTicks.length);
    for (const {targetType,targetId,effectName,damage,hpAfter} of phases.effectTicks) {
      words.push(targetType === 'mob' ? place(targetId) : 0, effectName, damage, hpAfter);
    }
    // The colour rule of the original effect pills.
    const harmful = e => Number(e.stat === 'potionSickness' || e.damagePerRound > 0 || e.stat === 'rooted' || e.modifier < 0);
    const marks = [...result.mobsAfter.flatMap(m => m.activeEffects.map(e => [place(m.id),e.name,e.roundsRemaining,harmful(e)])),
      ...after.activeEffectsAfter.map(e => [0,e.name,e.roundsRemaining,harmful(e)])];
    words.push(marks.length,...marks.flat());
    words.push(...order.map(id => result.mobsAfter.find(m => m.id === id)?.hp ?? 0));
    return words;
  }

  // Next is asked before every manual round for the template and the slot of
  // the target. Nothing ends the watching early.
  async function play({manual = true, templates = [[]], next = () => [0], limit = Infinity, hours = 0, end = hours,
    before, ...args}) {
    const start = stage(args);
    const {gear, profile, levels, party, seed = 0, stock = Array(14).fill(0), events:marks = []} = args;
    const {modifiers} = db;
    state.template = template(templates[0]);
    const first = structuredClone(db.site.mobs.mobs), choices = [], contributions = load.createEncounterSiteXpContributions();
    let outcome = 0, error = null, reply = null, counted = 0;
    const count = () => {
      for (const {before:{participants:[hero]}, result:{participantResults:[r], roundLog}} of db.seen.slice(counted)) {
        load.accumulateEncounterSiteXpContribution(contributions,r,hero.actionDefinitions,db.skill);
        load.accumulateEncounterSiteEffectTickXpContributions(contributions,roundLog.phases.effectTicks);
      }
      counted = db.seen.length;
    };
    db.skill = gear.weapon?.requiredSkill ?? 'melee';
    if (manual) {
      const opened = await at(START+hours*HOUR, () => load.startManualEncounterRoom('player','site','Player'));
      assert.deepEqual([opened.roundNumber,opened.playerHp],[0,start.hp]);
      // Nobody asks for events again, whatever happens to them.
      db.modifiers = () => { throw Error('Events belong to the start'); };
      while (!outcome && !error && db.seen.length < limit) {
        const n = db.seen.length, view = db.seen.at(-1);
        const [index,target] = next(n+1,view);
        choices.push([index,target]);
        state.template = template(templates[index]);
        // Leaving and coming back finds the same fight.
        const again = await at(START+hours*HOUR, () => load.startManualEncounterRoom('player','site','Player'));
        assert.deepEqual([again.roundNumber,again.roundLogs.length],[n,n]);
        before?.(db,n);
        const last = await at(START+(n ? end : hours)*HOUR, () => load.resolveManualEncounterRound('player','site',
          target === undefined ? {} : {targetMobSlot:target}).catch(e => { error = code(e); }));
        count();
        if (error) break;
        reply = last;
        assert.equal(last.roundNumber,n+1);
        if (last.outcome === 'ongoing') {
          const saved = JSON.parse(db.sessions.get('encounter-combat:player:site'));
          assert.deepEqual([saved.damageByScalingStat,saved.resourceCostByScalingStat],
            [contributions.damageByScalingStat,contributions.resourceCostByScalingStat]);
          assert.deepEqual(db.ttl,['EX',84*3600]);
        } else {
          const [{hpAfter}] = db.seen.at(-1).result.participantResults;
          const won = db.seen.at(-1).result.roomCleared;
          outcome = won ? hpAfter ? 1 : 3 : 2;
        }
      }
    } else {
      reply = await at(START+hours*HOUR, () => load.autoResolveEncounterRoom('player','site','Player').catch(e => { error = code(e); }));
      count();
      if (!error) outcome = db.seen.at(-1).result.roomCleared ? 1 : 2;
    }
    assert.ok(db.seen.every(s => s.rest[0] === undefined && s.rest[1] === 'pve_open_world'));
    assert.equal(db.eventZone,mobs[party[0][0]].zoneId);
    db.modifiers = modifiers;
    const order = db.seen[0].before.mobs.map(m => m.id), slotOf = id => load.parseEncounterMobSlot(id);
    const {mobXpByEncounterMobId:xp} = await load.loadRoomMobsAsRaidState(order.map(id => first[slotOf(id)]),
      mobs[party[0][0]].zoneId,family[party[0][0]].id,family[party[0][0]].name);
    const rows = db.seen.map(s => round(s,order));
    const consumed = Array(14).fill(0);
    for (const {result} of db.seen) for (const {name} of result.allPotionsConsumed) consumed[names.indexOf(name)]++;
    const {playerHitsLanded:hits, mobHitsLanded:wounds} = load.countEncounterSiteHits(db.seen.map(s => s.result.roundLog));
    const lineup = db.seen[0].before.mobs.map(m => [m.maxHp, xp[m.id], Number(m.stats.damageType === 'magic')]);
    const words = [outcome, rows.length, start.cap, start.maxStamina, start.maxMana,
      ...skills.map(k => contributions.damageByScalingStat[k]), ...skills.map(k => contributions.resourceCostByScalingStat[k]),
      ...consumed, hits, wounds, ...lineup.flat(), ...rows.flat()];
    const seat = target => target === undefined ? 0 : order.indexOf('encounter-mob-'+target)+1 || 9;
    const request = ['F', ...profile, ...levels, gear.mask, gear.main, ...gear.worn, start.hp, start.stamina, start.mana,
      ...stock, seed, Number(manual), order.length, ...order.flatMap(id => party[slotOf(id)]),
      marks.length, ...marks.flat(),
      templates.length, ...templates.flatMap(slots => [slots.length,...slots.flat()]),
      choices.length, ...choices.flatMap(([index,target]) => [index,seat(target)])].join('\t');
    return {request, reply:['OK',...words].join('\t'), outcome, error, choices, order, lineup, contributions, consumed,
      first, answer:reply, start, seen:db.seen, asked:db.asked, log:db.log, site:db.site, bag:db.bag, turns:db.turns,
      session:db.sessions.size, player:db.player, slotOf, hits:[hits,wounds], modifiers:modifiers(family[party[0][0]].id)};
  }
  return {play, start, lock, kit, mobs, groups, prefixes, actions, names, load, drinks, events, kindOf};
}
