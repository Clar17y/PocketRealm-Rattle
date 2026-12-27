// Node 24. The same pinned 1v1 modules as measure/combat, with a selectable
// Git fixture and observers for choices the public combat log omits.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {pinned, shared, stub} from '../../inventory/pinned.mjs';
import {fixture} from './outfit-reference.mjs';
import {services} from './styles-gear.mjs';

const files = {
  shared,
  actionResolver:['packages/game-engine/src/combat/actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  conditionEvaluator:['packages/game-engine/src/combat/conditionEvaluator.ts',
    'b0753b67850dc425ced9f581c23771eee95ccd0fca18a6934b69a35bfa94309b'],
  damageCalculator:['packages/game-engine/src/combat/damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  templateEffects:['packages/game-engine/src/combat/templateEffects.ts',
    '7eaf846d9ba946aad2d4b4f0bcaa22388e392eb5cc018886d85ce29248842ee7'],
  templateCombatTypes:['packages/game-engine/src/combat/templateCombatTypes.ts',
    '50c3c1198454383201cc6393df3f3fecffbe175ede5819c985e65b0fb7081fd7'],
  mobTemplateConverter:['packages/game-engine/src/combat/mobTemplateConverter.ts',
    '307df903116144d9978986e6eb2c55ed14c9e0598963ab90559d6e9152cffcdb'],
  templateCombatEngine:['packages/game-engine/src/combat/templateCombatEngine.ts',
    'bdae6d8f986f708ef7101d77851ba014dce910294bc805799a6b3f5be89e6a3a'],
  templateActions:['packages/game-engine/src/combat/templateActions.ts',
    'c451547aa2dd32b3de039529705f42d4f064b8a1d2540cf344fc71a311e47490'],
  dispatch:['packages/game-engine/src/combat/templateActions/dispatch.ts',
    'a3bf0946acb4006fcda1482bde28ab62a65dd0665164e9e39c7152dd1ce3c653'],
  offensive:['packages/game-engine/src/combat/templateActions/offensive.ts',
    '283902710d9ec3ab99bb3a7198d09b7a40d1eb68b9b2c2da17f669eeb4ac5b6f'],
  potions:['packages/game-engine/src/combat/templateActions/potions.ts',
    'bd48069e34bd071a21195c10d22958b9e0d0b6abce728b1de2843ba06c23dc07'],
  supportive:['packages/game-engine/src/combat/templateActions/supportive.ts',
    'a48697876f71e13d5b9c8d78558671b89ca8c748f85121a55067f876964a8b26'],
  common:['packages/game-engine/src/combat/templateActions/shared.ts',
    '9aa786996275cbc8f760308aaf0503aa41b0a714e5bc98fed2957de2a2029cec'],
  potionSelection:['packages/game-engine/src/combat/potionSelection.ts',
    'c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  mobPrefixes:['packages/game-engine/src/combat/mobPrefixes.ts',
    'e938b5682e4b9a084479aff91c9163c913254c979a53106c1d60aa6d66f4c4cd'],
  roles:['apps/api/src/services/encounterSiteMobRoleService.ts',
    '981c10413627ddeb264f04c7c69c419733dab7d8c9f44c2d2dcc27978b20e498'],
  math:['packages/game-engine/src/utils/math.ts',
    '24bc33ff41562c19ceee590d2ba2920f8a1c22dd87931304a5be5da206a0be8e'],
  hpCalculator:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  staminaCalculator:['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  manaCalculator:['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  combatActionDefinitions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  talentTreeDefinitions:['packages/shared/src/constants/talentTreeDefinitions.ts',
    '6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
  prefixDefs:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  mobs:['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  combatStatsService:['apps/api/src/services/combatStatsService.ts',
    '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
  combatOrchestrationService:['apps/api/src/services/combatOrchestrationService.ts',
    '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  potionService:['apps/api/src/services/potionService.ts',
    'f5016f623518401c07c6d10db759e86c70569b5aa88cf193f8fb60db93ce1a44'],
  durabilityService:['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
};

// Two workshop stacks, seven world stacks, then the five artisan stacks.
export const names = ['Minor Health Potion','Minor Stamina Potion','Health Potion','Greater Health Potion',
  'Resist Potion','Elixir of Power','Mana Potion','Focused Mana Potion','Greater Mana Potion',
  'Cleansing Potion','Stamina Potion','Greater Stamina Potion','Minor Mana Potion','Supreme Mana Potion'];
const skills = ['melee','ranged','magic'];
const pools = ['hp','stamina','mana'];
const conditions = [null,'resource_below','resource_above','has_buff','has_debuff','no_buff',
  'no_debuff','any_debuff','any_magic_dot'];
const reason = {stamina:1, mana:2, stamina_and_mana:3, invalid_action:4, pinned:5};
const floor = x => Math.max(0,Math.floor(x));
const sum = xs => xs.reduce((a,b) => a+b,0);

export function poolBits(value) {
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0,value);
  return view.getBigUint64(0).toString();
}

async function load(game) {
  const url = name => JSON.stringify(pathToFileURL(resolve(game,files[name][0])).href);
  // Preserve the actual resolver and its return object. Only the engine can
  // replace it between selection and interaction (unavailable potion).
  const observed = stub(`
    import * as real from ${url('actionResolver')};
    export {DEFEND_FALLBACK} from ${url('actionResolver')};
    export const choices = [];
    export function resolveAction(...args) {
      const choice = real.resolveAction(...args);
      if (args[9] === 'combatantA') {
        const [,round,,,stamina,maxStamina,mana,maxMana,effects] = args;
        choices.push({choice, round, stamina, mana, maxStamina, maxMana,
          sick:effects.some(e => e.target === 'combatantA' && e.stat === 'potionSickness')});
      }
      return choice;
    }
    export function resolveInteraction(a,b) {
      Object.assign(choices.at(-1), {actual:a, foe:b});
      return real.resolveInteraction(a,b);
    }
  `);
  // Reuse the equipment/skill DB boundary. Capture the raw grant arguments
  // before any per-skill boosts, level increases or caps are applied.
  const boundary = stub(`
    import {state} from ${JSON.stringify(services)};
    export const getSkillPoints = () => ({unlockedActions:state.unlocked});
    export const grantSkillXp = (playerId,skill,xp) => ({playerId,skill,xp});
    export const invalidateEquipmentCache = () => { throw Error('Unexpected write'); };
    export {getEquipmentStats} from ${JSON.stringify(services)};
    export const consumableEffectSchema = {safeParse:data => ({success:true,data})};
  `);
  const aliases = {
    '@pocketrealm/shared':stub(`export * from ${url('shared')}; export * from ${url('prefixDefs')};
      export const CombatantStats = undefined, MobTemplate = undefined;`),
    '@pocketrealm/shared/constants/combatActionDefinitions':'combatActionDefinitions',
    '@pocketrealm/game-engine':'damageCalculator', './gameConstants':'shared', './ids':'ids',
    './actionResolver':observed, './conditionEvaluator':'conditionEvaluator',
    './templateCombatEngine':'templateCombatEngine', '../utils/math':'math',
    './templateActions':'templateActions', '../potionSelection':'potionSelection',
    './templateActions/shared':'common', './shared':'common',
    './combatStatsService':'combatStatsService', './potionService':'potionService',
    './skillPointService':boundary, './xpService':boundary, './equipmentService':boundary,
    '../utils/jsonColumnSchemas':boundary,
  };
  for (const name of ['damageCalculator','templateCombatTypes','templateEffects']) {
    aliases['./'+name] = aliases['../'+name] = name;
  }
  for (const name of ['dispatch','offensive','supportive','potions']) {
    aliases['./templateActions/'+name] = aliases['./'+name] = name;
  }
  for (const name of ['@pocketrealm/database','../utils/routeHelpers.js','./combatLogMapper',
    './lootService','./guildService','./guildUpgradeService','./progressService','./attributesService',
    './combatTemplateService','./resourceService']) aliases[name] = services;

  const {urls, close} = pinned(game, files, aliases);
  try {
    const modules = {};
    for (const key of ['shared','combatActionDefinitions','talentTreeDefinitions','hpCalculator',
      'staminaCalculator','manaCalculator','mobPrefixes','prefixDefs','mobs','items','mobTemplateConverter',
      'damageCalculator','templateCombatEngine','combatOrchestrationService','durabilityService',
      'roles','potionService']) {
      Object.assign(modules,await import(urls[key]));
    }
    const {choices} = await import(observed);
    return {...modules, choices};
  } finally {
    close();
  }
}

export async function reference(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  // This fixture initializes stable seed IDs before mobs or items capture them.
  const {templates, slots, statNames, stats} = await fixture(game);
  const src = await load(game);
  const {state,prisma} = await import(services);
  const mobs = src.getAllMobTemplates().filter(m => !m.isExpeditionMob);
  const prefixes = [null,...src.getAllMobPrefixes().map(p => p.key)];
  const nodes = src.getAllTalentNodes();
  const ids = [...src.ALWAYS_AVAILABLE_ACTION_IDS,...nodes.map(n => n.unlocksAction).filter(Boolean)];
  const actions = ids.map(id => src.BASE_ACTION_DEFINITIONS[id]);
  assert.deepEqual([mobs.length,prefixes.length,nodes.length,ids.length],[107,11,68,50]);
  assert.deepEqual(new Set(ids),new Set(Object.keys(src.BASE_ACTION_DEFINITIONS)));
  assert.equal(ids[0],src.SKILL_POINT_CONSTANTS.DEFAULT_ACTION_ID);
  const items = src.getAllItemTemplates();
  const drinks = names.map(name => {
    const found = items.filter(t => t.name === name && t.itemType === 'consumable');
    assert.equal(found.length,1,name);
    assert.ok(found[0].consumableEffect?.type);
    return found[0];
  });
  assert.deepEqual(drinks.slice(9).map(t => t.id),['pots.antivenomPotion','pots.staminaPotion',
    'pots.greaterStaminaPotion','pots.minorManaPotion','pots.greaterManaPotion']);
  prisma.item = {findMany({where}) {
    assert.deepEqual(where,{ownerId:'player',inStash:false,template:{itemType:'consumable'}});
    return state.rows.filter(row => row.quantity);
  }};

  async function deduct(rows,consumed) {
    await src.deductConsumedPotions('player',consumed,{item:{
      findMany({where}) {
        assert.equal(where.inStash,false);
        assert.equal(where.ownerId,'player');
        return rows.filter(r => r.template.id === where.templateId && r.quantity);
      },
      update({where,data}) { rows[where.id].quantity = data.quantity; },
      delete({where}) { rows[where.id].quantity = 0; },
    }});
    return rows.map(row => row.quantity);
  }

  // Preserve the physical hand even when it contributes no equipment stats.
  // A stone or a roll adds bonuses to the piece with this number.
  async function kit(kinds,broken = [],bonuses = {}) {
    const worn = Array(12).fill(0), pieces = [];
    let mask = 0;
    for (const kind of kinds) {
      const index = slots.indexOf(templates[kind-1].slot);
      assert.equal(worn[index],0,'duplicate equipment slot');
      worn[index] = kind;
    }
    const main = worn[0], weapon = templates[main-1];
    for (const [index,kind] of worn.entries()) {
      if (!kind) continue;
      const working = !broken.includes(kind);
      pieces.push([kind,1,Number(working),...statNames.map(name => bonuses[kind]?.[name] ?? 0)]);
      if (!working || kind <= 4) worn[index] = 0;
      if (working && kind <= 4) mask |= 1 << (kind-1);
    }
    const {totals} = await stats(0,0,pieces);
    return {mask,worn,main,weapon,equipment:{...totals,weaponRequiredSkill:weapon?.requiredSkill ?? null}};
  }

  function slotData([normal,kind,resource,threshold,then,effect],sortOrder) {
    const slot = {id:String(sortOrder),sortOrder,actionId:ids[normal]};
    assert.ok(slot.actionId);
    if (kind) {
      const condition = {type:conditions[kind]};
      if (kind <= 2) Object.assign(condition,{resource:pools[resource],threshold});
      if (kind >= 3 && kind <= 6) condition.effectName = effect;
      Object.assign(slot,{condition,thenActionId:ids[then]});
      assert.ok(condition.type && slot.thenActionId);
    }
    return slot;
  }

  function talents(rotation,levels,reset) {
    const book = [0,0,0,0], unlocked = [];
    function unlock(i) {
      const node = nodes[i], tree = Math.floor(i/18), bit = 1 << (i%18);
      if (book[tree] & bit) return;
      if (node.skillLevelGate) assert.ok(levels[node.tree] >= node.skillLevelGate.level,node.id);
      for (const id of node.prerequisites) unlock(nodes.findIndex(n => n.id === id));
      book[tree] |= bit;
      if (node.unlocksAction) unlocked.push(node.unlocksAction);
    }
    if (!reset) for (const [normal,,,,then] of rotation) {
      for (const index of [normal,then]) {
        if (index >= 12 && index < ids.length) unlock(nodes.findIndex(n => n.unlocksAction === ids[index]));
      }
    }
    return {book,unlocked};
  }

  async function fight(mode,{gear,profile,levels,mob,prefix,enemy=0,elite=0,seed,rotation=[],reset=false,
    hp,stamina,mana,stock=Array(mode ? 14 : 9).fill(0),guild,explored=false,modify}) {
    const {mask,worn,main,weapon,equipment} = gear;
    const [vitality,strength,dexterity,intelligence,luck,evasion] = profile;
    const attributes = {vitality,strength,dexterity,intelligence,luck,evasion};
    const [melee,ranged,magic] = levels;
    const skillLevels = {melee,ranged,magic};
    const {book,unlocked} = talents(rotation,skillLevels,reset);
    const template = (rotation.length ? rotation : [[0]]).map(slotData);
    const maxHp = src.calculateMaxHp({vitalityLevel:vitality,equipmentHealthBonus:equipment.health});
    const maxStamina = src.calculateMaxStamina({meleeLevel:melee,rangedLevel:ranged,evasionLevel:1,equipmentStaminaBonus:0});
    const maxMana = src.calculateMaxMana({magicLevel:magic,equipmentManaBonus:0});
    hp ??= maxHp;
    stamina ??= maxStamina;
    mana ??= maxMana;
    assert.ok(sum(profile) <= 104 && levels.every(x => x >= 1 && x <= 100));
    assert.ok(!weapon || skillLevels[weapon.requiredSkill] >= weapon.requiredLevel);
    assert.ok(hp > 0 && hp <= maxHp);
    assert.ok(Number.isFinite(stamina) && stamina >= 0 && stamina <= maxStamina);
    assert.ok(Number.isFinite(mana) && mana >= 0 && mana <= maxMana);
    const patrol = mode === 'A14' || mode === 'H14';
    assert.equal(mode === 'G14' || mode === 'H14',!!guild);
    assert.ok(elite === 0 || patrol && elite === 1);
    if (patrol) assert.equal(enemy,0);
    else assert.ok(Number.isInteger(stamina) && Number.isInteger(mana));
    assert.equal(stock.length,mode ? 14 : 9);
    const input = [...profile,hp,floor(stamina),floor(mana),...levels,mask,main,...worn,mob,prefix,enemy,seed,...book,
      ...stock,rotation.length];
    assert.ok(input.length === 35+stock.length && input.every(n => n === (n >>> 0)));
    assert.ok(mob < mobs.length && prefix < prefixes.length);
    // Exploring never applies the part of the defences, only that of the damage.
    const boost = guild ? [poolBits(guild.combatDamage),poolBits(explored ? 0 : guild.defenseBoost)] : [];
    const header = mode ? [mode,...boost,...patrol ? [poolBits(stamina),poolBits(mana),elite] : []] : [];
    const request = [...header,...input,...rotation.flat()].join('\t');
    const rows = stock.map((quantity,id) => ({id,template:drinks[id],quantity}));
    Object.assign(state,{weapon,equipment,attributes,levels:skillLevels,template,unlocked,rows,pools:{
      stamina:{current:stamina,max:maxStamina,regenPerRound:src.calculateStaminaRegenPerRound(melee,ranged,1)},
      mana:{current:mana,max:maxMana,regenPerRound:src.calculateManaRegenPerRound(magic)},
    }});
    const prep = await src.preparePlayerForCombat('player',{maxHp,...guild && {preloaded:{guildMods:guild}}});
    const {attackSkill,attackLevel,perActionScaling,resources,playerTemplate,unlockedActions,potionPool} = prep;
    const needsPotions = rotation.some(([normal,,,,then]) => actions[normal].potionType || actions[then]?.potionType);
    assert.equal(potionPool.length,needsPotions ? sum(stock) : 0,request);
    const playerStats = src.buildPlayerCombatStats(hp,maxHp,
      {attackStyle:attackSkill,skillLevel:attackLevel,attributes},equipment);
    if (guild && !explored) src.applyGuildCombatModifiers(playerStats,guild);
    if (modify) modify(playerStats);
    const hero = src.buildPlayerTemplateCombatant({playerId:'player',username:'Player',playerStats,
      template:playerTemplate,unlockedActions,perActionScaling,...resources});
    const prefixed = src.applyMobPrefix(mobs[mob],prefixes[prefix]);
    const scaled = patrol ? src.applyEncounterRoleModifiers(prefixed,elite ? 'elite' : 'trash') : prefixed;
    const foe = src.mobToTemplateCombatant({...scaled,currentHp:enemy || scaled.hp});
    const original = Math.random;
    const {choices} = src;
    choices.length = 0;
    let used = 0, cursor = seed, result;
    try {
      Math.random = () => {
        cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
        used++;
        return cursor / 2**32;
      };
      result = src.runTemplateCombat(hero,foe,{combatMode:'pve_open_world',potions:potionPool});
    } finally {
      Math.random = original;
    }
    const {log,totalRounds:n,potionsConsumed,damageByScalingStat:damage,resourceCostByScalingStat:cost} = result;
    assert.ok(n >= 1 && n <= 100 && used >= 2 && used <= 2+8*n,request);
    assert.equal(choices.length,n,request);
    const outcome = {victory:1,defeat:2,draw:3}[result.outcome];
    const {playerHitsLanded,mobHitsLanded} = src.countCombatHits(log);
    const first = Number(log[0].actor === 'combatantA');
    const final = [result.combatantAHpRemaining,result.combatantBHpRemaining,
      floor(result.combatantAStaminaRemaining),floor(result.combatantAManaRemaining)];
    assert.ok(outcome === 1 ? !final[1] : outcome === 2 ? !final[0] : n === 100 || !final[0] && !final[1]);
    const grants = outcome === 1 ?
      await src.splitAndGrantXp('player',scaled.xpReward,attackSkill,damage,cost,0) : [];
    const shares = [0,0,0];
    let previous = -1;
    for (const grant of grants) {
      const index = skills.indexOf(grant.skill);
      assert.ok(index > previous && grant.playerId === 'player');
      shares[index] = grant.xp;
      previous = index;
    }
    assert.equal(sum(shares),outcome === 1 ? scaled.xpReward : 0);
    const consumed = Array(stock.length).fill(0);
    const rounds = choices.map(({round,choice,actual,foe},i) => {
      assert.equal(round,i+1);
      const intended = ids.indexOf(choice.intendedActionId ?? choice.action.id);
      const action = ids.indexOf(actual.action.id);
      const why = choice.forcedActionReason ?? choice.exhaustedReason;
      const code = actual !== choice ? 6 : why ? reason[why] : 0;
      if (code === 6) assert.ok(choice.action.potionType);
      return {player:0,mob:0,defend:Number(action === 3),spell:Number(foe.action.id.startsWith('mob_spell_')),
        intended,action,reason:code,executed:0,potion:stock.length,healed:0,enemy_healed:0,player_tick:0,enemy_tick:0};
    });
    for (const {templateId,name,round} of potionsConsumed) {
      const index = names.indexOf(name);
      assert.equal(drinks[index].id,templateId);
      assert.equal(rounds[round-1].potion,stock.length);
      rounds[round-1].potion = index;
      assert.ok(++consumed[index] <= stock[index]);
    }
    let lastRound = 0;
    for (const entry of log) {
      const {round,actor,damage=0,tickType,healAmount=0,healResourceType='hp',leechHeal=0} = entry;
      assert.ok(round === lastRound || round === lastRound+1);
      lastRound = round;
      const row = rounds[round-1], player = actor === 'combatantA';
      row.end = [entry.combatantAHpAfter,entry.combatantBHpAfter,
        floor(entry.combatantAStaminaAfter),floor(entry.combatantAManaAfter)];
      if (tickType === 'dot_tick') row[player ? 'enemy_tick' : 'player_tick'] += damage;
      else row[player ? 'player' : 'mob'] += damage;
      row[player ? 'healed' : 'enemy_healed'] += leechHeal + (healResourceType === 'hp' ? healAmount : 0);
      if (entry.combatantAAction) {
        assert.equal(entry.combatantAAction,ids[row.action]);
        assert.equal(entry.combatantBAction,choices[round-1].foe.action.id);
        if (player) row.executed = 1;
      }
    }
    assert.equal(lastRound,n);
    // The first actor's lethal hit can be logged before the dead actor pays.
    // Use the result for that payment, keeping the last snapshot for diagnostics.
    const logged = rounds.at(-1).end;
    assert.deepEqual(logged.slice(0,2),final.slice(0,2));
    rounds.at(-1).end = final;
    const words = [outcome,n,used,cursor,final[0],final[2],final[3],final[1],result.combatantBMaxHp,
      scaled.xpReward,first,playerHitsLanded,mobHitsLanded,...skills.map(k => damage[k]),
      ...skills.map(k => cost[k]),...consumed,...shares];
    let playerHp = hp, enemyHp = foe.stats.hp;
    for (const r of rounds) {
      playerHp = Math.max(0,playerHp+r.healed-r.mob-r.player_tick);
      enemyHp = Math.max(0,enemyHp+r.enemy_healed-r.player-r.enemy_tick);
      assert.deepEqual(r.end.slice(0,2),[playerHp,enemyHp],request);
      words.push(r.player,r.mob,...r.end,r.defend,r.spell,r.intended,r.action,r.reason,r.executed,
        r.potion,r.healed,r.enemy_healed,r.player_tick,r.enemy_tick);
    }
    assert.equal(sum(Object.values(damage)),sum(rounds.map(r => r.player+r.enemy_tick)));
    assert.ok(words.every(n => n === (n >>> 0)),request);
    const remaining = await deduct(rows,potionsConsumed);
    assert.deepEqual(remaining,stock.map((n,i) => n-consumed[i]));
    const next = {hp:final[0],stamina:result.combatantAStaminaRemaining,mana:result.combatantAManaRemaining,
      stock:remaining,seed:cursor};
    const reply = patrol ? ['OKA14',poolBits(next.stamina),poolBits(next.mana),...words].join('\t') : undefined;
    return {request,reply,words,rounds,log,shares,consumed,choices:[...choices],logged,final,outcome,used,first,next};
  }
  // Call serially. For the next ambush spread the same departure arguments,
  // then the winner's next object, overriding seed after any intervening draws.
  const hunt = args => fight('',args);
  const hunt14 = args => fight('P14',args);
  const ambush = args => fight('A14',args);
  // With a guild's {combatDamage, defenseBoost}: a hunt, or an ambush on a
  // journey. An ambush while exploring has {explored:true}.
  const boosted = args => fight('G14',args);
  const beset = args => fight('H14',args);
  return {kit,hunt,hunt14,ambush,boosted,beset,mobs,prefixes,actions,templates};
}
