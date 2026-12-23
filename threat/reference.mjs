import assert from 'node:assert/strict';
import { generator, grid } from '../measure/grid.mjs';
import { step } from './game.mjs';
import { probes } from './boss.mjs';

const four = grid('ordered/threat/party'), other = grid('ordered/threat/table');
const random = generator(20261222);
const max = 0xffffffff;
const summary = { checksum:0, duplicates:0, missing:0, nullTargets:0, refreshing:0, oddHeals:0,
  expired:0, switchedAfterAction:0, switchedOnTick:0, aboveU32:0, nonIntegral:0 };
const replay = probes();
const players = { A:1, B:2 };
const linked = [];
let total = 0;

function write(grid, actor, code, amount, rows) {
  const result = step(actor, code, amount, rows);
  const input = [actor,code,amount,rows.length,...rows.flat()];
  const index = grid.write(input,result);
  if (grid === four) {
    total = index;
    const ids = rows.map(r => r[0]);
    const pos = ids.indexOf(actor);
    if (new Set(ids).size < ids.length) summary.duplicates++;
    if (code && pos < 0) summary.missing++;
    if (pos >= 0 && code === 3 && rows[pos][2] > 0) summary.refreshing++;
    if (pos >= 0 && code === 2 && amount%2) summary.oddHeals++;
    if (result.slice(0,3).includes(0)) summary.nullTargets++;
    if (result[0] !== result[1]) summary.switchedAfterAction++;
    if (result[1] !== result[2]) summary.switchedOnTick++;
    for (let j = 0; j < 4; j++) {
      const [half,timer,ticked,left] = result.slice(3+4*j,7+4*j);
      summary.expired += Number(timer === 1);
      summary.aboveU32 += Number(half > max);
      summary.nonIntegral += half%2;
      assert.equal(left, Math.max(0,timer-1));
      assert.equal(ticked, Math.max(0,half-(timer === 1 ? 1000 : 0)));
    }
    for (const field of result) summary.checksum += field;
  }
  return result;
}

// Feed the isolated resolver's action sequence through the numeric interface.
// A and B use stable code 1 and 2. The defender contributes no new threat.
for (const key of ['retained','rebuilt','refreshed','refreshedRebuilt']) {
  const rebuild = key === 'rebuilt' || key === 'refreshedRebuilt';
  const repeat = key.startsWith('refreshed');
  let rows = [[1,0,0,7],[2,1500,0,7]];
  for (let i = 0; i < 4; i++) {
    if (rebuild) rows = rows.map(([id,half]) => [id,half,0,7]);
    const taunt = i === 0 || (i === 1 && repeat);
    const result = write(other, 1, taunt ? 3 : 0, taunt ? 2 : 0, rows);
    const observed = replay[key][i];
    assert.equal(result[1],players[observed.target]);
    assert.equal(result[5],2*observed.score);
    assert.equal(result[6],observed.timer);
    rows = rows.map(([id],j) => [id,result[5+4*j],result[6+4*j],7]);
    linked.push(result[1]);
  }
}
const oddHeal = write(other,1,2,1,[[1,0,0,7],[2,0,0,7]]);
assert.equal(replay.oddHeal.healed,1);
assert.equal(oddHeal[5],replay.oddHeal.score*2);
assert.equal(oddHeal[1],players[replay.oddHeal.target]);
assert.deepEqual(linked,[1,1,2,2, 1,2,2,2, 1,1,1,2, 1,1,1,1]);

// Fixed four-row sample includes ties, first-match duplicates, absent actors,
// alive-set changes and large values as well as rolling state.
write(four,1,3,0,[[1,0,2,7],[1,2,0,7],[2,1001,0,7],[3,1,0,0]]);
write(four,1,1,max,[[1,max,0,7],[2,1,1,7],[3,2,0,7],[4,3,0,7]]);
for (const actor of [1,2,5]) for (const action of [0,1,2,3])
for (const amount of [0,1,2,3,499,500,1000,max])
for (const timer of [0,1,2,max]) for (const h of [0,1,999,1000,1001,2000,max])
for (const duplicate of [0,1]) for (let live = 0; live < 8; live++) {
  write(four,actor,action,amount,[[1,h,timer,live],[duplicate ? 1 : 2,1000,1,7-live],
    [3,h,timer,live],[4,1000,0,live]]);
}
const directed = total;
while (total < 100000) {
  const rows = Array.from({length:4},(_,j) => [j+1,random()%5001,random()%4,random()%8]);
  const action = random()%4;
  write(four,1+random()%5,action,action === 3 ? random()%4 : random()%3000,rows);
}
assert.equal(four.close(),100000);
assert.ok(Number.isSafeInteger(summary.checksum));
for (let i = 0; i < 8192; i++) {
  const n = i === 8191 ? 4096 : i%33;
  const rows = Array.from({length:n},(_,j) => [i%2 ? j+1 : random()%9+1,random(),random()%5,random()%8]);
  write(other,i%3 ? 1+random()%(n+1) : max,random()%4,random(),rows);
}
console.log(JSON.stringify({party:total, directed, table:other.close(), ...summary, replay},null,2));
