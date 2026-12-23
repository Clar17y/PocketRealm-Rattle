import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bits,fromBits,generator,grid } from '../measure/grid.mjs';
import { damage,modes,estimate,getScaledZoneExitChance,engine } from './game.mjs';

const scores = grid('ordered/curves/scores');
const forecasts = grid('ordered/curves/estimate');
const next = generator(20270101);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const previous = x => fromBits(bits(x)-1n);
const following = x => fromBits(bits(x)+1n);
const summary = {scores:0,draws:0,nonfinitePresent:0,negativeAvoid:0,negativeDraw:0,
  combined:0,estimates:0,original:0,checksum:0,numeric:0,missing:0,uncapped:0,examples:{}};

function attack(mode,h,a,supplied,draw,generated,label) {
  let calls = 0;
  const original = Math.random;
  const combatMode = modes[mode];
  let r;
  try {
    Math.random = () => { calls++; return generated; };
    const chance = damage.calculateHitChance(combatMode,h,a);
    assert.equal(calls,0);
    const input = {combatMode,hitScore:h,avoidScore:a};
    if (supplied) input.hitRollValue = draw;
    else if (summary.scores%2) input.hitRollValue = null;
    r = damage.resolveHitCheck(input);
    assert.equal(calls,1-supplied);
    for (const name of ['hitScore','avoidScore','hitChance']) assert.equal(r[name],chance[name]);
  } finally {
    Math.random = original;
  }
  assert.equal(r.didHit,r.hitRollValue<r.hitChance);
  const request = [mode,bits(h),bits(a),supplied,bits(draw),bits(generated)];
  const result = [bits(r.hitScore),bits(r.avoidScore),bits(r.hitChance),bits(r.hitRollValue),+r.didHit,calls];
  const id = scores.write(request,result);
  summary.scores = id;
  summary.draws += calls;
  summary.nonfinitePresent += +(supplied && !Number.isFinite(draw));
  const minusA = Object.is(a,-0), minusR = Object.is(supplied?draw:generated,-0);
  summary.negativeAvoid += +minusA;
  summary.negativeDraw += +minusR;
  summary.combined += +(minusA && minusR);
  if (label) summary.examples[label] = {id,input:request.map(String),output:result.map(String)};
}

attack(0,121,-0,1,-0,0.8,'bothZeros');
attack(0,121,163,0,0,0.31268073770273663,'generatedTie');
attack(3,Infinity,NaN,1,Infinity,0.4,'suppliedInfinity');
const values = [-Infinity,-1000000,-0,0,Number.MIN_VALUE,0.5,1,previous(10),10,1000000,Infinity,NaN];
const rolls = [-Infinity,-2,-0,0,Number.MIN_VALUE,0.5,previous(1),1,2,Infinity,NaN];
for (let m=0;m<4;m++) for (const h of values) for (const a of values) {
  const p = damage.calculateHitChance(modes[m],h,a).hitChance;
  for (const r of [...rolls,previous(p),p,following(p)]) attack(m,h,a,1,r,unit());
  for (const r of [-0,0,previous(p),p,following(p),previous(1)]) attack(m,h,a,0,Infinity,r);
}
while (summary.scores<50000) {
  const mode = next()%4;
  const h = unit()*1000000, a = unit()*1000000;
  attack(mode,h,a,next()%2,unit()*4-2,unit());
}
scores.close();

const fold = x => Number((x>>32n)^(x&0xffffffffn));
function project(n,exit,numeric,sp,spawn,sip,site,rp,resource,cp,cache,lp,legacy,label) {
  const v = estimate(n,exit,numeric,sp,spawn,sip,site,rp,resource,cp,cache,lp,legacy);
  assert.equal(v.turns,n);
  const request = [n,bits(exit),numeric,sp,bits(spawn),sip,bits(site),rp,bits(resource),
    cp,bits(cache),lp,bits(legacy)];
  const result = [v.ambushChance,v.encounterSiteChance,v.resourceNodeChance,v.hiddenCacheChance,
    v.zoneExitChance,v.expectedAmbushes,v.expectedEncounterSites].map(bits);
  const id = forecasts.write(request,[n,...result]);
  summary.estimates = id;
  summary.numeric += numeric;
  summary.missing += 1-sp;
  summary.uncapped += +(v.expectedAmbushes>n || v.expectedEncounterSites>n);
  summary.checksum += n + result.reduce((s,x)=>s+fold(x),0);
  if (label) summary.examples[label] = {id,request:request.map(String),result:v};
}

// The earlier fixture calls the scaler before the public estimate.
for (const line of readFileSync('ordered/exploration/rates.in','utf8').trimEnd().split('\n')) {
  const [id,n,s,t,r,cp,h,base,percent] = line.split('\t').map(BigInt);
  const exit = getScaledZoneExitChance(fromBits(base),fromBits(percent));
  project(Number(n),exit,0,1,fromBits(s),1,fromBits(t),1,fromBits(r),Number(cp),fromBits(h),1,0.7);
  assert.equal(Number(id),++summary.original);
}
project(100,0.001,1,1,1,1,99,1,99,1,0,1,0.2,'number');
project(100,0.001,0,1,1,1,99,1,99,1,0,1,0.2,'object');
project(2500,1,0,1,1000,1,1000,0,0,0,0,1,0.25,'maximum');
project(100,0,1,0,87,1,30,1,40,1,0,1,0.2,'omitted');
for (const n of [0,1,2,3,100,2500]) for (const exit of [-1,0,Number.MIN_VALUE,2**-53,0.1,1,400]) {
  for (let flags=0;flags<64;flags++) {
    const present = bit => (flags>>bit)&1;
    project(n,exit,present(0),present(1),0,present(2),1000,present(3),0,present(4),0,present(5),0.4);
  }
}
while (summary.estimates<100000) {
  const n = next()%2501;
  const exit = unit();
  project(n,exit,next()%2,next()%2,unit()*4,next()%2,unit()*3,next()%2,unit()*3,next()%2,
    unit()*0.01,next()%2,unit()*0.1);
}
forecasts.close();
assert.ok(Number.isSafeInteger(summary.checksum));
assert.deepEqual(estimate(100,0,1,0,87,1,30,1,40,1,0,1,0.2),
  engine.estimateExploration(100,null,undefined,0.2));
console.log(JSON.stringify(summary,null,2));
