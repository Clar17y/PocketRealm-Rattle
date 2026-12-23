// A single resource point can replace automatic Defend with a channeled action.
import assert from 'node:assert/strict';
import { fighter, play, fields } from '../duel/game.mjs';
import { grid } from '../measure/grid.mjs';

const output = grid('ordered/battle/threshold');
// Equal dice and B's speed advantage put B first. Both attacks get a natural 20,
// the unique damage in their range, and a noncritical roll.
const tape = [500,500,950,0,50,950,0,50,...Array(794).fill(500)];
const result = {rows:0, rounds:0, draws:0, byAction:{}};

for (const [action, resource, code, cost] of [
  ['devastating_blow',1,6,35], ['minor_heal',2,5,20],
]) {
  const group = {pairs:0, bothWin:0, bothLose:0, lostWithMore:0, wonWithMore:0, byDamage:[]};
  for (let d = 1; d <= 60; d++) {
    let lost = 0;
    for (let hp = 1; hp <= 100; hp++) {
      const b = [1,100,100,1,0,0,d,d,1,0];
      const pair = [];
      for (const n of [cost-1,cost]) {
        const a = [hp,100,100,0,0,0,1,1,code,1];
        a[resource] = n;
        const row = new Array(4 + 100 * fields);
        const game = play(fighter('A',a),fighter('B',b),tape,row,0,true);
        row.length = 4 + fields * row[1];
        assert.equal(game.log[0].actor, 'combatantB');
        assert.equal(row[4], n === cost ? code : 0);
        assert.equal(row[5], 1);
        assert.ok(row[0] === 1 || row[0] === 2);
        assert.ok(row[1] === 1 || row[1] === 2);
        assert.ok(row.every(v=>Number.isSafeInteger(v) && v>=0));
        assert.equal(row[3], game.damageByScalingStat.melee);
        const id = output.write([...a,...b,...tape],row);
        result.rounds += row[1];
        result.draws += row[2];
        pair.push({id, resource:n, record:row});
      }
      const before = pair[0].record[0], after = pair[1].record[0];
      group.pairs++;
      if (before === after) {
        if (before === 1) group.bothWin++;
        else group.bothLose++;
      } else if (before === 1) {
        group.lostWithMore++;
        lost++;
      } else group.wonWithMore++;
      if (d === 10 && hp === 10) group.example = {hp, damage:d, pair};
    }
    group.byDamage.push(lost);
  }
  result.byAction[action] = group;
}
result.rows = output.close();
assert.equal(result.rows,24000);
console.log(JSON.stringify(result,null,2));
