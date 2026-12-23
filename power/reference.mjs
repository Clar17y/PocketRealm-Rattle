import assert from 'node:assert/strict';
import { bits,fromBits,generator,grid } from '../measure/grid.mjs';
import { curves,resolve,engine } from './game.mjs';

const next = generator(20261223 ^ 0x52617474);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const extra = grid('ordered/power/fresh');
const forecasts = grid('ordered/power/forecast');
const raw = grid('ordered/power/raw');
const summary = {freshHits:0,previews:0,raw:0,zero:0,subnormal:0,ordinary:0,square:0,tableEdges:0};
const exponents = curves.map(c=>c.exponent);
assert.deepEqual(exponents,[2.4,1.5,1.8,1.35]);

for (let i=0;i<131072;i++) {
  const m = i%4;
  const hit = 1+unit()*999999;
  const avoid = unit()*1000000;
  const roll = unit();
  const value = resolve(m,hit,avoid,roll);
  const ratio = (avoid+curves[m].bias)/hit;
  const power = ratio**exponents[m];
  const expected = Math.max(curves[m].minHitChance,Math.min(curves[m].maxHitChance,1/(1+power)));
  assert.equal(value.hitChance,expected);
  assert.equal(value.didHit,roll<expected);
  summary.freshHits = extra.write([m,bits(hit),bits(avoid),bits(roll)],
    [bits(value.hitScore),bits(value.avoidScore),bits(ratio),bits(exponents[m]),bits(expected),
      bits(value.hitRollValue),+value.didHit,bits(power)]);
}
extra.close();

function preview(n,p) {
  const result = engine.cumulativeProbability(p,n);
  const base = 1-p;
  const power = Math.pow(base,n);
  assert.equal(result,1-power);
  summary.previews = forecasts.write([n,bits(p)],[2,bits(base),bits(n),bits(result),bits(power)]);
}
for (let n=1;n<=2500;n++) {
  for (const rate of [Number.MIN_VALUE,2**-54,2**-53,0.5,fromBits(bits(1)-1n)]) preview(n,rate);
  for (let j=0;j<20;j++) {
    const p = j%2 ? unit() : 2**(-1-next()%52)*(1+unit());
    preview(n,p || Number.MIN_VALUE);
  }
}
forecasts.close();

// Codes 0–3 denote combat exponents. 4–2503 denote turns 1–2500.
function test(base,code) {
  const x = fromBits(base);
  assert.ok(x>=2**-54 && x<=(code<4 ? 2**20 : 1));
  const y = code<4 ? exponents[code] : code-3;
  const p = Math.pow(x,y);
  assert.ok(Number.isFinite(p) && !Object.is(p,-0));
  const value = bits(p);
  if (value===0n) summary.zero++;
  else if (value<1n<<52n) summary.subnormal++;
  else summary.ordinary++;
  if (y===2) {
    assert.equal(p,x*x);
    summary.square++;
  }
  summary.raw = raw.write([base,code],[value]);
}

const start = 0x3fe6955500000000n;
const step = 1n<<45n;
for (const scale of [-53n,-16n,-1n,0n,1n,19n]) {
  for (let j=0n;j<128n;j++) for (const neighbor of [-1n,0n,1n]) {
    const base = start+(scale<<52n)+j*step+neighbor;
    for (let mode=0;mode<4;mode++) test(base,mode);
    summary.tableEdges += 4;
  }
}
for (const x of [2**-54,2**-53,0.25,0.5,0.75,0.9054154238579476,fromBits(bits(1)-1n),1]) {
  for (let n=1;n<=2500;n++) test(bits(x),n+3);
}
for (const x of [2**-54,2**20]) for (let m=0;m<4;m++) test(bits(x),m);
// Neighbors of ln(2)/128 reduction boundaries in the exponential stage.
// Place the probe in the ordinary hit domain by inverting the target only for generation.
for (let m=0;m<4;m++) for (let k=-256;k<256;k++) {
  const edge = bits(2**((k+0.5)/(128*exponents[m])));
  for (let d=-2n;d<=2n;d++) test(edge+d,m);
}
for (let i=0;i<262144;i++) {
  const code = i%2 ? next()%4 : 4+next()%2500;
  const powerOfTwo = -54+next()%(code<4?74:54);
  const base = bits((1+unit())*2**powerOfTwo);
  test(base,code);
}
raw.close();
console.log(JSON.stringify(summary,null,2));
