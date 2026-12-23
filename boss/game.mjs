import { resolveBossRound, BASE_ACTION_DEFINITIONS as player, BOSS_ACTION_DEFINITIONS as actions }
  from '../measure/combat.mjs';

export const moves = ['defend','normal_attack','fire_bolt','piercing_shot','counter','ward','heal_ally',
  'minor_heal','taunt','fortify','rally','missing','death_mark','use_hp_potion'];
export const replies = ['boss_physical_attack','boss_magic_attack','boss_earthquake','boss_arcane_storm',
  'boss_weaken','boss_smoke_bomb','boss_heal_self','boss_rest','absent'];
export const width = 18;
export const header = 10;
const shape = {attack:10,accuracy:10,defence:0,magicDefence:0,dodge:0,evasion:0,damageMin:1,damageMax:1000,
  speed:0,damageType:'physical',critChance:0,critDamage:0};

export function prepare(round,hp,code,raw,rows) {
  const boss = {hp,maxHp:10000,stats:{...shape,hp,maxHp:10000,dodge:6,defence:20,magicDefence:50,damageMax:100},
    template:[{actionId:replies[code],targetMode:[2,3,5].includes(code)?'aoe':'single_target'}],
    actionDefinitions:actions,roundNumber:round,activeEffects:[{name:'probe',stat:'hp',modifier:0,roundsRemaining:3}]};
  const participants = rows.map(([life,stamina,mana,choice,defence,magicDefence,magic,manual],i)=>({
    playerId:String(i+1),hp:life,maxHp:1000,stamina,maxStamina:100,mana,maxMana:100,
    staminaRegenPerRound:10,manaRegenPerRound:5,templateRound:round,
    stats:{...shape,hp:life,maxHp:1000,defence,magicDefence,damageType:magic?'magic':'physical'},
    template:[{actionId:moves[choice],sortOrder:0}],actionDefinitions:player,activeEffects:[],
    healTargetPlayerId:manual ? String(manual) : null,
  }));
  const threatTable = participants.map(p=>({playerId:p.playerId,threat:0,tauntRoundsRemaining:0}));
  return {input:{boss,participants,threatTable},rows,raw};
}

export function project(group,out,start=0,audit=false) {
  const {input,rows,raw} = group;
  for (let i=0;i<rows.length;i++) {
    input.participants[i].activeEffects.length = 0;
    input.threatTable[i].threat = rows[i][8]/2;
    input.threatTable[i].tauntRoundsRemaining = rows[i][9];
  }
  let die=0, chance=0, damage=0, crit=0, reply=0;
  const result = resolveBossRound(input,{
    rollD20() { return rows[die++][10]; },
    rollHit() { chance++; return rows[die-1][11]; },
    rollDamage(low,high) {
      if (high===1000) { damage++; return rows[die-1][12]; }
      if (low!==1 || high!==100) throw Error('Unexpected damage bounds');
      reply++;
      return raw;
    },
    rollCrit() { crit++; return Boolean(rows[die-1][13]); },
  });
  const targets = result.bossTargetPlayerIds;
  let at = start;
  out[at++] = rows.length;
  out[at++] = result.bossHpAfter;
  out[at++] = +result.bossDefeated;
  out[at++] = +result.allPlayersDead;
  out[at++] = targets.length;
  out[at++] = die;
  out[at++] = chance;
  out[at++] = damage;
  out[at++] = crit;
  out[at++] = reply;
  for (let i=0;i<rows.length;i++) {
    const p = result.participantResults[i];
    const t = result.threatTableAfter[i];
    const effects = input.participants[i].activeEffects;
    let added = 0;
    for (const effect of effects) added += effect.modifier;
    out[at++] = moves.indexOf(p.actionId);
    out[at++] = +p.wasExhausted;
    out[at++] = +p.hit;
    out[at++] = +p.isCritical;
    out[at++] = p.damageDealt;
    out[at++] = p.healingDone;
    out[at++] = p.damageTaken;
    out[at++] = p.damageAbsorbed;
    out[at++] = p.hpAfter;
    out[at++] = p.staminaAfter;
    out[at++] = p.manaAfter;
    out[at++] = p.templateRoundAfter;
    out[at++] = +p.isDead;
    out[at++] = t.threat*2;
    out[at++] = t.tauntRoundsRemaining;
    out[at++] = +targets.includes(p.playerId);
    out[at++] = effects.length;
    out[at++] = added;
  }
  if (audit) return result;
}
