// Node 24. Pinned original expedition round with assembly matching
// apps/api/src/services/expeditionRoundService.ts (lines 154-203, 392-427 and
// 562-626). Requests and expected results use the numbering of realm/raidfight.
import assert from 'node:assert/strict';
import {resolve as resolvePath} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isDeepStrictEqual} from 'node:util';
import {pinned, shared, stub} from '../../inventory/pinned.mjs';
import {services} from './styles-gear.mjs';
import {names as potions, poolBits, reference as tacticsReference} from './tactics-reference.mjs';
import {themes as loadThemes} from './raidfight-themes.mjs';

const files = {
  shared,
  raidRoundResolver:['packages/game-engine/src/combat/raidRoundResolver.ts',
    '86cfa7dcc6cd145d0e88ea038186db1b8a5e5d0f7537dbc3dd511dff68170bf5'],
  raidPlayerPhase:['packages/game-engine/src/combat/raidPlayerPhase.ts',
    'debcbdd56f783b2dd473d535b34e904df0a505059f56a7991f82b990ee65df4e'],
  raidMobPhase:['packages/game-engine/src/combat/raidMobPhase.ts',
    '55ae7cc8696ba72ae56c46da8add406a77865ab83dae2bb0aeb1e044a4ea8719'],
  outcomePhases:['packages/game-engine/src/combat/raidRoundResolver/outcomePhases.ts',
    '4eb84e0b04e705282490f14fbdd1d13149c6787d02d1f7a93d2a57d182bebc86'],
  threatSystem:['packages/game-engine/src/combat/threatSystem.ts',
    '19e02e441bf768a4e9e1b3c00373c468a4f03f254d1f73b363a4eac8218d9d3a'],
  combatHelpers:['packages/game-engine/src/combat/combatHelpers.ts',
    '8635830e897110f02d8affeb29e894fcd3c5c09f58c3fd947379d5b9a5e3798f'],
  roomGenerator:['packages/game-engine/src/expedition/roomGenerator.ts',
    'ba01be80d886cc66efa6f2de5927e0b7a7792f3e1282ba7dc1a69157aac0c5c4'],
  expeditionDefinitions:['packages/shared/src/constants/expeditionDefinitions.ts',
    '0da8159fff86d619dc5c6d2ad8938d72410e9a463174fc75888e125c67ed5864'],
  bossTemplateDefinitions:['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  mobPrefixes:['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  mobUtils:['packages/shared/src/utils/mobUtils.ts',
    '0d00ac451855954db7f26f8ad27e0d6a704935057347b86fe89c77b79fe46875'],
  // The same modules as in tactics-reference.mjs, which loads them first.
  actionResolver:['packages/game-engine/src/combat/actionResolver.ts',
    '8afd2203bd2a92226e5038e99407c5e4c20850516c39da8acd17a7b4c5cb83bf'],
  damageCalculator:['packages/game-engine/src/combat/damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  potionSelection:['packages/game-engine/src/combat/potionSelection.ts',
    'c9b0c8551cbfb6e2b3c098cee46efd9eb29bce8691dfd837308cf22ccc37567b'],
  hpCalculator:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  staminaCalculator:['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  manaCalculator:['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
  combatActionDefinitions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  combatOrchestrationService:['apps/api/src/services/combatOrchestrationService.ts',
    '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  potionService:['apps/api/src/services/potionService.ts',
    'f5016f623518401c07c6d10db759e86c70569b5aa88cf193f8fb60db93ce1a44'],
};

const pools = ['hp','stamina','mana'];
const conditions = [null,'resource_below','resource_above','has_buff','has_debuff','no_buff',
  'no_debuff','any_debuff','any_magic_dot'];
const reasons = [null,'stamina','mana','stamina_and_mana','invalid_action'];
export const NOBODY = 2 ** 32 - 1;
// Identities of enemies: code, then eight times the place, then sixty-four times the summoning round.
export const original = id => id < 64 ? `mob-0-${id}` : `mob-summon-${id >> 6}-${id >> 3 & 7}`;
const natural = n => Number.isSafeInteger(n) && n >= 0 && n < 2 ** 32;
// What the database gives back. Absent fields and shared objects are gone.
const stored = value => JSON.parse(JSON.stringify(value));

export {poolBits};

async function load(game) {
  const url = name => JSON.stringify(pathToFileURL(resolvePath(game,files[name][0])).href);
  const aliases = {
    '@pocketrealm/shared':stub(`export * from ${url('shared')}; export * from ${url('mobUtils')};`),
    '@pocketrealm/shared/constants/combatActionDefinitions':'combatActionDefinitions',
    '@pocketrealm/shared/constants/bossTemplateDefinitions':'bossTemplateDefinitions',
    '@pocketrealm/shared/constants/expeditionDefinitions':'expeditionDefinitions',
    './gameConstants':'shared', '../constants/mobPrefixes':'mobPrefixes',
    './raidRoundResolver/outcomePhases':'outcomePhases',
  };
  for (const name of ['raidPlayerPhase','raidMobPhase','threatSystem','combatHelpers','actionResolver',
    'damageCalculator','potionSelection']) {
    aliases['./'+name] = aliases['../'+name] = name;
  }
  const {urls,close} = pinned(game,files,aliases);
  try {
    const modules = {};
    for (const key of ['shared','combatActionDefinitions','bossTemplateDefinitions','hpCalculator','staminaCalculator',
      'manaCalculator','damageCalculator','threatSystem','roomGenerator','items','combatOrchestrationService',
      'potionService','raidRoundResolver']) {
      Object.assign(modules,await import(urls[key]));
    }
    return modules;
  } finally {
    close();
  }
}

export async function reference(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  const {kit,actions} = await tacticsReference(game);
  const {themes,registry,rows,patterns,ids:deeds} = await loadThemes(game);
  const src = await load(game);
  const {state,prisma} = await import(services);
  const {EXPEDITION_CONSTANTS:rules} = src;
  const drinks = potions.map(name => src.getAllItemTemplates().find(t => t.name === name && t.itemType === 'consumable'));
  prisma.item = {findMany:() => state.rows};
  const phases = theme => [theme.finalBoss.phase1,theme.finalBoss.phase2,theme.finalBoss.phase3];

  function native(theme,mob) {
    const plain = /^mob-0-(\d+)$/.exec(mob.id);
    if (plain) return Number(plain[1]);
    const [,round,place] = /^mob-summon-(\d+)-(\d+)$/.exec(mob.id);
    return (Number(round)*8+Number(place))*8+rows(theme).findIndex(m => m.name === mob.name);
  }

  // Effects by origin: a player's action, 50 and an enemy's deed, or a potion.
  const drink = index => drinks[index].consumableEffect;
  function nature(origin) {
    if (origin < 50) return actions[origin].effect;
    if (origin < 100) return registry[deeds[origin-50]]?.effect;
    return {
      100:{name:'Elixir of Power',stat:'attackPercent',modifier:drink(5).value},
      101:{name:'Resist Potion',stat:'defence',modifier:drink(4).value},
      102:{name:'Resist Potion (Magic)',stat:'magicDefence',modifier:drink(4).value},
      103:{name:'Potion Sickness',stat:'potionSickness',modifier:0},
    }[origin];
  }
  function effect([origin,left,bite]) {
    const e = nature(origin);
    assert.ok(e && left >= 1,`effect ${origin}`);
    const by = origin < 50 ? actions[origin].scalingStat : undefined;
    return stored({name:e.name,stat:e.stat,modifier:e.modifier,roundsRemaining:left,
      ...(bite ? {damagePerRound:bite,dotDamageType:e.dotDamageType,
        ...(by && by !== 'weapon' ? {sourceScalingStat:by} : {})} : {})});
  }

  // The way back, for the next request. Origins with the same effect are equal here.
  const origins = Array.from({length:104},(_,i) => i).filter(i => i < 50 ? actions[i].effect : nature(i));
  function pack(e) {
    const {roundsRemaining:left,damagePerRound:bite = 0} = e;
    const origin = origins.find(i => isDeepStrictEqual(effect([i,left,bite]),e));
    assert.ok(origin !== undefined,e.name);
    return [origin,left,bite];
  }

  // An enemy as the service stores it.
  function mob(theme,{id,hp,phase = 1,effects = []}) {
    const code = id % 8, row = rows(theme)[code];
    const built = {id:original(id),mobTemplateId:'',name:row.name,prefix:null,hp:row.hp,maxHp:row.hp,
      stats:{...row.stats,hp:row.hp,maxHp:row.hp},actionTemplate:code === 7 ? phases(theme)[phase-1] : row.actionTemplate,
      activeEffects:effects.map(effect)};
    if (code === 7) built.phaseTemplates = [{hpThreshold:rules.BOSS_PHASE_THRESHOLDS[1],template:theme.finalBoss.phase3},
      {hpThreshold:rules.BOSS_PHASE_THRESHOLDS[0],template:theme.finalBoss.phase2}];
    built.hp = hp ?? row.hp;
    return stored(built);
  }
  // The pinned generator builds the same enemies.
  for (const theme of themes) for (const tier of [0,1,2]) {
    let word = tier;
    const rooms = src.generateExpeditionRooms(tier,theme,() => (word = Math.imul(word,1664525)+1013904223 >>> 0)/2**32);
    for (const room of rooms) for (const made of stored(room.mobs)) {
      const code = rows(theme).findIndex(m => m.name === made.name);
      assert.deepEqual({...mob(theme,{id:code}),id:made.id},made);
      assert.equal(room.environmentalDotPercent,room.roomType === 'event' ? rules.EVENT_DOT_PERCENT : undefined);
    }
  }
  const summons = theme => [theme.regularAdd,theme.casterAdd].map((add,i) => ({id:`summon-template-${i}`,mobTemplateId:'',
    name:add.name,prefix:null,hp:add.hp,maxHp:add.hp,stats:{...add.stats,hp:add.hp,maxHp:add.hp},
    actionTemplate:[...add.actionTemplate],activeEffects:[]}));

  function slot([normal,kind,resource,threshold,then,name],sortOrder) {
    const result = {actionId:actions[normal].id,condition:undefined,thenActionId:undefined,sortOrder};
    if (kind) {
      result.condition = {type:conditions[kind]};
      if (kind <= 2) Object.assign(result.condition,{resource:pools[resource],threshold});
      else if (kind <= 6) result.condition.effectName = name;
      result.thenActionId = actions[then].id;
      assert.ok(result.condition.type);
    } else {
      assert.deepEqual([then,name],[50,'-']);
    }
    return result;
  }

  async function participant(m,i,members) {
    const {gear,profile,levels,rotation,might,guard} = m;
    const [vitality,strength,dexterity,intelligence,luck,evasion] = profile;
    const [melee,ranged,magic] = levels, skills = {melee,ranged,magic};
    assert.ok(!gear.weapon || skills[gear.weapon.requiredSkill] >= gear.weapon.requiredLevel);
    const maxHp = src.calculateMaxHp({vitalityLevel:vitality,equipmentHealthBonus:gear.equipment.health});
    const attackStyle = gear.weapon?.requiredSkill ?? 'melee';
    const stats = src.buildPlayerCombatStats(maxHp,maxHp,{attackStyle,skillLevel:skills[attackStyle],
      attributes:{vitality,strength,dexterity,intelligence,luck,evasion}},gear.equipment);
    src.applyGuildCombatModifiers(stats,{combatDamage:might,defenseBoost:guard});
    state.rows = m.stock.flatMap((quantity,index) => quantity ? [{quantity,template:drinks[index]}] : []);
    return {
      playerId:String(i),username:`P${i}`,targetMobId:m.target === NOBODY ? null : original(m.target),
      healTargetPlayerId:m.ally < members.length ? String(m.ally) : null,stats,
      template:(rotation.length ? rotation : [[0,0,0,0,50,'-']]).map(slot),
      actionDefinitions:{...src.BASE_ACTION_DEFINITIONS},hp:m.hp ?? maxHp,maxHp,
      maxStamina:src.calculateMaxStamina({meleeLevel:melee,rangedLevel:ranged,evasionLevel:1,equipmentStaminaBonus:0}),
      staminaRegenPerRound:src.calculateStaminaRegenPerRound(melee,ranged,1),
      maxMana:src.calculateMaxMana({magicLevel:magic,equipmentManaBonus:0}),
      manaRegenPerRound:src.calculateManaRegenPerRound(magic),
      templateRound:m.turn,activeEffects:m.effects.map(effect),
      availablePotions:await src.buildPotionPool(String(i),maxHp),
    };
  }

  // One scheduled round, or a whole room with the loop of the instant clear.
  async function play({kind = 'ROUND',theme:t,hazard = 0,round = 1,seed,foes,members}) {
    const theme = themes[t];
    members = members.map(m => ({might:0,guard:0,threat:0,taunt:0,turn:1,target:NOBODY,ally:NOBODY,
      stock:Array(14).fill(0),effects:[],rotation:[],...m}));
    const party = [];
    for (const [i,m] of members.entries()) party.push(await participant(m,i,members));
    party.forEach((p,i) => {
      p.stamina = members[i].stamina ?? p.maxStamina;
      p.mana = members[i].mana ?? p.maxMana;
    });
    let mobs = foes.map(f => mob(theme,f));
    const words = [kind,t,hazard,round,seed,foes.length,
      ...foes.flatMap(({id,phase = 1,effects = []},i) => [id,mobs[i].hp,phase,effects.length,...effects.flat()]),
      members.length,...members.flatMap((m,i) => {
        const half = m.threat*2, p = party[i];
        assert.ok(Number.isSafeInteger(half) && [m.target,m.ally,p.hp,m.turn].every(natural));
        return [...m.profile,...m.levels,m.gear.mask,m.gear.main,...m.gear.worn,poolBits(m.might),poolBits(m.guard),
          p.hp,poolBits(p.stamina),poolBits(p.mana),half,m.taunt,m.turn,m.target,m.ally,...m.stock,
          m.effects.length,...m.effects.flat(),m.rotation.length,...m.rotation.flat()];
      })];

    const entered = party.filter(p => p.hp > 0);
    let threats = src.initThreatTable(entered.map(p => p.playerId));
    for (const entry of threats) {
      const m = members[entry.playerId];
      Object.assign(entry,{threat:m.threat,tauntRoundsRemaining:m.taunt});
    }
    const pool = summons(theme), dealt = {}, healed = {}, logs = [];
    let cursor = seed, rounds = 0;
    const random = Math.random;
    Math.random = () => (cursor = Math.imul(cursor,1664525)+1013904223 >>> 0)/2**32;
    try {
      while (rounds < (kind === 'ROOM' ? rules.AUTO_RESOLVE_MAX_ROUNDS : 1)) {
        const result = src.resolveRaidRound({
          mobs:mobs.filter(m => m.hp > 0),participants:party.filter(p => p.hp > 0),threatTable:threats,
          roundNumber:round+rounds,environmentalDotPercent:hazard ? rules.EVENT_DOT_PERCENT : undefined,
          summonPool:pool.map(s => ({...s,activeEffects:[]})),
        });
        rounds++;
        for (const pr of result.participantResults) {
          const p = party[pr.playerId];
          Object.assign(p,{hp:pr.hpAfter,stamina:pr.staminaAfter,mana:pr.manaAfter,templateRound:pr.templateRoundAfter,
            activeEffects:pr.activeEffectsAfter});
          for (const used of pr.potionsConsumed) {
            p.availablePotions.splice(p.availablePotions.findIndex(x => x.templateId === used.templateId),1);
          }
          dealt[pr.playerId] = (dealt[pr.playerId] ?? 0)+pr.damageDealt;
          healed[pr.playerId] = (healed[pr.playerId] ?? 0)+pr.healingDone;
        }
        assert.equal(result.roundLog.phases.outcome.roomCleared,result.roomCleared);
        assert.equal(result.roundLog.phases.outcome.wipe,result.allPlayersDead);
        mobs = result.mobsAfter;
        threats = result.threatTableAfter;
        logs.push(stored(result.roundLog));
        if (result.roomCleared || result.allPlayersDead) break;
      }
    } finally {
      Math.random = random;
    }

    const plain = x => x === 0 ? 0 : x;
    return {request:words.join('\t'),rounds,seed:cursor,logs,
      foes:mobs.map(m => ({id:native(theme,m),hp:m.hp,effects:stored(m.activeEffects),
        phase:m.phaseTemplates ? phases(theme).findIndex(p => JSON.stringify(p) === JSON.stringify(m.actionTemplate))+1 : 1})),
      members:party.map((p,i) => ({cap:p.maxHp,low:p.stats.damageMin,high:p.stats.damageMax,defence:p.stats.defence,
        magicDefence:p.stats.magicDefence,maxStamina:p.maxStamina,maxMana:p.maxMana,hp:p.hp,
        // Whole columns hold both pools, and nothing holds the timer of a taunt.
        stamina:Math.trunc(p.stamina),mana:Math.trunc(p.mana),
        threat:plain(threats.find(e => e.playerId === p.playerId)?.threat ?? members[i].threat),taunt:0,turn:p.templateRound,
        dealt:dealt[i] ?? 0,healed:plain(healed[i] ?? 0),
        stock:potions.map((_,index) => p.availablePotions.filter(x => x.templateId === drinks[index].id).length),
        effects:stored(p.activeEffects)}))};
  }

  // A native reply in the terms of the original. Every line of its log becomes the
  // entry that the original writes, so both can be compared as a whole.
  function read(reply,{theme:t,round = 1,members}) {
    const theme = themes[t], fields = reply.split('\t');
    assert.equal(fields.shift(),'OK',reply);
    const number = () => {
      const raw = fields.shift();
      assert.match(raw ?? '',/^-?\d+$/);
      return Number(raw);
    };
    const real = () => {
      const view = new DataView(new ArrayBuffer(8));
      view.setBigUint64(0,BigInt(fields.shift()));
      return view.getFloat64(0);
    };
    const list = make => Array.from({length:number()},make);
    const effects = () => list(() => effect([number(),number(),number()]));
    const result = {rounds:number(),seed:number()};
    result.foes = list(() => ({id:number(),hp:number(),phase:number(),effects:effects()}));
    result.members = members.map(() => ({cap:number(),low:number(),high:number(),defence:number(),magicDefence:number(),
      maxStamina:number(),maxMana:number(),hp:number(),stamina:real(),mana:real(),threat:number()/2,taunt:number(),
      turn:number(),dealt:number(),healed:number(),stock:potions.map(number),effects:effects()}));
    const lines = list(() => ({kind:number(),who:number(),what:number(),whom:number(),amount:number(),rolled:number(),
      word:number(),score:number(),avoid:number(),mark:number(),chance:real()}));
    assert.equal(fields.length,0);

    const foe = id => ({mobId:original(id),mobName:rows(theme)[id % 8].name});
    const player = i => ({playerId:String(i),username:`P${i}`});
    const act = (index,prefix = 'action') => ({[prefix+'Id']:actions[index].id,[prefix+'Label']:actions[index].name});
    const deed = index => ({actionId:deeds[index],actionLabel:registry[deeds[index]].name});
    const heal = (who,whom,actionLabel,amountHealed) => ({...player(who),actionLabel,amountHealed,
      targetPlayerId:String(whom),targetUsername:`P${whom}`});
    const fresh = round => ({round,roomIndex:0,phases:{playerAttacks:[],defences:[],mobActions:[],healing:[],effectTicks:[],
      outcome:null},telegraphs:[]});
    result.logs = [];
    let log = fresh(round), cures = [], flask, move;
    const readers = {
      1:l => log.phases.playerAttacks.push({entryType:'exhausted',...player(l.who),...act(l.what,'intendedAction'),
        ...act(3,'fallbackAction'),reason:reasons[l.amount]}),
      2:l => log.phases.playerAttacks.push({entryType:'attack',...player(l.who),...act(l.what),targetMobId:original(l.whom),
        targetMobName:foe(l.whom).mobName,hitChance:l.chance,hitRollValue:l.word/2**32,attackerHitScore:l.score,
        defenderAvoidScore:l.avoid,staminaCost:actions[l.what].cost.stamina,manaCost:actions[l.what].cost.mana,
        hit:l.amount > 0,crit:l.mark === 1,...(l.amount > 0 ? {damageRoll:l.rolled,totalDamage:l.amount} : {})}),
      3:l => log.phases.defences.push({entryType:'defensive',...player(l.who),...act(l.what)}),
      4:l => log.phases.healing.push(heal(l.who,l.whom,actions[l.what].name,l.amount)),
      5:l => {
        const {type,value,duration} = drink(l.what);
        const gains = {buff_attack:['attackPercent'],buff_defence:['defence','magicDefence']}[type];
        const more = gains ? ` (${gains.map(stat => `${stat} +${value} (${duration} rds)`).join(', ')})` : '';
        flask = l;
        cures = [];
        log.phases.healing.push(heal(l.who,l.who,potions[l.what]+more,l.amount));
      },
      6:l => {
        assert.deepEqual([l.who,9],[flask.who,flask.what]);
        const entry = log.phases.healing.at(-1);
        cures.push(`${l.amount}x ${nature(l.what).name}`);
        entry.actionLabel = `${potions[9]} (cleanse ${cures.join(', ')})`;
      },
      7:l => {
        move = l;
        log.phases.mobActions.push({...foe(l.who),...(l.what === 28 ? {actionId:'pinned',actionLabel:'Pinned'} :
          deed(l.what)),targetMode:l.mark & 1 ? 'aoe' : 'single_target',wasTelegraphed:l.mark >= 2,targets:[]});
      },
      8:l => {
        const blocked = l.mark === 1, dodged = l.mark === 2, drawn = !blocked && !registry[deeds[l.what]].alwaysHits;
        assert.deepEqual([l.who,l.what],[move.who,move.what]);
        log.phases.mobActions.at(-1).targets.push({...player(l.whom),damageTaken:l.amount,blocked,dodged,
          knockedOut:l.mark === 3,...(drawn ? {hitChance:l.chance,hitRollValue:l.word/2**32} : {}),mobHitScore:l.score,
          playerAvoidScore:l.avoid,...(blocked || dodged ? {} : {damageRoll:l.rolled})});
      },
      9:l => tick('mob',l,original(l.who),foe(l.who).mobName),
      10:l => tick('player',l,String(l.who),`P${l.who}`),
      11:l => log.telegraphs.push({...foe(l.who),...deed(l.what),targetMode:'aoe',
        warningText:`${foe(l.who).mobName} is preparing ${registry[deeds[l.what]].name}!`}),
      12:l => {
        log.phases.outcome = {mobsAlive:l.who,mobsKilled:l.what,playersAlive:l.whom,playersKnockedOut:l.amount,
          roomCleared:l.who === 0,wipe:l.whom === 0};
        result.logs.push(log);
        log = fresh(log.round+1);
      },
    };
    function tick(targetType,l,targetId,targetName) {
      const e = effect([l.what,1,1]);
      log.phases.effectTicks.push({targetType,targetId,targetName,effectName:e.name,damage:l.amount,
        damageType:e.dotDamageType ?? 'magic',...(e.sourceScalingStat ? {sourceScalingStat:e.sourceScalingStat} : {}),
        hpAfter:l.rolled});
    }
    // The chance belongs to both scores, and fields that no entry shows are zero.
    const scores = ['word','score','avoid'], alone = ['whom','rolled','mark',...scores];
    const unused = {1:alone,2:[],3:['amount',...alone],4:['rolled','mark',...scores],5:alone,6:alone,
      7:['whom','amount','rolled',...scores],8:[],9:['whom','mark',...scores],10:['whom','mark',...scores],
      11:['amount',...alone],12:['rolled','mark',...scores]};
    for (const l of lines) {
      const missed = l.amount === 0 && (l.kind === 2 || l.kind === 8);
      const sure = l.kind === 8 && (l.mark === 1 || registry[deeds[l.what]].alwaysHits);
      const blank = [...unused[l.kind],...(missed ? ['rolled'] : []),...(sure ? ['word'] : [])];
      assert.deepEqual(blank.filter(name => l[name] !== 0),[]);
      assert.ok(l.mark <= (l.kind === 2 ? 1 : 3),'a mark that no entry shows');
      assert.equal(l.chance,src.calculateHitChance('pve_expedition',l.score,l.avoid).hitChance);
      readers[l.kind](l);
    }
    assert.equal(result.logs.length,result.rounds);
    assert.deepEqual(log,fresh(log.round));
    return result;
  }

  return {kit,actions,themes,rows,patterns,deeds,origins,pack,play,read,effect,slot,phases,drinks,src};
}
