import assert from 'node:assert/strict';
import { copyFileSync } from 'node:fs';
import { bits, generator, grid } from '../measure/grid.mjs';
import { BASE_ACTION_DEFINITIONS as defs } from '../measure/combat.mjs';
import { run } from './game.mjs';
import { trial } from './raid.mjs';

for (const suffix of ['in','expected']) {
  copyFileSync('ordered/support/group.'+suffix,'ordered/healing/group.'+suffix);
}

const data = grid('ordered/healing/carry');
const next = generator(20270105);
const summary = {rows:0,actors:0,pairs:0,byOrder:{manual:0,equal:0,automatic:0},differentHp:0,
  sameTotalDifferentHp:0,largestGap:0,pairedRounds:0,preservedOnSkip:0,preservedOnSelf:0,
  negativeHeals:0,negativeThreat:0,examples:{},raid:{}};
function sample(rows,label) {
  const answer = run(rows);
  const input = [rows.length];
  for (const [i,r] of rows.entries()) {
    input.push(...r.slice(0,6),bits(r[6]),...r.slice(7));
    const k = 1+6*i;
    const active = r[0] && r[2] && (r[3]===1 || r[3]===2);
    if (!active && (r[9] || r[10] || r[11])) summary.preservedOnSkip++;
    if (active && r[3]===1 && r[9]) summary.preservedOnSelf++;
    if (active && answer[k+3]) summary.negativeHeals++;
    if (answer[k+5]) summary.negativeThreat++;
  }
  summary.actors += rows.length;
  summary.rows = data.write(input,answer);
  if (label) summary.examples[label] = {id:summary.rows,rows,answer};
  return answer;
}

const passive = hp => [hp,100,0,0,0,0,0,1,0,0,0,0];
const ally = manual => [100,100,1,2,manual,0,defs.heal_ally.healPercent,1,0,0,0,0];
assert.equal(defs.heal_ally.healPercent,0.3);
assert.equal(defs.heal_ally.cost.mana,35);

// Both casters are full. Swap their order but leave the recipients in
// positions 3 and 4 so the tie-break between injured players cannot change.
for (let c=1;c<=100;c++) for (let d=1;d<=100;d++) {
  const show = c===70 && d===70;
  const a = sample([ally(3),ally(0),passive(c),passive(d)],show?'manualFirst':null);
  const b = sample([ally(0),ally(3),passive(c),passive(d)],show?'automaticFirst':null);
  const gap = a[13]+a[19]-b[13]-b[19];
  const different = a[13]!==b[13] || a[19]!==b[19];
  summary.pairs++;
  summary.byOrder[gap>0?'manual':gap<0?'automatic':'equal']++;
  summary.differentHp += +different;
  summary.sameTotalDifferentHp += +(different && gap===0);
  summary.largestGap = Math.max(summary.largestGap,Math.abs(gap));
}
sample([], 'empty');
sample([[10,100,1,1,0,10,0,1,4,42,0,7],[0,100,1,2,1,10,0,1,1,17,8,0],
  [90,100,1,2,4,0,0,1,3,0,2,0],[120,100,0,0,0,0,0,1,4,3,7,0]],'oldState');
const max = Array.from({length:4096},()=>[0,100,1,2,1,1,0,0,7,4294967295,4294967295,0]);
max[0] = [1000000,1000000,1,2,4097,1000000,10,1,1000000000,1,0,4294967295];
max[4095] = [1,1000000,1,2,1,1,0,1,0,0,0,0];
sample(max);

for (let i=0;i<2048;i++) {
  const n = 1 + next()%8;
  const group = Array.from({length:n},()=>[next()%101,100,1,2,next()%(n+2),0,0.3,1,next()%100,0,0,0]);
  const first = sample(group,i===0?'first':null);
  const second = group.map((r,j)=>{
    const k = 1+6*j;
    return [first[k],r[1],+(next()%5!==0),next()%4,next()%(n+2),next()%31,0.2,
      next()%2,first[k+4],first[k+1],first[k+2],first[k+3]];
  });
  sample(second,i===0?'second':null);
  summary.pairedRounds++;
}
assert.equal(data.close(),summary.rows);

// Resolve both orders through the actual raid, with one recorded enemy miss.
const saved = Math.random;
try {
  Math.random = () => {throw Error('Unexpected ambient random draw');};
  for (const name of ['manualFirst','automaticFirst']) {
    const report = trial(name==='manualFirst',70,70);
    const a = summary.examples[name].answer;
    const ids = name==='manualFirst'?['A','B','C','D']:['B','A','C','D'];
    const log = [];
    for (const [i,id] of ids.entries()) {
      const k = 1+6*i;
      assert.deepEqual(report.result[id],[a[k],a[k+2],i<2?70:100,a[k+4]/2]);
      if (a[k+2]) log.push([id,ids[a[k+1]-1],a[k+2]]);
    }
    assert.deepEqual(report.log,log);
    summary.raid[name]=report;
  }
} finally {
  Math.random = saved;
}
console.log(JSON.stringify(summary,null,2));
