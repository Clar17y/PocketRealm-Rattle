import assert from 'node:assert/strict';
import { bits,fromBits,generator,grid } from '../measure/grid.mjs';
import { calculator as game,instant,observe,project,start } from './game.mjs';

const make = name => grid('ordered/accrual/'+name);
const times = make('time'), limits = make('valid'), rates = make('rate');
const next = generator(20261228);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const year = 31536000999;
let records = 0, predicates = 0;
const summary = {negative:0,positive:0,zero:0,backward:0,checksum:0,valid:0,service:[],boundary:[],
  attempts:0,written:0,negativeWrites:0};
const near = x=>[-1n,0n,1n].map(n=>fromBits(bits(x)+n));
const intervals = [0,1,2,499,500,998,999,1000,1001,1999,2000,2001,4294967295,4294967296,
  year-1000,year-999,year-1,year];
const exampleRates = [0,Number.MIN_VALUE,...near(0.005),...near(0.015),0.29,1,...near(1.005),1.1,1000];

function time(backward,elapsed,carry,rate) {
  const result = project(instant(backward,elapsed),carry,rate);
  const [plus,minus,fraction] = result;
  assert.ok(!(plus && minus) && fraction>=0 && fraction<100);
  assert.equal(100*(plus-minus)+fraction,carry+Math.floor((backward?-elapsed:elapsed)/1000)*Math.round(rate*100));
  summary.negative += Number(minus>0);
  summary.positive += Number(plus>0);
  summary.zero += Number(plus===0 && minus===0);
  summary.backward += backward;
  summary.checksum += plus+minus+fraction;
  records = times.write([backward,elapsed,carry,bits(rate)],result);
}
for (const backward of [0,1]) for (const elapsed of intervals) for (let carry=0;carry<100;carry++) {
  for (const rate of exampleRates) time(backward,elapsed,carry,rate);
}
while (records<200000) {
  const rate = [1,1.1,unit()*2,unit()*1000][next()%4];
  time(next()%2,Math.floor(unit()*(year+1)),next()%100,rate);
}
assert.ok(Number.isSafeInteger(summary.checksum));
const one = instant(0,1000);
assert.equal(game.calculateAccruedTurns(start,one),1);
assert.equal(game.calculateTurnProgress(start,one),0);
for (let i=0;i<100000;i++) for (const rate of near((i+0.5)/100)) {
  const [plus,minus,fraction] = project(one,0,rate);
  assert.equal(minus,0);
  rates.write([bits(rate)],[100*plus+fraction]);
}

function valid(x,a,b) {
  const accepted = Number(game.isValidTurnAmount(x,a,b));
  summary.valid += accepted;
  predicates = limits.write([bits(x),bits(a),bits(b)],[accepted]);
}
const max = 2**53;
const values = [-max,-100,-1,-0.5,-Number.MIN_VALUE,0,Number.MIN_VALUE,0.5,...near(1),...near(100),
  2500,2**52-0.5,2**52,max-1,max];
for (const x of values) for (const a of values) for (const b of values) valid(x,a,b);
while (predicates<100000) {
  const x = next()%20001-10000;
  valid(next()%2 ? x : x+unit(),next()%2 ? x : x-unit(),next()%2 ? x : x+unit());
}
for (const [x,a,b] of [[NaN,0,1],[Infinity,0,Infinity],[-Infinity,-Infinity,0],
  [1,-Infinity,Infinity],[1,0,NaN],[-0,0,0]]) {
  summary.boundary.push([Object.is(x,-0) ? '-0' : String(x),String(a),String(b),game.isValidTurnAmount(x,a,b)]);
}

for (const tier of [0,1]) for (const stored of [0,2,100,tier?95040:64800])
for (const carry of [0,99]) for (const elapsed of [-1001,-1000,-999,-1,0,1]) for (const refund of [0,1]) {
  const {answer} = await observe(tier,refund,1,[[1,stored,carry,elapsed,1]]);
  const [code,,,before,after,progress,,wait] = answer;
  const cap = tier ? 95040 : 64800;
  const scaled = tier ? 110 : 100;
  const hundredths = carry+Math.floor(elapsed/1000)*scaled;
  const whole = Math.floor(hundredths/100);
  const current = stored>=cap ? cap : Math.min(cap,stored+whole);
  assert.equal(code,!refund && current<1 ? 3 : 0);
  summary.attempts++;
  if (code===0) {
    const proposed = Math.min(cap,current+(refund ? 1 : -1));
    const fraction = proposed>=cap ? 0 : hundredths-whole*100;
    const time = proposed>=cap ? -1 : Math.ceil(((cap-proposed)*100-fraction)/scaled)*1000;
    assert.deepEqual(answer,[0,1,1,current,proposed,fraction,1,time]);
    summary.written++;
    summary.negativeWrites += Number(after<0);
  } else {
    assert.deepEqual(answer,[3,1,0,0,0,0,0,-1]);
  }
  if (!carry && [-1,0].includes(elapsed) && [0,100].includes(stored)) {
    summary.service.push({tier,stored,carry,elapsed,refund,code,receipt:code ? null : {before,after,progress,wait}});
  }
}
const sentinel = summary.service.find(x=>x.tier===1 && x.stored===0 && x.elapsed===-1 && x.refund);
assert.deepEqual(sentinel.receipt,{before:-2,after:-1,progress:90,wait:86401000});
console.log(JSON.stringify({time:times.close(),validations:limits.close(),rates:rates.close(),...summary},null,2));
