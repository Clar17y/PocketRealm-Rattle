import assert from 'node:assert/strict';
import { prepare, resolveSupportiveActions } from '../support/game.mjs';

// The original support fixture starts with fresh state. These records can
// also carry a previous target or a signed amount from an earlier call.
export function run(rows) {
  const {participants,states,table,entries} = prepare(rows);
  for (const [i,r] of rows.entries()) {
    states[i].healTargetPlayerId = r[9] ? String(r[9]) : null;
    states[i].healingDone = r[10] - r[11];
  }
  // The game searches the threat table by identity, independently of party order.
  table.reverse();
  resolveSupportiveActions(participants,states,table);
  const output = [rows.length];
  let total = 0;
  for (const [i,r] of rows.entries()) {
    const s = states[i];
    const active = r[0] > 0 && r[2] && (r[3] === 1 || r[3] === 2);
    const half = 2*entries[i].threat;
    const target = Number(s.healTargetPlayerId ?? 0);
    if (!active) assert.equal(s.healingDone, r[10]-r[11]);
    if (!active || r[3] === 1) assert.equal(target,r[9]);
    if (active) total += s.healingDone;
    assert.equal(s.hp > 0,r[0] > 0);
    assert.equal(entries[i].tauntRoundsRemaining,2);
    assert.equal(half,r[8]+(active && r[7] ? s.healingDone : 0));
    output.push(s.hp,target,Math.max(0,s.healingDone),Math.max(0,-s.healingDone),
      Math.max(0,half),Math.max(0,-half));
  }
  assert.equal(total,states.reduce((sum,s,i)=>sum+s.hp-rows[i][0],0));
  return output;
}
