// Node 24. The pinned Arena services, fighters and engine in isolation. The
// database, clock, random source, turn bank and equipment totals are supplied.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {poolBits, reference as rotations} from './tactics-reference.mjs';

const engine = 'packages/game-engine/src/', constants = 'packages/shared/src/constants/', api = 'apps/api/src/';
const files = {
  shared,
  player:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  prefixDefs:[constants+'mobPrefixes.ts', 'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  actions:[constants+'combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  trees:[constants+'talentTreeDefinitions.ts', '6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
  math:[engine+'utils/math.ts', '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  hpCalculator:[engine+'hp/hpCalculator.ts', '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  flee:[engine+'hp/fleeMechanics.ts', 'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
  stamina:[engine+'resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana:[engine+'resources/manaCalculator.ts', 'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  resolver:[engine+'combat/actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  conditions:[engine+'combat/conditionEvaluator.ts',
    'b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
  damage:[engine+'combat/damageCalculator.ts', 'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  effects:[engine+'combat/templateEffects.ts', '7eaf846d9ba946aad2d4b4f0bcaa22388e392eb5cc018886d85ce29248842ee7'],
  types:[engine+'combat/templateCombatTypes.ts',
    '50c3c1198454383201cc6393df3f3fecffbe175ede5819c985e65b0fb7081fd7'],
  combat:[engine+'combat/templateCombatEngine.ts',
    'bdae6d8f986f708ef7101d77851ba014dce910294bc805799a6b3f5be89e6a3a'],
  templateActions:[engine+'combat/templateActions.ts',
    'c451547aa2dd32b3de039529705f42d4f064b8a1d2540cf344fc71a311e47490'],
  dispatch:[engine+'combat/templateActions/dispatch.ts',
    'a3bf0946acb4006fcda1482bde28ab62a65dd0665164e9e39c7152dd1ce3c653'],
  offensive:[engine+'combat/templateActions/offensive.ts',
    '283902710d9ec3ab99bb3a7198d09b7a40d1eb68b9b2c2da17f669eeb4ac5b6f'],
  potions:[engine+'combat/templateActions/potions.ts',
    'bd48069e34bd071a21195c10d22958b9e0d0b6abce728b1de2843ba06c23dc07'],
  supportive:[engine+'combat/templateActions/supportive.ts',
    'a48697876f71e13d5b9c8d78558671b89ca8c748f85121a55067f876964a8b26'],
  common:[engine+'combat/templateActions/shared.ts',
    '9aa786996275cbc8f760308aaf0503aa41b0a714e5bc98fed2957de2a2029cec'],
  selection:[engine+'combat/potionSelection.ts',
    'c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  challenge:[api+'services/pvp/challenge.ts', '2d51c8c87c864836bdb5ba2ac20e8d01d9f3eef3440edaa4afb21822d56799c0'],
  ratings:[api+'services/pvp/ratings.ts', '872050711a0802f97e74a674ab94ff7e5ea8dc10d46d0ae85462712b4fb5a60b'],
  scouting:[api+'services/pvp/scouting.ts', '7cf687001aaa834f1f16849865c6847f69086df641e3654219e493cfa4c9a9bc'],
  history:[api+'services/pvp/history.ts', 'eee97c0f936652915f8e5efbf6e55bffe618211cd3624467ff7e08f0c64aef2b'],
  notifications:[api+'services/pvp/notifications.ts',
    '406782571b40d3d4a89b77cc34861d8b96e395d3eec0401517e54a3eb11f9c2e'],
  role:[api+'services/pvp/playerRole.ts', '2b908f848b6fed543ccc080fa81ebfe876e184e90968b77af03808ed91e82d08'],
  elo:[api+'services/eloService.ts', 'f6fbbabdf39197b1137a55f6c2d42b34eb228bcde8409f015faa2aca57597418'],
  builder:[api+'services/pvpCombatantBuilder.ts',
    '3afefc4f545db8d34b4964a05d83cd1a61edc53b07200543d8c8bc6f9240a2aa'],
  spar:[api+'services/sparService.ts', 'dfa46ba09e38153898443dee05f6af135cea0e5737dcf0a52215f24eaae12b21'],
  mapper:[api+'services/combatLogMapper.ts', '8f4f5b0e04d956d2a79739e54a4ad7dbfdc04447a3b3e5072939ba6cbb2f8145'],
  orchestration:[api+'services/combatOrchestrationService.ts',
    '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  levels:[api+'services/combatStatsService.ts',
    '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
  durability:[api+'services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
  hp:[api+'services/hpService.ts', '0513b3f0226005bf61a483c06ff5e70466e30ef206dd6088a82b36415b158dba'],
  pools:[api+'services/resourceService.ts', '7f7d06baf772af2b8023ba190b62fcc7b6a0cfc17093c68ae79ef88678d784a9'],
  attributes:[api+'services/attributesService.ts',
    '914b492c34371eda75287f5e537d554327a2301a792d3c40cb02166b079943e7'],
  helpers:[api+'utils/routeHelpers.ts', '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  statistics:[api+'services/statsService.ts', 'b902164d8b27fe6cae088e82e5216c7bc88c9019ca6708c7ccc15ba70183bd83'],
  lockout:[api+'services/expeditionLockoutService.ts',
    '049900dba9e64db7d184e1895651ddbb773aacf37b33c1719fc21db58454c57c'],
  upsert:[api+'utils/safeUpsert.ts', '15c7b06a1f0e562aaa326a326f2c054a97b17dd8723b1c5757a5dc85fe1bac96'],
};
const schema = ['packages/database/prisma/schema.prisma',
  'aec080f26a3761471e8ba7dd9cc4d651c109236c935410bf7e59c33bda5345f5'];
export const source_sha256 = createHash('sha256').update(JSON.stringify({files,schema})).digest('hex');

export const resources = ['hp','stamina','mana'];
export const conditions = [null,'resource_below','resource_above','has_buff','has_debuff','no_buff',
  'no_debuff','any_debuff','any_magic_dot'];
const skills = ['melee','ranged','magic'];

// Every function outside the pinned files. One that a scenario does not
// supply throws, so an overlooked dependency cannot pass silently.
const supplied = ['getEquipmentStats','invalidateEquipmentCache','getActiveTemplate','getSkillPoints',
  'deriveUnlockedActions','spendPlayerTurnsTx','isBlocked','sendSystemMail','checkAchievements',
  'emitAchievementNotifications','applyGuildTaxTx','getPlayerTaxRateTx','calculateInflatedCost',
  'calculateEffectiveTurns','assertNotOverEncumbered','respawnToHomeTown','rollAndGrantLootWithCapacity',
  'grantSkillXp','addGuildXp','getPlayerGuildId','trackProgress','getPlayerGuildModifiers',
  'buildPotionPool','templateHasPotionActions'];
const host = stub(`export const host = {};
  ${supplied.map(name => `export const ${name} = async (...args) => host.${name}(...args);`).join('\n')}
  const any = new Proxy(() => any, {get:() => any, apply:() => any});
  export const z = any, skillPointAllocationsSchema = any;
  export const resolveAchievementTitleDisplay = () => ({});
  export const logger = {warn({err}) { throw err; }};`);
const database = stub('export const prisma = {}, Prisma = {}; // The Arena\'s own client.');

async function load(root) {
  const url = name => JSON.stringify(pathToFileURL(resolve(root,files[name][0])).href);
  const every = (...names) => stub(names.map(name => `export * from ${url(name)};`).join('') +
    'export const CombatantStats = undefined, MobTemplate = undefined;');
  // Keep the engine's own result. The services store rounded pools.
  const engineStub = stub(['hpCalculator','flee','stamina','mana','damage','combat']
    .map(name => `export * from ${url(name)};`).join('') + `
    import {runTemplateCombat as fight} from ${url('combat')};
    export const fights = [];
    export function runTemplateCombat(...args) {
      const result = fight(...args);
      fights.push(result);
      return result;
    }`);
  const aliases = {
    '@pocketrealm/database':database, 'zod':host, './gameConstants':'shared',
    '@pocketrealm/shared':every('shared','player','prefixDefs'),
    '@pocketrealm/shared/constants/combatActionDefinitions':'actions',
    '@pocketrealm/shared/constants/talentTreeDefinitions':'trees',
    '@pocketrealm/shared/utils/titleDisplay':host, '../utils/jsonColumnSchemas':host, '../logger':host,
    '@pocketrealm/game-engine':engineStub,
    '../utils/math':'math', './actionResolver':'resolver', './conditionEvaluator':'conditions',
    './templateCombatEngine':'combat', './templateActions':'templateActions', '../potionSelection':'selection',
    './templateActions/shared':'common', './shared':'common',
    '../../utils/safeUpsert':'upsert', './ratings':'ratings', './playerRole':'role',
  };
  for (const up of ['../middleware/','../../middleware/']) {
    aliases[up+'errorHandler'] = aliases[up+'errorHandler.js'] = errors;
  }
  for (const [path,name] of [['damageCalculator','damage'],['templateCombatTypes','types'],['templateEffects','effects']]) {
    aliases['./'+path] = aliases['../'+path] = name;
  }
  for (const name of ['dispatch','offensive','supportive','potions']) {
    aliases['./templateActions/'+name] = aliases['./'+name] = name;
  }
  for (const up of ['./','../','../services/']) {
    for (const [path,name] of [['hpService','hp'],['resourceService','pools'],['attributesService','attributes'],
      ['eloService','elo'],['combatLogMapper','mapper'],['durabilityService','durability'],
      ['pvpCombatantBuilder','builder'],['combatOrchestrationService','orchestration'],
      ['combatStatsService','levels'],['statsService','statistics']]) {
      aliases[up+path] = aliases[up+path+'.js'] = name;
    }
    for (const path of ['equipmentService','combatTemplateService','skillPointService','turnBankService',
      'blockService','friendMailService','achievementService','guildTaxService','inventoryService',
      'zoneDiscoveryService','lootService','xpService','guildService','progressService',
      'guildUpgradeService','potionService']) aliases[up+path] = aliases[up+path+'.js'] = host;
  }
  for (const up of ['../','../../']) aliases[up+'utils/routeHelpers.js'] = 'helpers';

  const {urls, close} = pinned(root, files, aliases);
  try {
    const modules = {};
    for (const key of ['shared','actions','trees','hpCalculator','stamina','mana','elo','ratings','scouting',
      'history','notifications','spar','challenge','helpers','flee','durability','lockout']) {
      Object.assign(modules,await import(urls[key]));
    }
    const {fights} = await import(engineStub);
    return {...modules,fights};
  } finally {
    close();
  }
}

// The fields of every table with their defaults. Writing an unknown one fails,
// as the original client refuses it.
function tables(root) {
  const bytes = execFileSync('git',['-C',root,'show',revision+':'+schema[0]]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),schema[1]);
  const models = {};
  for (const [,name,body] of bytes.toString().matchAll(/^model (\w+) \{\r?\n([\s\S]*?)^\}/gm)) {
    models[name[0].toLowerCase()+name.slice(1)] = new Map(body.split('\n').flatMap(line => {
      const field = line.trim().match(/^(\w+)\s/)?.[1];
      return field ? [[field,line.match(/@default\((\d+|true|false)\)/)?.[1]]] : [];
    }));
  }
  return models;
}

// A small client with just the operators that the pinned files use. Each call
// below replaces the global Date, so dates are recognised by the real one.
const RealDate = Date;
function client(models,time,ids) {
  const state = {};
  const flat = where => Object.assign({},...Object.entries(where).map(([key,value]) =>
    key.includes('_') ? value : {[key]:value}));
  function matches(row,where) {
    return Object.entries(flat(where)).every(([key,want]) => {
      if (key === 'OR') return want.some(w => matches(row,w));
      const have = row[key];
      if (want === null || typeof want !== 'object') return have === want;
      assert.ok(!(want instanceof RealDate),key);
      if (have !== null && typeof have === 'object' && !(have instanceof RealDate)) return matches(have,want);
      return Object.entries(want).every(([op,x]) => {
        if (op === 'gte') return have >= x;
        if (op === 'lte') return have <= x;
        if (op === 'gt') return have > x;
        if (op === 'not') return have !== x;
        assert.equal(op,'in');
        return x.includes(have);
      });
    });
  }
  function table(model,rows = [],link = () => ({})) {
    const fields = models[model];
    assert.ok(fields,model);
    const defaults = {};
    for (const [key,value] of fields) if (value !== undefined) defaults[key] = JSON.parse(value);
    state[model] = rows.map(row => ({...defaults,...row}));
    const known = object => {
      for (const key of Object.keys(object)) {
        if (!fields.has(key)) throw Error('Unknown argument '+model+'.'+key);
      }
      return object;
    };
    const read = row => row && {...row,...link(row)};
    const find = where => {
      known(Object.fromEntries(Object.entries(flat(where)).filter(([key]) => key !== 'OR')));
      return state[model].filter(row => matches(read(row),where));
    };
    function put(row,data) {
      for (const [key,value] of Object.entries(known(data))) {
        if (value === undefined) continue;
        if (value !== null && typeof value === 'object' && Object.hasOwn(value,'increment')) row[key] += value.increment;
        else row[key] = value;
      }
      return read(row);
    }
    function create({data}) {
      const row = {...defaults};
      if (fields.has('id')) row.id = ids.next++;
      if (fields.has('createdAt')) row.createdAt = new Date(time.now);
      state[model].push(row);
      return put(row,data);
    }
    function findMany({where = {},orderBy,skip = 0,take} = {}) {
      const found = find(where).map(read);
      if (orderBy) {
        const [[key,direction]] = Object.entries(known(orderBy));
        assert.equal(direction,'desc');
        found.sort((a,b) => b[key]-a[key]);
      }
      return found.slice(skip,take === undefined ? undefined : skip+take);
    }
    const only = where => {
      const found = find(where);
      assert.ok(found.length <= 1);
      return found[0];
    };
    return {
      create, findMany, findFirst:args => findMany(args)[0] ?? null,
      findUnique:({where}) => read(only(where)) ?? null,
      findUniqueOrThrow({where}) { const row = only(where); assert.ok(row); return read(row); },
      count:({where}) => find(where).length,
      update({where,data}) { const row = only(where); assert.ok(row); return put(row,data); },
      updateMany({where,data}) { for (const row of find(where)) put(row,data); },
      upsert({where,create:data,update}) {
        known(data);
        const row = only(where);
        return row ? put(row,update) : create({data});
      },
    };
  }
  const copy = () => Object.fromEntries(Object.entries(state).map(([k,rows]) => [k,rows.map(r => ({...r}))]));
  return {state,table,copy};
}

export async function reference(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const {kit,actions,templates} = await rotations(game);
  // The rotation fixture has its own one-player instances of some of these
  // files. Another root inside the same repository keeps the two apart.
  const root = resolve(game,'packages');
  const src = await load(root);
  const models = tables(root);
  const {prisma} = await import(database);
  const {host:services} = await import(host);
  const {AppError} = await import(errors);
  const ids = actions.map(a => a.id), nodes = src.getAllTalentNodes();
  assert.deepEqual([ids.length,nodes.length],[50,68]);

  function slotData([normal,kind,resource,threshold,then,effect],sortOrder) {
    const slot = {id:String(sortOrder),sortOrder,actionId:ids[normal]};
    assert.ok(slot.actionId);
    if (!kind) return slot;
    const condition = {type:conditions[kind]};
    if (kind <= 2) Object.assign(condition,{resource:resources[resource],threshold});
    else if (kind <= 6) condition.effectName = effect;
    assert.ok(condition.type && ids[then]);
    return {...slot,condition,thenActionId:ids[then]};
  }

  // Unlock what the rotation needs, with the original prerequisites.
  function talents(rotation,levels,reset) {
    const book = [0,0,0,0], allocations = {};
    function unlock(i) {
      const node = nodes[i], tree = Math.floor(i/18), bit = 1 << (i%18);
      if (book[tree] & bit) return;
      if (node.skillLevelGate) assert.ok(levels[node.tree] >= node.skillLevelGate.level,node.id);
      for (const id of node.prerequisites) unlock(nodes.findIndex(n => n.id === id));
      book[tree] |= bit;
      allocations[node.id] = 1;
    }
    if (!reset) for (const [normal,,,,then] of rotation) for (const id of [normal,then]) {
      if (id >= 12 && id < ids.length) unlock(nodes.findIndex(n => n.unlocksAction === ids[id]));
    }
    const unlocked = Object.keys(allocations).map(id => nodes.find(n => n.id === id).unlocksAction).filter(Boolean);
    return {book,allocations,unlocked};
  }

  // One member with the words that describe the same loadout to the probe.
  function person({gear,profile,levels,rotation = [],reset = false,level = 10,...rest}) {
    const [vitality,strength,dexterity,intelligence,luck,evasion] = profile;
    const [melee,ranged,magic] = levels, skillLevels = {melee,ranged,magic};
    assert.ok(!gear.weapon || skillLevels[gear.weapon.requiredSkill] >= gear.weapon.requiredLevel);
    const learned = talents(rotation,skillLevels,reset);
    const cap = {
      hp:src.calculateMaxHp({vitalityLevel:vitality,equipmentHealthBonus:gear.equipment.health}),
      stamina:src.calculateMaxStamina({meleeLevel:melee,rangedLevel:ranged,evasionLevel:1,equipmentStaminaBonus:0}),
      mana:src.calculateMaxMana({magicLevel:magic,equipmentManaBonus:0}),
    };
    return {gear,levels:skillLevels,level,cap,...cap,turns:1000000,town:true,recovering:false,site:false,away:false,
      ...rest,...learned,
      attributes:{vitality,strength,dexterity,intelligence,luck,evasion},
      template:(rotation.length ? rotation : [[0]]).map(slotData),
      // The game records some working pieces with a code of their own.
      words:[...profile,...levels,gear.mask,gear.main,...gear.codes ?? gear.worn,...learned.book,rotation.length,...rotation.flat()]};
  }

  // A group at one moment. Members are numbered from one. A match only needs
  // the fields that the services read.
  function group({now,seed = 0,members,ratings = [],cooldowns = [],matches = [],scouts = [],friends = [],
    blocks = [],credit = false,last}) {
    const time = {now}, serial = {next:1};
    const {state,table,copy} = client(models,time,serial);
    const people = new Map(members.map((m,i) => [i+1,m]));
    const at = new Date(now), letters = [], turns = new Map(members.map((m,i) => [i+1,m.turns]));
    const named = id => ({username:'Pilot'+String(id).padStart(2,'0')});
    // Working pieces and the main hand, which may be broken.
    const working = ({mask,worn}) => [1,2,3,4].filter(k => mask & 1 << (k-1)).concat(worn.filter(Boolean));
    const equipment = [], pieces = [];
    for (const [playerId,{gear}] of people) for (const kind of new Set([...working(gear),gear.main])) {
      if (!kind) continue;
      const id = playerId*1000+kind;
      equipment.push({playerId,slot:templates[kind-1].slot,itemId:id});
      pieces.push({id,maxDurability:100,currentDurability:working(gear).includes(kind) ? 100 : 0});
    }
    const profile = id => prisma.player.findUnique({where:{id}});
    const sides = row => ({attacker:profile(row.attackerId),defender:profile(row.defenderId)});
    for (const key of Object.keys(prisma)) delete prisma[key];
    Object.assign(prisma,{
      player:table('player',[...people].map(([id,m]) => ({id,...named(id),characterLevel:m.level,
        attributes:m.attributes,isBot:false,activeTitle:null,isRecovering:m.recovering,recoveryCost:null,
        currentZoneId:1,activeEncounterSiteId:m.site ? id : null,
        currentHp:m.hp,lastHpRegenAt:at,currentStamina:m.stamina,lastStaminaRegenAt:at,
        currentMana:m.mana,lastManaRegenAt:at})),
        ({id}) => ({account:{role:'player'},currentZone:{id:1,zoneType:people.get(id).town ? 'town' : 'wild'}})),
      playerSkill:table('playerSkill',[...people].flatMap(([playerId,m]) =>
        skills.map(skillType => ({playerId,skillType,level:m.levels[skillType]})))),
      playerEquipment:table('playerEquipment',equipment,({itemId}) =>
        ({item:{...state.item.find(i => i.id === itemId),template:templates[itemId%1000-1]}})),
      item:table('item',pieces),
      pvpRating:table('pvpRating',ratings.map(r => ({...r})),row => ({player:profile(row.playerId)})),
      pvpCooldown:table('pvpCooldown',cooldowns.map(c => ({...c}))),
      pvpMatch:table('pvpMatch',matches.map(m => ({id:serial.next++,defenderRead:false,...m})),sides),
      pvpScoutLog:table('pvpScoutLog',scouts.map(s => ({id:serial.next++,isRead:false,...s})),
        row => ({scouter:profile(row.scouterId)})),
      friendship:table('friendship',friends.map(([senderId,receiverId],i) =>
        ({id:i+1,senderId,receiverId,status:'accepted'}))),
      encounterSite:table('encounterSite',[...people].filter(([,m]) => m.site)
        .map(([playerId]) => ({id:playerId,playerId,zoneId:1}))),
      guildExpeditionMember:table('guildExpeditionMember',[...people].filter(([,m]) => m.away)
        .map(([playerId]) => ({id:playerId,playerId,expeditionId:1})),
        () => ({expedition:{status:'in_progress'}})),
      playerStats:table('playerStats'),
      async $transaction(run) {
        const before = copy();
        try {
          return await run(prisma);
        } catch (error) {
          Object.assign(state,before);
          throw error;
        }
      },
    });
    if (credit) prisma.playerStats.upsert = () => ({});
    for (const key of Object.keys(services)) delete services[key];
    const spent = [];
    Object.assign(services,{
      getEquipmentStats:id => people.get(id).gear.equipment,
      invalidateEquipmentCache() {},
      getActiveTemplate:id => people.get(id).template,
      getSkillPoints:id => ({unlockedActions:people.get(id).unlocked,allocations:people.get(id).allocations}),
      spendPlayerTurnsTx(tx,id,amount) {
        if (turns.get(id) < amount) throw new AppError(400,'Insufficient turns','INSUFFICIENT_TURNS');
        turns.set(id,turns.get(id)-amount);
        spent.push(amount);
      },
      isBlocked:(blocker,blocked) => blocks.some(([a,b]) => a === blocker && b === blocked),
      sendSystemMail(from,to,subject,body) { letters.push({from,to,subject,body}); },
      checkAchievements:() => [],
    });

    // Run one service call with our clock and draws. Return a refusal's code
    // or an unexpected error, which the original answers with status 500. A
    // replaced last draw reaches both sides of the escape limit.
    let cursor = seed, used = 0;
    async function run(call) {
      const {random} = Math, Original = Date;
      Math.random = () => {
        cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
        used++;
        return (used === last?.at ? last.word : cursor) / 2**32;
      };
      src.fights.length = 0;
      globalThis.Date = class extends Original {
        constructor(...args) { if (args.length) super(...args); else super(time.now); }
        static now() { return time.now; }
      };
      try {
        return {result:await call(),fight:src.fights[0]};
      } catch (error) {
        if (!(error instanceof AppError)) return {crash:error,fight:src.fights[0]};
        return {refused:error.code,message:error.message,status:error.status};
      } finally {
        Math.random = random;
        globalThis.Date = Original;
      }
    }
    return {state,letters,turns,spent,time,stream:() => ({cursor,used}),
      ladder:id => run(() => src.getLadder(id)),
      scout:(from,to) => run(async () => {
        await src.checkActivityLockout(from);
        return src.scoutOpponent(from,to);
      }),
      challenge:(from,to) => run(async () => {
        await src.checkActivityLockout(from);
        return src.challenge(from,named(from).username,to);
      }),
      async spar(from,friendship) {
        return run(async () => {
          const {attackerId,defenderId} = await src.validateSpar(from,friendship);
          await src.spendSparTurns(attackerId);
          return src.runSpar(attackerId,named(attackerId).username,defenderId);
        });
      },
      history:(id,page) => run(() => src.getHistory(id,page,10)),
      detail:(id,match) => run(() => src.getMatchDetail(id,match)),
      alerts:id => run(() => src.getNotifications(id)),
      read:(id,matches) => run(() => src.markNotificationsRead(id,matches)),
    };
  }

  // Turn an original log into the probe's rows. Every number that the replay
  // shows is included. Texts fix the kind where no field does.
  function events(log) {
    return log.map(e => {
      const side = Number(e.actor === 'combatantB'), id = side ? e.combatantBAction : e.combatantAAction;
      const {tickType,message} = e;
      let kind = {defend:'Stance',spell:'Spell',regen:'Recovery'}[e.action];
      if (tickType) kind = tickType === 'dot_tick' ? 'Harm' : 'Cure';
      else if (e.action === 'potion' || e.action === 'cleanse') {
        assert.match(message,/ but has none left!$/);
        kind = 'NoPotion';
      } else if (e.action === 'attack') {
        kind = e.damage !== undefined ? 'Hit' : e.roll !== undefined ? 'Miss' :
          / falls defeated!$/.test(message) ? 'Fall' : 'Avoided';
        if (kind === 'Avoided') assert.match(message,/ avoids /);
      }
      assert.ok(kind,message);
      const action = id ? ids.indexOf(id) : 50;
      const magic = kind === 'Harm' ? / magic damage to /.test(message) :
        kind === 'Hit' && e.targetMagicDefence !== undefined;
      const check = e.roll === undefined ? ['-','-','-','-','-'] :
        [e.roll,e.attackerHitScore,e.defenderAvoidScore,poolBits(e.hitChance),poolBits(e.hitRollValue)];
      let applied = ['-','-','-','-','-'];
      if (tickType) applied = [e.spellName,'-','-','-',kind === 'Harm' ? 1-side : side];
      else if (e.effectsApplied) {
        const [{stat,modifier,duration,target},...more] = e.effectsApplied;
        assert.equal(more.length,0);
        applied = [actions[action].effect.name,stat,stat === 'attackPercent' ? Math.round(modifier*100) : modifier,
          duration,Number(target === 'combatantB')];
      }
      return [kind,e.round,side,action,Number(!!e.wasExhausted),Number(e.forcedActionReason === 'pinned'),
        e.rawDamage ?? 0,e.damage ?? 0,Number(!!e.isCritical),Number(magic),(e.leechHeal ?? 0)+(e.healAmount ?? 0),
        ...check,...applied,e.combatantAHpAfter,poolBits(e.combatantAStaminaAfter),poolBits(e.combatantAManaAfter),
        e.combatantBHpAfter,poolBits(e.combatantBStaminaAfter),poolBits(e.combatantBManaAfter)];
    });
  }
  return {kit,actions,templates,person,group,events,poolBits,
    bracket:src.computeBracketBounds,elo:src.calculateEloChange,flee:src.calculateFleeChance,
    pagination:src.buildPagination,hits:src.countCombatHits,constants:src};
}
