import assert from 'node:assert/strict';
import { copyFileSync } from 'node:fs';
import { grid, bits, generator } from '../measure/grid.mjs';
import { themes } from '../expedition/game.mjs';
import { health, required, resolve, totals } from './game.mjs';

for (const ext of ['in','expected']) {
  copyFileSync('ordered/expedition/layout.'+ext,'ordered/rooms/layout.'+ext);
}
const full = grid('ordered/rooms/full'),orders = grid('ordered/rooms/orders');
const summary = {full:0,invalid:0,long:0,permutations:[0,0,0],orders:0,themeResults:[],health};
const next = generator(20270110);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const sentinel = 0xffffffff;

function sample(tier,theme,tape,handles) {
  const roster = health[theme].flatMap((hp,i)=>[hp,handles[i]]);
  let result;
  if (tier>2 || tape.length<required[tier]) {
    result = [0,0,...Array(144).fill(sentinel)];
    summary.invalid++;
  } else {
    result = resolve(tier,theme,tape,handles);
    assert.equal(result[1],required[tier]);
    if (tape.length>result[1]) {
      summary.long++;
      assert.deepEqual(result,resolve(tier,theme,tape.slice(0,result[1]),handles));
    }
  }
  assert.equal(result.length,146);
  summary.full = full.write([tier,tape.length,...roster,...tape.map(bits)],result);
}

function shuffle(tier,theme,i,rolls) {
  if (i) {
    for (let j=0;j<=i;j++) shuffle(tier,theme,i-1,[...rolls,(j+0.5)/(i+1)]);
    return;
  }
  const handles = health[theme].map((_,slot)=>next()%3 ? 1+theme*8+slot : 0);
  const tail = Array.from({length:required[tier]-rolls.length},unit);
  sample(tier,theme,[...rolls,...tail],handles);
  summary.permutations[tier]++;
}

for (let tier=0;tier<3;tier++) for (let theme=0;theme<4;theme++) {
  shuffle(tier,theme,[3,4,6][tier],[]);
  const handles = [0,1,2,3,4,5,6,sentinel];
  for (let n=0;n<=46;n++) sample(tier,theme,Array.from({length:n},unit),handles);
  for (const x of [0,-0,0.5,0.9999999999999999]) {
    sample(tier,theme,Array(required[tier]).fill(x).concat([0.5,0.75]),handles);
  }
}
for (const tier of [3,4,sentinel]) {
  for (const n of [0,36,46]) sample(tier,0,Array(n).fill(0),Array(8).fill(0));
}
assert.equal(full.close(),summary.full);

for (const [theme,t] of themes.entries()) {
  assert.equal(t.tier,1);
  const result = {name:t.id,unchanged:0,spread:{},sumByPosition:[0,0,0,0],largest:0,example:null};
  for (let mask=0;mask<32768;mask++) {
    const hp = totals(theme,mask);
    const gap = Math.max(...hp)-Math.min(...hp);
    for (const [i,v] of hp.entries()) result.sumByPosition[i] += v;
    result.spread[gap] = (result.spread[gap]??0)+1;
    result.unchanged += +(gap===0);
    if (gap>result.largest) {
      result.largest = gap;
      result.example = {mask,hp};
    }
    summary.orders = orders.write([mask,...health[theme]],hp);
  }
  summary.themeResults.push(result);
}
assert.equal(summary.orders,orders.close());
console.log(JSON.stringify(summary,null,2));
