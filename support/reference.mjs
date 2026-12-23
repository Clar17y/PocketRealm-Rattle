import assert from 'node:assert/strict';
import { grid,bits,fromBits,generator } from '../measure/grid.mjs';
import { prepare,project,resolveSupportiveActions } from './game.mjs';

const groups = grid('ordered/support/group');
const next = generator(20261226);
const summary = {participants:0,checksum:0,negative:0,negativeThreat:0,halfPoint:0,manualSelf:0,
  missing:0,unchangedAlly:0,linked:0,examples:{}};
let requests = 0;
function trial(rows,label) {
  const group = prepare(rows);
  const out = new Array(1+rows.length*6);
  project(group,out,0);
  const input = [rows.length];
  for (const [i,r] of rows.entries()) {
    input.push(...r.slice(0,6),bits(r[6]),...r.slice(7));
    const state = group.states[i];
    const half = 2*group.entries[i].threat;
    assert.equal(group.entries[i].tauntRoundsRemaining,2);
    assert.equal(half,r[8]+(r[7] ? state.healingDone : 0));
    assert.equal(state.hp>0,r[0]>0);
    if (state.healingDone<0) summary.negative++;
    if (half<0) summary.negativeThreat++;
    if (half%2) summary.halfPoint++;
    if (!r[7] && state.healingDone) summary.missing++;
    if (state.healTargetPlayerId===state.playerId && r[4]===i+1) summary.manualSelf++;
    if (state.healTargetPlayerId && !state.healingDone) summary.unchangedAlly++;
  }
  assert.ok(out.every(x=>Number.isSafeInteger(x) && x>=0));
  assert.equal(rows.reduce((s,r,i)=>s+group.states[i].hp-r[0],0),
    group.states.reduce((s,p)=>s+p.healingDone,0));
  summary.participants += rows.length;
  summary.checksum += out.reduce((a,b)=>a+b,0);
  requests = groups.write(input,out);
  if (label) summary.examples[label] = {id:requests,rows,out};
  return group;
}
const passive = (hp,cap=100) => [hp,cap,0,0,0,0,0,1,0];
const ally = (hp,cap=100,target=0) => [hp,cap,1,2,target,0,0.30,1,0];
trial([ally(60,100,2),passive(10)],'ordinary');
trial([ally(60,100,2)],'isolated');
trial([ally(60,100,1),passive(1)],'manualSelf');
trial([ally(60,100,2),passive(100),passive(1)],'fullManual');
trial([ally(60,100,2),passive(0),passive(10),passive(10,500)],'deadTie');
trial([ally(60),passive(10,11),passive(11,1000)],'absolute');
trial([ally(15,50,2),passive(120,100)],'overCap');
trial([[17,30,1,1,0,0,0.3,0,100]],'noEntry');
trial([ally(60),ally(70),passive(10),passive(11)],'retarget');
trial([ally(60),ally(70),passive(10),passive(40)],'newTie');
trial([ally(1,1000000,2),passive(1,1000000)],'wide');
trial([],'empty');
const long = Array.from({length:4096},()=>passive(0));
long[0] = ally(50);
long[4095] = passive(1);
trial(long);

// Missing optional values have the same effect as explicit zeros.
for (const key of ['healFlat','healPercent']) {
  const g = prepare([ally(80,100,2),passive(1)]);
  g.states[0].actionDef.healFlat = 0;
  g.states[0].actionDef.healPercent = 0;
  delete g.states[0].actionDef[key];
  resolveSupportiveActions(g.participants,g.states,g.table);
  assert.equal(g.states[0].healingDone,0);
  assert.equal(g.states[0].healTargetPlayerId,'2');
}

const cases = [0,1,2,49,50,51,99,100,101,1000000];
for (const n of cases) for (const m of cases) for (const target of [0,1,2,3,4])
for (const fraction of [0,0.2,0.3,fromBits(bits(0.3)-1n),fromBits(bits(0.3)+1n),1,10]) {
  const a = ally(60,100,target);
  a[6] = fraction;
  trial([a,passive(n),passive(m,1000)]);
}
while (requests<30000) {
  const n = 1+next()%9;
  const members = Array.from({length:n},()=>{
    const cap = 1+next()%1001;
    const hp = next()%8===0 ? 0 : 1+next()%cap;
    return [hp,cap,Number(next()%5!==0),[0,1,2,2,2,3][next()%6],next()%(n+2),next()%11,
      [0,0.2,0.3,next()/2**32][next()%4],Number(next()%5!==0),next()%500];
  });
  const first = trial(members);
  if (requests<30000 && requests%3===0) {
    const repeated = members.map((r,i)=>[first.states[i].hp,...r.slice(1,8),first.entries[i].threat*2]);
    trial(repeated);
    summary.linked++;
  }
}
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify({groups:groups.close(),...summary},null,2));
