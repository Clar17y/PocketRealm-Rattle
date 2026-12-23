import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { database, pinned, shared, stub } from '../inventory/pinned.mjs';
import { barrel, calculator, xp } from './game.mjs';

const folder = 'apps/api/src/services/';
const grants = [folder+'xpService.ts','75d55de977d0e104ddaf632159273cceb96a2ea6d288fa69509b9753c0a61c2c'];
const moduleUrl = path => JSON.stringify(new URL('../game/'+path[0],import.meta.url).href);
const blocked = names => stub(names.split(' ').map(name=>
  'export function '+name+'(){throw Error("Unrelated service called")}').join('\n'));
const unused = {
  './lootService':'rollAndGrantLootWithCapacity',
  '../utils/routeHelpers.js':'recordBestiaryKill',
  './guildService':'addGuildXp getPlayerGuildId',
  './progressService':'trackProgress',
  './guildUpgradeService':'getPlayerGuildModifiers',
  './combatLogMapper':'mapTemplateCombatLog',
  './combatStatsService':'getMainHandAttackSkill getSkillLevel buildPerActionScaling',
  './equipmentService':'getEquipmentStats',
  './attributesService':'getPlayerProgressionState',
  './combatTemplateService':'getActiveTemplate',
  './resourceService':'getResourceState',
  './skillPointService':'getSkillPoints',
  './potionService':'buildPotionPool templateHasPotionActions',
};

const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)),{
  shared,calculator,grants,
  buff:[folder+'buffService.ts','8d66a9e5ce24e4fee942f06a1a4a96cc770eebc857380529902ab42c4194018e'],
  split:[folder+'combatOrchestrationService.ts','190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
},{
  ...Object.fromEntries(Object.entries(unused).map(([name,names])=>[name,blocked(names)])),
  '@pocketrealm/database':database, '@pocketrealm/shared':barrel,
  '@pocketrealm/shared/constants/combatActionDefinitions':blocked('ALWAYS_AVAILABLE_ACTION_IDS BASE_ACTION_DEFINITIONS'),
  '@pocketrealm/game-engine':stub('export * from '+moduleUrl(calculator)+
    ';export function buildPlayerCombatStats(){throw Error("Unexpected combat preparation")}'),
  './buffService':'buff',
  // The splitter passes an undefined time. Inject a deterministic clock only.
  './xpService':stub('import {grantSkillXp as grant} from '+moduleUrl(grants)+
    '; export const grantSkillXp=(id,type,raw,now,boost)=>grant(id,type,raw,now??new Date(5000),boost);'),
});
const {grantSkillXp} = await import(source.urls.grants);
const {splitAndGrantXp} = await import(source.urls.split);
const {prisma} = await import(database);
source.close();

function store(initial,uses,shop) {
  const skills = new Map(initial.map(s=>[s.type,{xp:0n,level:1,dailyXpGained:s.balance,lastXpResetAt:new Date(s.anchor)}]));
  const player = {characterXp:0n,characterLevel:1,attributePoints:0};
  let left = uses;
  const log = [];
  prisma.$transaction = async fn=>{
    const calls = [];
    const before = left;
    const result = await fn({
      async $queryRaw(sql,id) {
        assert.equal(id,'fixture');
        assert.match(sql.join('?'),/FOR UPDATE/);
        calls.push('lock');
      },
      playerBuff:{
        async findUnique({where}) {
          assert.deepEqual(where.playerId_buffType,{playerId:'fixture',buffType:'xp_boost'});
          calls.push('lookup');
          return left ? {id:'boost',bonusValue:shop/100} : null;
        },
        async update({where,data}) {
          assert.equal(where.id,'boost');
          assert.equal(data.remainingUses.decrement,1);
          assert.ok(left>0);
          calls.push('use');
          return {remainingUses:--left};
        },
        async delete({where}) {
          assert.equal(where.id,'boost');
          assert.equal(left,0);
          calls.push('delete');
        },
      },
      playerSkill:{
        async findUnique({where}) {return {...skills.get(where.playerId_skillType.skillType)};},
        async update({where,data}) {
          calls.push('skill');
          Object.assign(skills.get(where.playerId_skillType.skillType),data);
        },
      },
      player:{
        async findUnique(){return {...player};},
        async update({data}) {
          calls.push('player');
          player.characterXp += data.characterXp.increment;
          player.characterLevel = data.characterLevel;
          player.attributePoints += data.attributePoints?.increment??0;
        },
      },
    });
    const expected = ['lock','lookup'];
    if (before) expected.push('use');
    if (before===1) expected.push('delete');
    assert.deepEqual(calls,[...expected,'skill','player']);
    const skill = skills.get(result.skillType);
    assert.equal(skill.xp,BigInt(result.newTotalXp));
    assert.equal(skill.dailyXpGained,result.newDailyXpGained);
    assert.equal(player.characterXp,BigInt(result.characterXpAfter));
    log.push({skill:result.skillType,raw:result.xpResult.xpGained,base:result.xpResult.xpAfterEfficiency,
      credited:result.boostedXpAfterEfficiency,character:result.characterXpGain,
      anchor:skill.lastXpResetAt.getTime(),balance:skill.dailyXpGained,spent:before-left,remaining:left});
    return result;
  };
  return {skills,log};
}

export async function sequence(input) {
  const {a,b,guild,shop,uses,events} = input;
  const {skills,log} = store([a,b],uses,shop);
  const out = [xp.getWindowsPerDay(),xp.getWindowCap(a.type),xp.getWindowCap(b.type),events.length];
  for (const {which,now,raw} of events) {
    const type = which ? b.type : a.type;
    const before = skills.get(type).lastXpResetAt;
    const r = await grantSkillXp('fixture',type,raw,new Date(now),guild/100);
    const s = log.at(-1);
    out.push(Number(xp.shouldResetWindowCap(before,new Date(now))),s.anchor,s.balance,
      s.base,s.credited,s.character,Number(r.xpResult.atDailyCap),s.spent,s.remaining,r.xpResult.efficiency);
  }
  for (const k of [a,b]) {
    const s = skills.get(k.type);
    out.push(s.lastXpResetAt.getTime(),s.dailyXpGained);
  }
  out.push(log.at(-1)?.remaining??uses);
  return {out,log};
}

export async function split(total,uses,capped,damage) {
  const initial = ['melee','ranged','magic'].map(type=>({type,anchor:0,balance:capped.includes(type)?7000:0}));
  const {log} = store(initial,uses,10);
  await splitAndGrantXp('fixture',total,'melee',damage,undefined,0);
  return log;
}
