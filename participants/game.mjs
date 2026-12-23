import { actions,helpers } from '../measure/combat.mjs';
import { condition,descriptor,effect } from '../actions/game.mjs';

export const fallback = actions.DEFEND_FALLBACK;
export const fields = ['actionId','wasExhausted','actionDef','intendedActionId','intendedActionDef',
  'exhaustedReason','alternateActionDef'];
const reasons = [null,'stamina','mana','stamina_and_mana','invalid_action'];
const name = id => id===1 ? 'defend' : 'action'+id;
const code = id => id==='defend' ? 1 : Number(id.slice(6));

export function prepare(rows) {
  const people = [],states = [];
  for (const [i,member] of rows.entries()) {
    const {stats,old,slots,effects} = member;
    const [templateRound,hp,maxHp,stamina,maxStamina,mana,maxMana] = stats;
    const playerId = 'P'+i;
    const actionDefinitions = {};
    const template = slots.map(([kind,resource,threshold,id,ak,as,am,then,bk,bs,bm],j)=>{
      if (ak) actionDefinitions[name(id)] = descriptor(name(id),ak,as,am);
      if (then && bk) actionDefinitions[name(then)] = descriptor(name(then),bk,bs,bm);
      const slot = {actionId:name(id),condition:condition(kind,resource,threshold),
        thenActionId:then ? name(then) : undefined,sortOrder:slots.length-j};
      if ((j+i)%2) slot.id = 'preexisting-'+j;
      return slot;
    });
    const activeEffects = effects.map(mask=>{
      const {name,stat,modifier,remainingRounds,resolvedDamagePerRound,dotDamageType} = effect(mask);
      return {name,stat,modifier,roundsRemaining:remainingRounds,damagePerRound:resolvedDamagePerRound,dotDamageType};
    });
    people.push({playerId,maxHp,maxStamina,maxMana,template,activeEffects,actionDefinitions});
    states.push({playerId,hp,stamina,mana,templateRound,damageTaken:81,
      actionId:name(old[0]),wasExhausted:old[1],actionDef:{id:name(old[2])},
      intendedActionId:name(old[3]),intendedActionDef:{id:name(old[4])},
      exhaustedReason:reasons[old[5]]??old[5],alternateActionDef:old[6]?{id:name(old[6])}:null});
  }
  return {people,states};
}

// Both benchmark and untimed fixture use the real party helper.
export function assign({people,states},output,start=0) {
  helpers.resolveParticipantActions(people,states);
  output[start++] = states.length;
  for (const s of states) {
    output[start++] = code(s.actionId);
    output[start++] = +s.wasExhausted;
    output[start++] = code(s.actionDef.id);
    output[start++] = code(s.intendedActionId);
    output[start++] = code(s.intendedActionDef.id);
    output[start++] = typeof s.exhaustedReason==='number'?s.exhaustedReason:reasons.indexOf(s.exhaustedReason);
    output[start++] = s.alternateActionDef ? code(s.alternateActionDef.id) : 0;
  }
}
