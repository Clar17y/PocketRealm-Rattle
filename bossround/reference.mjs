// Pair the two input orders at every whole-HP heal and half-unit threat gap.
import assert from 'node:assert/strict';
import { bits, grid } from '../measure/grid.mjs';
import { prepare, project } from '../boss/game.mjs';

const out = grid('ordered/bossround/order');
const result = {rows:0, pairs:0, changes:0, healerFirst:0, healerLast:0, examples:[]};

function sample(missing,gap,first) {
  const caster = [20,100,100,6,0,0,0,first?2:1,0,0,1,0.5,1,0];
  const ally = [1000-missing,100,100,0,0,0,0,0,gap,0,1,0.5,1,0];
  const rows = first ? [caster,ally] : [ally,caster];
  const record = [];
  const game = project(prepare(1,10000,0,100,rows), record, 0, true);
  const index = first?0:1;
  const a = game.participantResults[index], b = game.participantResults[1-index];
  assert.equal(a.healingDone,missing);
  assert.equal(game.threatTableAfter[index].threat,missing/2);
  assert.equal(game.threatTableAfter[1-index].threat,gap/2);
  assert.equal(game.bossTargetPlayerIds.length,1);
  const targeted = game.bossTargetPlayerIds[0]===a.playerId;
  assert.equal(a.isDead,targeted);
  assert.equal(a.damageTaken,targeted?100:0);
  assert.equal(b.damageTaken,targeted?0:65);
  assert.equal(b.hpAfter,targeted?1000:935);
  assert.deepEqual(record.slice(4,10),[1,0,0,0,0,1]);
  const input = [2,1,10000,0,100];
  for (const row of rows) input.push(...row.slice(0,11),bits(row[11]),...row.slice(12));
  const id = out.write(input,record);
  if (gap===200 && missing>=199 && missing<=201) {
    result.examples.push({id,missing,healerFirst:first,playerThreat:gap/2,
      healerThreat:missing/2,target:targeted?'healer':'patient',endingHP:[a.hpAfter,b.hpAfter]});
  }
  return targeted;
}

for (let missing=0;missing<=300;missing++) {
  for (let gap=0;gap<=300;gap++) {
    const first = sample(missing,gap,true), last = sample(missing,gap,false);
    result.pairs++;
    result.healerFirst += Number(first);
    result.healerLast += Number(last);
    result.changes += Number(first!==last);
  }
}
result.rows=out.close();
console.log(JSON.stringify(result,null,2));
