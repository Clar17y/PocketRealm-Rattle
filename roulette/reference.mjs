import assert from 'node:assert/strict';
import { bits,fromBits,generator,grid } from '../measure/grid.mjs';
import { kinds,engine,input,decide,dozen,column } from './game.mjs';

const make = name => grid('ordered/roulette/'+name);
const bets = make('bet'), spins = make('spin'), ledger = make('ledger');
const next = generator(20261227);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
let n = 0;
const summary = {checksum:0,canonical:0,admitted:0,won:0,splits:0,corners:0,reason:Array(11).fill(0),
  slots:Array(37).fill(0),observed:[],limits:Array(14).fill(0)};

function check(row, text) {
  const original = input(...row);
  const out = decide(...original);
  if (text!==undefined) {
    const raw = decide(original[0],text,original[2],original[3]);
    assert.deepEqual(raw,out);
    summary.observed.push({type:original[0],value:text,slot:original[3],reason:out[0],won:out[2],payout:out[3]});
  }
  summary.reason[out[0]]++;
  summary.admitted += Number(out[0]===0);
  summary.won += out[2];
  summary.checksum += out.reduce((a,b)=>a+b,0);
  n = bets.write(row,out);
  return out;
}

function* permutations(list) {
  if (!list.length) yield [];
  for (let i=0;i<list.length;i++) {
    for (const rest of permutations(list.filter((_,j)=>i!==j))) yield [list[i],...rest];
  }
}

function canonical(k,values) {
  summary.canonical++;
  const expected = [];
  for (const order of permutations(values)) {
    for (let slot=0;slot<37;slot++) {
      const out = check([k,1000,1,1,...order,...Array(4-order.length).fill(0),slot]);
      assert.equal(out[0],0);
      if (expected.length<37) expected.push(out);
      else assert.deepEqual(out,expected[slot]);
    }
  }
  assert.equal(expected.reduce((sum,out)=>sum+out[3],0),36000);
}
for (let a=0;a<37;a++) canonical(0,[a]);
for (let a=0;a<37;a++) for (let b=a+1;b<37;b++) {
  if (engine.validateBet('split',a+','+b,1).valid) {
    canonical(1,[a,b]);
    summary.splits++;
  }
}
for (let k=2;k<=5;k++) canonical(k,[]);
for (let k=6;k<=7;k++) for (let a=1;a<=3;a++) canonical(k,[a]);
for (let r=0;r<11;r++) for (const col of [1,2]) {
  const a = 3*r+col;
  canonical(8,[a,a+1,a+3,a+4]);
  summary.corners++;
}
assert.deepEqual([summary.canonical,summary.splits,summary.corners],[129,60,22]);
summary.permutationRows = n;

const index = x => Number.isInteger(x) && x>=0 && x<=36 ? x : 37;
for (const [kind,value,slot] of [[0,'12.9',12],[0,'  +12 points',12],[0,'1e2',1],[0,'0x10',0],[0,'',0],
    [1,',1',0],[1,'1,',1],[1,'0x1,2',2],[1,' 1 , 4 ',4],[1,'2,,1',2],[1,'1.5,2',2],
    [1,'Infinity,0',0],[1,'3,4',3],[2,'ignored',3],[4,'anything',0],[6,'1-12 ',12],
    [7,'col01',1],[7,'1',1],[8,'1,02,4.0,5',5],[8,'5,4,2,1',4],[8,'1,,4,5',1],[9,'0',0]]) {
  const fields = [0,0,0,0];
  let ok = 1;
  if (kind===0) fields[0] = index(Number.parseInt(value,10));
  if (kind===1 || kind===8) {
    const parts = value.split(',').map(Number);
    ok = Number(parts.length===(kind===1 ? 2:4) && parts.every(x=>!Number.isNaN(x)));
    if (ok) fields.splice(0,parts.length,...parts.map(index));
  }
  if (kind===6 || kind===7) fields[0] = Math.max(0,(kind===6 ? dozen : column).indexOf(value));
  check([kind,10,1,ok,...fields,slot],value);
}
for (let kind=0;kind<=9;kind++) for (const integer of [0,1]) for (const shape of [0,1])
for (const amount of [0,1,2,999,1000,1001]) {
  const [reason] = check([kind,amount,integer,shape,1,2,4,5,1]);
  for (const elapsed of [0,49999,50000,60000]) for (const gold of [0,Math.max(0,amount-1),amount,amount+1,1000000000])
  for (const count of [0,11,12,13]) {
    const gate = reason || (elapsed>=50000 ? 11 : gold<amount ? 12 : count>=12 ? 13 : 0);
    summary.limits[gate]++;
    ledger.write([reason,elapsed,gold,amount,count],[gate,gate===0 ? gold-amount : gold]);
  }
}
for (let a=0;a<=37;a++) for (let b=0;b<=37;b++) check([1,1,1,1,a,b,0,0,a%37]);
while (n < 120000) {
  const kind = next()%10, amount = next()%1002;
  check([kind,amount,Number(next()%8!==0),Number(next()%10!==0),
    next()%(kind===6||kind===7 ? 5:38),next()%38,next()%38,next()%38,next()%37]);
}

const saved = Math.random;
let draw,calls,spinRows=0;
try {
  Math.random = () => { calls++; return draw; };
  function spin(x) {
    draw = x;
    calls = 0;
    const slot = engine.generateSpinResult();
    assert.equal(calls,1);
    assert.ok(slot>=0 && slot<=36);
    summary.slots[slot]++;
    spinRows = spins.write([bits(draw)],[slot]);
  }
  spin(0);
  spin(fromBits(bits(1)-1n));
  for (let i=1;i<=36;i++) for (let d=-2n;d<=2n;d++) spin(fromBits(bits(i/37)+d));
  while (spinRows<100000) spin(unit());
} finally {
  Math.random = saved;
}
console.log(JSON.stringify({bet:bets.close(),spin:spins.close(),ledger:ledger.close(),...summary},null,2));
