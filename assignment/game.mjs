import assert from 'node:assert/strict';
import { promotion } from '../roles/game.mjs';

// Nonconsecutive labels exercise the room identity carried through the game.
export function evaluate(lengths, chance, bossChance, rolls, promotionRoll) {
  const rooms = lengths.map((mobCount,i)=>({roomNumber:10+3*i,mobCount}));
  const labels = rooms.flatMap(r=>Array(r.mobCount).fill(r.roomNumber));
  const n = labels.length;
  assert.equal(rolls.length,n);
  let used = 0;
  const actual = promotion.assignEncounterRolesToRooms(rooms,{
    eliteChance:chance,miniBossChance:bossChance,
    rng() {
      const i = used++;
      if (i>n) throw Error('Unexpected extra draw');
      return i===n ? promotionRoll : rolls[i];
    },
  });
  assert.equal(used,n+Number(rooms.length>=3 && n>0));
  assert.deepEqual(actual.map(x=>x.room),labels);
  const codes = actual.map(x=>['trash','elite','mini_boss'].indexOf(x.role));
  assert.ok(codes.every(c=>c>=0));
  const split = n-(lengths.at(-1)??0);
  const count = list => list.filter(x=>x===1).length;
  return [used,count(codes.slice(0,split)),count(codes.slice(split)),codes.includes(2)?1:0,...codes];
}
