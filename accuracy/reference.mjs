import assert from 'node:assert/strict';
import { bits, fromBits, grid, generator } from '../measure/grid.mjs';
import { curves, damage, math, modes, resolve } from './game.mjs';

const hits = grid('ordered/accuracy/hit');
const recorded = grid('ordered/accuracy/recorded');
const utilities = grid('ordered/accuracy/utility');
const next = generator(20261223);
const unit = () => ((next() >>> 5) * 67108864 + (next() >>> 6)) / 2 ** 53;
const top = fromBits(bits(1)-1n);
const summary = {integer:0, boundary:0, fractional:0, low:0, high:0, landed:0, checksum:0, unitDraws:0};
const fold = x => Number((x >> 32n) ^ (x & 0xffffffffn));
const zero = x => x === 0 ? 0 : x;

function trial(m, h, a, roll) {
  const hit = resolve(m,h,a,roll);
  const {hitScore:x, avoidScore:y, hitChance:p, hitRollValue:r, didHit} = hit;
  const curve = curves[m];
  const ratio = (y + curve.bias) / x;
  const power = ratio ** curve.exponent;
  const normalized = 1 / (1 + power);
  assert.equal(p, math.clamp(normalized,curve.minHitChance,curve.maxHitChance));
  assert.equal(p, damage.calculateHitChance(modes[m],h,a).hitChance);
  assert.equal(didHit,r < p);
  const threshold = bits(p);
  const directed = [-1n,0n,1n].map(offset => fromBits(threshold+offset));
  const flags = directed.map(draw => Number(resolve(m,h,a,draw).didHit));
  assert.deepEqual(flags,[1,0,0]);
  const input = [m,bits(h),bits(a),bits(roll)];
  const out = [bits(x),bits(y),bits(r),Number(didHit)];
  hits.write(input, out);
  recorded.write([...input,bits(power),...directed.map(bits)],
    [bits(x),bits(y),bits(ratio),bits(curve.exponent),threshold,bits(r),Number(didHit),...flags]);
  summary.checksum += fold(out[0]) + fold(out[1]) + fold(out[2]) + out[3];
  summary.low += Number(p === curve.minHitChance);
  summary.high += Number(p === curve.maxHitChance);
  summary.landed += Number(didHit);
}

const original = Math.random;
try {
  Math.random = () => {throw Error('Unexpected generator use');};
  for (let m=0; m<4; m++) {
    for (let h=0; h<200; h++) for (let a=0; a<200; a++) {
      trial(m,h,a,unit());
      summary.integer++;
    }
    const edges = [-1000000,-1,0,Number.MIN_VALUE,0.5,1,fromBits(bits(1)+1n),2,100,1000000];
    for (const h of edges) for (const a of edges) {
      trial(m,h,a,[-2,0,1,2][summary.boundary++ % 4]);
    }
    for (let i=0; i<9900; i++) {
      trial(m,zero(unit()*1100000-100000),zero(unit()*1100000-100000),unit());
      summary.fractional++;
    }
    for (const v of [NaN, Infinity, -Infinity]) {
      assert.deepEqual(resolve(m,v,v,v),resolve(m,1,0,0));
    }
    let draws = 0;
    Math.random = () => { draws++; return top; };
    const implicit = resolve(m,10,12,undefined);
    assert.equal(draws,1);
    assert.equal(implicit.hitRollValue,top);
    for (const value of [-2,0,0.5,1,2,NaN,Infinity,-Infinity]) {
      const hit = resolve(m,10,12,value);
      assert.equal(hit.hitRollValue,Number.isFinite(value) ? Math.max(0,Math.min(1,value)) : 0);
      assert.equal(hit.didHit,hit.hitRollValue < hit.hitChance);
    }
    assert.equal(draws,1);
    Math.random = () => {throw Error('Unexpected generator use');};
  }

  const limits = [-2,-1,0,Number.MIN_VALUE,0.1,0.5,0.999999999,top,1,1.5,2];
  for (const x of limits) for (const lo of limits) for (const hi of limits) {
    for (const supplied of [undefined,Infinity,NaN,-Infinity,...limits]) for (const generated of [0,0.25,top]) {
      let draws = 0;
      Math.random = () => { draws++; return generated; };
      const value = math.randomUnit(supplied);
      const present = Number.isFinite(supplied);
      assert.equal(draws,Number(!present));
      summary.unitDraws += draws;
      const g = damage.guaranteedHitResult(x,lo);
      assert.equal(draws,Number(!present));
      utilities.write([bits(x),bits(lo),bits(hi),Number(present),bits(present ? supplied : 0),bits(generated)],
        [bits(math.clamp(x,lo,hi)),bits(value),draws,bits(g.hitScore),bits(g.avoidScore),
         bits(g.hitChance),bits(g.hitRollValue),Number(g.didHit)]);
    }
  }
} finally {
  Math.random = original;
}
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify({hit:hits.close(),recorded:recorded.close(),utility:utilities.close(),...summary},null,2));
