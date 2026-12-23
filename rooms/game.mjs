import assert from 'node:assert/strict';
import { build, codes, positions, rosters } from '../expedition/game.mjs';

export const required = [18,26,36];
export const health = rosters.map(roster=>roster.map(x=>x.hp));

export function resolve(tier,theme,tape,handles) {
  const map = new Map();
  for (const [i,h] of handles.entries()) if (h) map.set(rosters[theme][i].key,String(h));
  const {rooms,used} = build(tier,theme,tape,map);
  const out = [rooms.length,used];
  for (const [i,room] of rooms.entries()) {
    assert.equal(room.roomIndex,i);
    const kind = codes.indexOf(room.roomType);
    assert.ok(kind>=0);
    assert.equal(room.environmentalDotPercent,kind===3?0.03:undefined);
    out.push(kind,room.mobs.length,Number(kind===3));
    for (const [j,mob] of room.mobs.entries()) {
      const code = positions[theme].get(mob.name);
      assert.equal(mob.id,'mob-'+i+'-'+j);
      assert.equal(mob.hp,mob.maxHp);
      assert.equal(mob.hp,health[theme][code]);
      assert.equal(mob.mobTemplateId,handles[code]?String(handles[code]):'');
      out.push(code,mob.hp,Number(mob.mobTemplateId));
    }
    for (let j=room.mobs.length;j<5;j++) out.push(8,0,0);
  }
  while (out.length<146) out.push(0xffffffff);
  return out;
}

// Only the first swap changes. Later swaps keep their current positions.
export function totals(theme,mask) {
  const tape = Array.from({length:15},(_,j)=>mask & (1<<j)?0.75:0.25);
  return [0,1,2,3].map(elite=>{
    const {rooms,used} = build(0,theme,[(elite+0.5)/4,0.875,0.875,...tape]);
    assert.equal(used,18);
    assert.equal(rooms[elite].roomType,'elite');
    let total = 0;
    for (const room of rooms) for (const m of room.mobs) total += m.hp;
    return total;
  });
}
