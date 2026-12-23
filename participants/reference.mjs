import assert from 'node:assert/strict';
import { bits,generator,grid } from '../measure/grid.mjs';
import { BASE_ACTION_DEFINITIONS } from '../measure/combat.mjs';
import { assign,fallback,fields,prepare } from './game.mjs';

const next = generator(20270104);
const groups = grid('ordered/participants/party');
const fixed = grid('ordered/participants/fallback');
const summary = {groups:0,actors:0,live:0,dead:0,writes:0,forced:0,exhausted:0,alternate:0,
  missingIntended:0,missingForced:0,reordered:0,reorderedId:0,conditions:new Array(9).fill(0),reasons:new Array(5).fill(0),
  checksum:0,examples:{},fallback};
assert.equal(fallback,BASE_ACTION_DEFINITIONS.defend);
const labels = ['id','name','description','actionType','category','scalingStat'];
assert.deepEqual(Object.keys(fallback).sort(),[...labels,'cost','damageReductionPercent'].sort());
assert.deepEqual(fallback.cost,{stamina:0,mana:0});
fixed.write([0],[...labels.flatMap(k=>[...Buffer.from(fallback[k])]),fallback.cost.stamina,
  fallback.cost.mana,bits(fallback.damageReductionPercent)]);
fixed.close();

const old = [8,1,8,9,9,3,13];
const actor = (slots,effects=[],stats=[1,50,100,10,100,5,100])=>({stats,slots,effects,old});
const base = [0,0,0,2,1,5,0,0,0,0,0];
const missing = [1,0,70,2,1,5,0,3,0,0,0];

function sample(rows,label) {
  const group = prepare(rows);
  const copy = structuredClone(group.people);
  const writes = rows.map(()=>[]);
  const before = group.states.map(s=>({...s}));
  group.states = group.states.map((state,i)=>new Proxy(state,{
    set(target,key,value) {
      writes[i].push(key);
      target[key]=value;
      return true;
    },
  }));
  const result = new Array(1+7*rows.length);
  assign(group,result);
  assert.deepEqual(group.people,copy);
  assert.equal(result[0],rows.length);
  const input = [rows.length];
  for (const [i,r] of rows.entries()) {
    input.push(...r.stats,...r.old,r.slots.length,r.effects.length,...r.slots.flat(),...r.effects);
    const state = group.states[i];
    for (const key of Object.keys(before[i])) {
      if (!fields.includes(key) || !r.stats[1]) assert.equal(state[key],before[i][key]);
    }
    const chunk = result.slice(1+7*i,8+7*i);
    summary.actors++;
    if (r.stats[1]===0) {
      assert.deepEqual(writes[i],[]);
      assert.deepEqual(chunk,r.old);
      summary.dead++;
      continue;
    }
    assert.deepEqual(writes[i],fields);
    summary.live++;
    summary.writes += writes[i].length;
    const definitions = group.people[i].actionDefinitions;
    const intended = definitions[state.intendedActionId];
    const actual = state.actionId==='defend'?fallback:definitions[state.actionId];
    assert.equal(state.actionDef,actual);
    assert.equal(state.intendedActionDef,intended??actual);
    if (state.alternateActionDef) {
      assert.equal(state.alternateActionDef,definitions[state.alternateActionDef.id]);
      summary.alternate++;
    }
    const forced = actual===fallback && !state.wasExhausted;
    summary.forced += +forced;
    summary.exhausted += +state.wasExhausted;
    summary.missingIntended += +!intended;
    summary.missingForced += +(forced && !intended);
    summary.reasons[chunk[5]]++;
    summary.conditions[r.slots[(r.stats[0]-1)%r.slots.length][0]]++;
  }
  assert.ok(result.every(n=>Number.isInteger(n) && n>=0));
  // Only the order of slots changes in this paired call. The helper gets
  // the same effects, states, template round and definition lookup keys.
  for (const p of copy) p.template.sort((a,b)=>a.sortOrder-b.sortOrder);
  const sorted = new Array(result.length);
  assign({people:copy,states:before},sorted);
  for (let p=1;p<result.length;p+=7) {
    summary.reorderedId += +(result[p]!==sorted[p]);
    summary.reordered += +result.slice(p,p+7).some((v,k)=>v!==sorted[p+k]);
  }
  summary.checksum += result.reduce((a,b)=>a+b,0);
  summary.groups = groups.write(input,result);
  if (label) summary.examples[label]={id:summary.groups,rows,result,sorted};
}

sample([],'empty');
sample([actor([missing]),actor([missing],[1+32+64]),
  actor([base],[],[1,0,100,10,100,5,100])],'missingPinnedDead');
sample([actor([[4,0,0,2,1,0,0,3,1,0,0]],[1+2+4]),
  actor([[3,0,0,2,1,0,0,3,1,0,0]],[1+2+4])],'named');
sample([actor([[0,0,0,2,2,20,0,0,0,0,0]]),actor([[0,0,0,2,1,20,0,0,0,0,0]])],'potions');
sample([actor([base,[0,0,0,4,1,0,0,0,0,0,0]])],'arrayOrder');
sample([actor([[1,0,29,2,1,0,0,3,1,0,0]],[],[1,29,100,0,100,0,100])],'rounded');
const flags = [1,3,5,7,9,11,17+8,33,97,99,129,385,387,393,193,449];
function member(length,fx) {
  const round = next()%10===0 ? 4294967295 : 1+next()%1000000;
  const hp = next()%6===0 ? 0 : 1+next()%100;
  const stats = [round,hp,next()%8?100:0,next()%101,100,next()%101,100];
  const slots = Array.from({length},(_,j)=>[next()%9,next()%3,next()%101,2+2*j,next()%3,
    next()%101,next()%101,next()%5?3+2*j:0,next()%3,next()%101,next()%101]);
  const effects = Array.from({length:fx},()=>flags[next()%flags.length]);
  return {stats,slots,effects,old:[next()%256,next()%2,next()%256,next()%256,next()%256,next()%5,next()%256]};
}
const maximum = Array.from({length:32},()=>member(64,64));
maximum[0].stats = [4294967295,1000000,1000000,1000000,1000000,1000000,1000000];
maximum[0].slots[62] = [1,0,100,126,1,1000000,1000000,127,2,1000000,1000000];
maximum[0].effects.fill(1);
maximum[1].stats[1]=0;
maximum[1].old.fill(4294967295);
sample(maximum);
for (let kind=0;kind<=8;kind++) for (let resource=0;resource<=2;resource++) {
  for (const fx of [[],...flags.map(x=>[x])]) for (const energy of [0,29,50,100]) {
    sample([actor([[kind,resource,50,2,1,10,15,3,2,35,5]],fx,[1,50,100,energy,100,energy,100])]);
  }
}
while (summary.groups<20000) {
  sample(Array.from({length:1+next()%8},()=>member(1+next()%5,next()%7)));
}
assert.equal(groups.close(),summary.groups);
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify(summary,null,2));
