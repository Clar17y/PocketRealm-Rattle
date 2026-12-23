import { helpers } from '../measure/combat.mjs';
export const {resolveSupportiveActions} = helpers;

const types = [null,'heal_self','heal_ally','buff'];

// IDs are decimal one-based positions. Real callers resolve player identity.
export function prepare(rows) {
  const participants = [], states = [], entries = [], table = [];
  for (const [i,[hp,maxHp,supportive,kind,manual,flat,fraction,matched,prior]] of rows.entries()) {
    const playerId = String(i+1);
    participants.push({playerId,maxHp,healTargetPlayerId:manual ? String(manual) : null});
    const actionDef = kind ? {actionType:types[kind],category:supportive ? 'supportive':'offensive',
      healFlat:flat,healPercent:fraction} : null;
    states.push({playerId,hp,healingDone:0,healTargetPlayerId:null,actionDef});
    const entry = {playerId,threat:prior/2,tauntRoundsRemaining:2};
    entries.push(entry);
    if (matched) table.push(entry);
  }
  return {rows,participants,states,entries,table};
}

export function project(group,output,offset) {
  const {rows,participants,states,entries,table} = group;
  for (let i=0;i<rows.length;i++) {
    states[i].hp = rows[i][0];
    states[i].healingDone = 0;
    states[i].healTargetPlayerId = null;
    entries[i].threat = rows[i][8]/2;
  }
  resolveSupportiveActions(participants,states,table);
  output[offset++] = rows.length;
  for (let i=0;i<rows.length;i++) {
    const s = states[i], half = entries[i].threat*2;
    output[offset++] = s.hp;
    output[offset++] = Number(s.healTargetPlayerId??0);
    output[offset++] = Math.max(0,s.healingDone);
    output[offset++] = Math.max(0,-s.healingDone);
    output[offset++] = Math.max(0,half);
    output[offset++] = Math.max(0,-half);
  }
}
