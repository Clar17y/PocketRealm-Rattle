// Connect positional handles to the original expedition resolver and project its logs.
import { BASE_ACTION_DEFINITIONS } from '../measure/combat.mjs';
import { resolveRaidRound } from '../measure/party.mjs';

export const actions = ['defend','normal_attack',null,null,'counter','ward','heal_ally','minor_heal',
  'taunt',null,null,'missing'];
export const codes = actions.flatMap((name,i)=>name?[i]:[]);
const handle = id => id ? Number(id.slice(1)) : 0;
const stats = (hp,defence) => ({hp,maxHp:1000,attack:20,accuracy:3,defence,magicDefence:0,
  dodge:0,evasion:0,damageMin:1,damageMax:1024,speed:0,critChance:0,critDamage:0,damageType:'physical'});

function effects(flag,kind,burn) {
  const list = [];
  if (flag) list.push({name:kind,stat:kind,modifier:0,roundsRemaining:1});
  if (burn) list.push({name:'Burn',stat:'hp',modifier:0,damagePerRound:burn,
    dotDamageType:'magic',roundsRemaining:1});
  return list;
}

export function prepare(turn,players,enemies,tape) {
  const participants = players.map(([hp,stamina,mana,k,armour,target,heal,,,root,burn],i)=>({
    playerId:'p'+(i+1),hp,maxHp:1000,stamina,mana,maxStamina:100,maxMana:100,
    staminaRegenPerRound:10,manaRegenPerRound:5,templateRound:turn,stats:stats(hp,armour),
    template:[{sortOrder:0, actionId:actions[k]}],actionDefinitions:BASE_ACTION_DEFINITIONS,
    activeEffects:effects(root,'rooted',burn),availablePotions:[],
    targetMobId:target?'m'+target:null,healTargetPlayerId:heal?'p'+heal:null,
  }));
  const mobs = enemies.map(([hp,armour,magic,pinned,burn],i)=>({
    id:'m'+(i+1),mobTemplateId:'mob',name:'Probe',prefix:null,hp,maxHp:1000,stats:stats(hp,armour),
    actionTemplate:[{actionId:magic?'boss_magic_attack':'boss_physical_attack',targetMode:'single_target'}],
    activeEffects:effects(pinned,'pinned',burn),
  }));
  const threatTable = participants.map(p=>({playerId:p.playerId,threat:0,tauntRoundsRemaining:0}));
  return {input:{roundNumber:turn,participants,mobs,threatTable},players,tape};
}

export function project(group,out,start=0,audit=false) {
  const {input,players,tape} = group;
  // The game mutates the shared threat entries and ages the mob effect objects.
  for (let i=0;i<players.length;i++) {
    const t = input.threatTable[i];
    t.threat=players[i][7]/2;
    t.tauntRoundsRemaining=players[i][8];
  }
  for (const mob of input.mobs) for (const effect of mob.activeEffects) effect.roundsRemaining=1;
  let used=0, raw=0, crit=0;
  const calls = audit?[]:null;
  const result = resolveRaidRound(input,{
    rollHitChance() {
      if (used>=tape.length) throw Error('No remaining hit draw');
      calls?.push('H');
      return tape[used++][0]/1000;
    },
    rollDamage(low,high) {
      if (low!==1 || high!==1024 || used===0) throw Error('Wrong damage range or cursor');
      raw++;
      calls?.push('D');
      return tape[used-1][1];
    },
    rollCrit(bonus) {
      if (bonus!==0 || used===0) throw Error('Wrong critical bonus or cursor');
      crit++;
      calls?.push('C');
      return Boolean(tape[used-1][2]);
    },
  });
  const phases = result.roundLog.phases;
  const n=players.length,m=input.mobs.length;
  const totals = phases.outcome;
  for (const word of [n,m,totals.playersAlive,totals.mobsAlive,totals.mobsKilled,
    +result.roomCleared,+result.allPlayersDead,used,raw,crit]) out[start++]=word;
  for (let i=0;i<n;i++) {
    const p = result.participantResults[i], t=result.threatTableAfter[i];
    const tick = phases.effectTicks.find(x=>x.targetType==='player' && x.targetId===p.playerId);
    const heal = phases.healing.find(x=>x.playerId===p.playerId);
    for (const word of [actions.indexOf(p.actionId),+p.wasExhausted,handle(p.targetMobId),+p.hit,+p.isCritical,
      p.damageDealt,p.healingDone,handle(heal?.targetPlayerId),p.damageTaken,tick?.damage??0,p.hpAfter,
      p.staminaAfter,p.manaAfter,p.templateRoundAfter,+p.isDead,t.threat*2,t.tauntRoundsRemaining]) {
      out[start++]=word;
    }
  }
  for (const mob of input.mobs) {
    const info = result.mobActionResults.find(x=>x.mobId===mob.id);
    const log = phases.mobActions.find(x=>x.mobId===mob.id);
    const target = log?.targets[0];
    const burn = phases.effectTicks.find(x=>x.targetType==='mob' && x.targetId===mob.id);
    const after = result.mobsAfter.find(x=>x.id===mob.id);
    const response = !info?0:info.actionId==='pinned'?1:!target?2:target.blocked?3:target.dodged?4:5;
    for (const word of [response,handle(target?.playerId),info?.damageDealt??0,burn?.damage??0,after?.hp??0]) {
      out[start++]=word;
    }
  }
  if (audit) return {result, calls:calls.join('')};
}
