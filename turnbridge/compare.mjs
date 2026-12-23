// Run the same original service in separate module graphs. No database is opened.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { bits, generator } from '../measure/grid.mjs';
import { load, scenarios } from './service.mjs';

const worker = process.env.RATTLE_TURN_WORKER;
const methods = ['calculateAccruedTurns','calculateTurnProgress','calculateCurrentTurns',
  'calculateTimeToCapMs','spendTurns','isValidTurnAmount'];
const serialize = value => JSON.stringify(value);
const digest = text => createHash('sha256').update(text).digest('hex');
const pair = n => [Math.max(n,0),Math.max(-n,0)];
const epoch = new Date('2026-01-01T00:00:00Z');
const max = 4294967295;
const year = 31536000999;

function answer(fn,args) {
  try {
    const value=fn(...args);
    if (value===null) return [1,0,0];
    if (typeof value==='boolean') return [0,Number(value),0];
    assert.ok(Number.isSafeInteger(value));
    return [0,...pair(value)];
  } catch (error) {
    if (error.message!=='Turn amount must be positive') throw error;
    return [2,0,0];
  }
}

function requests(emit,size) {
  const random=generator(20270114);
  const pick=list=>list[random()%list.length];
  const times=[-year,-1001,-1000,-999,-1,0,1,999,1000,1001,9000,year];
  const raw=[-Number.MAX_VALUE,-max,-1.5,-Number.MIN_VALUE,-0,0,Number.MIN_VALUE,1,1.5,2**53,Number.MAX_VALUE];
  for (let i=0;i<size;i++) {
    const tier=i%2,rate=tier?1.1:1,carry=pick([0,1,90,99,random()%100]);
    const elapsed=i<times.length*2?times[Math.floor(i/2)]:pick([...times,random(),-random()]);
    const cap=pick([1,2,64800,95040,max,1+random()%max]);
    const balance=pick([-max,-2,-1,0,1,cap-1,cap,Math.min(max,cap+1),max,random()]);
    const cost=pick([-1,0,1,max,balance,Math.max(0,balance-1),random()]);
    const date=new Date(+epoch+elapsed);
    const ticks=[Number(elapsed<0),Math.abs(elapsed),tier];
    emit(1,[epoch,date,rate,carry],[...ticks,carry]);
    emit(2,[epoch,date,rate,carry],[...ticks,carry]);
    emit(3,[balance,epoch,date,rate,cap,carry],[...pair(balance),...ticks,cap,carry]);
    emit(4,[balance,rate,cap,carry],[...pair(balance),tier,cap,carry]);
    emit(5,[balance,cost],[...pair(balance),Math.max(0,cost)]);
    const values=[pick(raw),pick(raw),pick(raw)];
    emit(6,values,values.map(bits));
  }
}

function direct(calculator) {
  const cases=[];
  requests((op,args)=>cases.push(answer(calculator[methods[op-1]],args)),32);
  return cases;
}

function bulk(calculator) {
  let input='', expected='', count=0;
  const stats=[0,0,0,0,0,0];
  requests((op,args,operands)=>{
    while (operands.length < 7) operands.push(0);
    const id=++count;
    stats[op-1]++;
    input+=[id,op,...operands].join('\t')+'\n';
    expected+=[id,...answer(calculator[methods[op-1]],args)].join('\t')+'\n';
  },12000);
  const actual = execFileSync(worker,[],{input,encoding:'utf8',env:{},timeout:30000,
    killSignal:'SIGKILL',maxBuffer:16*1024*1024});
  if (actual!==expected) {
    const got=actual.split('\n'), want=expected.split('\n');
    const i=want.findIndex((x,i)=>got[i]!==x);
    throw Error('Worker differs at record '+(i+1)+' expected '+want[i]+' got '+got[i]);
  }
  return {count,byMethod:stats,inputSha256:digest(input),outputSha256:digest(actual)};
}

async function child(mode) {
  const api=await load(mode);
  try {
    return await exercise(api,mode);
  } finally {
    api.calculator.closeTurnWorker?.();
  }
}

async function exercise(api,mode) {
  const directCalls=direct(api.calculator);
  const before=api.calculator.nativeCounts?.();
  const observed=await scenarios(api);
  const counts=api.calculator.nativeCounts?.();
  if (mode==='rattle') {
    assert.deepEqual(before,Array(6).fill(32));
    assert.ok(counts.every((n,i)=>[1,2,3,4].includes(i)?n>before[i]:n===before[i]));
  }
  return {directCalls, observed, before, counts, bulk:mode==='original'?bulk(api.calculator):undefined};
}

function run(mode,transport='oneshot') {
  return JSON.parse(execFileSync(process.execPath,[fileURLToPath(import.meta.url),mode],{
    env:{PATH:process.env.PATH,LC_ALL:'C.UTF-8',RATTLE_TURN_WORKER:worker,RATTLE_TURN_MODE:transport},
    timeout:120000,killSignal:'SIGKILL',encoding:'utf8',maxBuffer:8*1024*1024}));
}

if (process.argv.length===3) {
  console.log(serialize(await child(process.argv[2])));
} else {
  const a=run('original'), b=run('rattle'), persistent=run('rattle','persistent');
  assert.deepEqual(persistent,b);
  assert.deepEqual(b.directCalls,a.directCalls);
  assert.deepEqual(b.observed,a.observed);
  const serviceCalls=b.counts.map((n,i)=>n-b.before[i]);
  const rows=Object.values(a.observed);
  const writes=rows.flatMap(r=>r.writes);
  const data={methods,bulk:a.bulk,transports:['oneshot','persistent'],directCalls:a.directCalls.length,serviceCalls,
    scenarios:rows.length,receipts:rows.reduce((n,r)=>n+r.responses.length,0),
    attemptedWrites:writes.length,acceptedWrites:writes.reduce((n,r)=>n+r.count,0),
    serviceSha256:digest(serialize(a.observed)),mismatches:0,observed:a.observed};
  console.log(JSON.stringify(data,null,2));
}
