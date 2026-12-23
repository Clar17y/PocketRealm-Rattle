import { runTemplateCombat,BASE_ACTION_DEFINITIONS } from '../measure/combat.mjs';

export const actions = ['defend','normal_attack','fire_bolt','counter','ward','minor_heal',
  'devastating_blow','life_drain','venomous_strike','regeneration','fortify','piercing_shot',
  'missing','use_hp_potion','use_stamina_potion'];
export const outcomes = ['unused','victory','defeat','draw'];
export const fields = 14;

export function fighter(id,row) {
  const [hp,stamina,mana,speed,defence,magicDefence,damageMin,damageMax,first,second] = row;
  return {id,name:id,stats:{hp,maxHp:100,speed,defence,magicDefence,damageMin,damageMax,attack:20,
    accuracy:10,dodge:7,evasion:0,damageType:'physical',critChance:0,critDamage:0},
    stamina,maxStamina:100,staminaRegenPerRound:10,mana,maxMana:100,manaRegenPerRound:5,
    template:[first,second].map((k,i)=>({id:'s'+i,sortOrder:i,actionId:actions[k]})),
    actionDefinitions:BASE_ACTION_DEFINITIONS};
}

// Record the observable per-round fields, including the final post-action
// resources which can differ from the snapshots in a lethal hit's log.
export function play(a,b,tape,out,start=0,audit=false) {
  let used = 0;
  const original = Math.random;
  let r;
  try {
    Math.random = () => {
      if (used===tape.length) throw Error('Draw tape exhausted');
      return tape[used++]/1000;
    };
    r = runTemplateCombat(a,b);
  } finally {
    Math.random = original;
  }
  out[start] = outcomes.indexOf(r.outcome);
  out[start+1] = r.totalRounds;
  out[start+2] = used;
  out[start+3] = r.damageByScalingStat.melee;
  const offset = start+4;
  out.fill(0,offset,offset+fields*r.totalRounds);
  for (const entry of r.log) {
    const i = offset+fields*(entry.round-1);
    const side = entry.actor==='combatantA' ? 0 : 1;
    if (entry.combatantAAction) {
      out[i] = actions.indexOf(entry.combatantAAction);
      out[i+1] = actions.indexOf(entry.combatantBAction);
      out[i+2+side] = 1;
    }
    out[i+4+side] += entry.damage??0;
    out[i+6+side] += (entry.healAmount??0)+(entry.leechHeal??0);
    out[i+8] = entry.combatantAHpAfter;
    out[i+9] = entry.combatantBHpAfter;
    out[i+10] = entry.combatantAStaminaAfter;
    out[i+11] = entry.combatantBStaminaAfter;
    out[i+12] = entry.combatantAManaAfter;
    out[i+13] = entry.combatantBManaAfter;
  }
  const last = offset+fields*(r.totalRounds-1)+8;
  out[last] = r.combatantAHpRemaining;
  out[last+1] = r.combatantBHpRemaining;
  out[last+2] = r.combatantAStaminaRemaining;
  out[last+3] = r.combatantBStaminaRemaining;
  out[last+4] = r.combatantAManaRemaining;
  out[last+5] = r.combatantBManaRemaining;
  if (audit) return r;
}
