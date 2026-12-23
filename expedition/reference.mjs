import assert from 'node:assert/strict';
import { grid,bits,fromBits,generator } from '../measure/grid.mjs';
import { transition,handoffs } from './phase.mjs';
import { build,codes,constants,rosters,themes,positions } from './game.mjs';

const layouts = grid('ordered/expedition/layout'), phases = grid('ordered/expedition/phase');
const next = generator(20261229);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const top = fromBits(bits(1)-1n);
const below = x => fromBits(bits(x)-1n), above = x => fromBits(bits(x)+1n);
const draws = [18,26,36];
const orders = Array.from({length:3},()=>new Set());
let count = 0, probes = 0;
const summary = {draws:0,mobs:0,rooms:0,checksum:0,mapped:0,unmapped:0,compositions:[0,0,0],
  handoffs:handoffs(),themes:themes.map(t=>[t.id,t.tier])};
assert.equal(themes.length,4);
const maps = rosters.map(list=>new Map(list.filter((_,i)=>i%2===0).map(x=>[x.key,'fixture-'+x.key])));
for (const [i,list] of rosters.entries()) {
  assert.equal(list.length,8);
  assert.equal(positions[i].size,8);
  assert.equal(themes[i].tier,1);
}
for (const invalid of [-1,3,4,1.5]) assert.throws(()=>build(invalid,0,[]),/No room composition defined/);

function trial(tier,theme,tape) {
  const ids = count%2 ? maps[theme] : undefined;
  const {rooms,used} = build(tier,theme,tape,ids);
  assert.equal(used,tape.length);
  assert.equal(rooms.length,[5,6,8][tier]);
  assert.equal(rooms.at(-1).roomType,'final_boss');
  orders[tier].add(rooms.map(r=>codes.indexOf(r.roomType)).join(''));
  const output = [rooms.length,used];
  let total = 0;
  for (const [i,r] of rooms.entries()) {
    assert.equal(r.roomIndex,i);
    const event = Number(r.roomType==='event');
    assert.equal(r.environmentalDotPercent,event ? 0.03 : undefined);
    const kind = codes.indexOf(r.roomType);
    assert.ok(kind>=0);
    output.push(kind,r.mobs.length,event);
    for (const [j,m] of r.mobs.entries()) {
      const key = positions[theme].get(m.name);
      const original = rosters[theme][key];
      output.push(key);
      total++;
      assert.equal(m.id,'mob-'+i+'-'+j);
      assert.equal(m.mobTemplateId,ids?.get(original.key)??'');
      assert.equal(m.prefix,null);
      assert.equal(m.hp,original.hp);
      assert.equal(m.maxHp,original.hp);
      assert.deepEqual(m.stats,{...original.stats,hp:original.hp,maxHp:original.hp});
      assert.deepEqual(m.activeEffects,[]);
      if (m.mobTemplateId) summary.mapped++; else summary.unmapped++;
      if (kind===4) {
        const final = themes[theme].finalBoss;
        assert.equal(m.actionTemplate,final.phase1);
        assert.deepEqual(m.phaseTemplates.map(x=>x.hpThreshold),[0.25,0.50]);
        assert.equal(m.phaseTemplates[0].template,final.phase3);
        assert.equal(m.phaseTemplates[1].template,final.phase2);
      } else {
        assert.equal(m.actionTemplate,original.actionTemplate);
        assert.equal(m.phaseTemplates,undefined);
      }
    }
  }
  assert.equal(total,[16,24,32][tier]);
  summary.checksum += output.reduce((a,b)=>a+b,0);
  summary.draws += used;
  summary.rooms += rooms.length;
  summary.mobs += total;
  summary.compositions[tier]++;
  count = layouts.write([tier,theme,...tape.map(bits)],output);
}

// Enumerate permutations of labeled rooms, even when their types coincide.
function enumerate(tier,theme,i,prefix) {
  if (i===0) {
    const tail = Array.from({length:draws[tier]-prefix.length},unit);
    trial(tier,theme,prefix.concat(tail));
    return;
  }
  for (let j=0;j<=i;j++) enumerate(tier,theme,i-1,[...prefix,(j+0.5)/(i+1)]);
}
for (let tier=0;tier<=2;tier++) {
  for (let theme=0;theme<4;theme++) enumerate(tier,theme,[3,4,6][tier],[]);
}
summary.exhaustive = count;
summary.distinctOrders = orders.map(s=>s.size);
assert.deepEqual(summary.distinctOrders,[4,20,420]);

for (let tier=0;tier<=2;tier++) {
  const first = [3,4,6][tier];
  for (let i=first;i>=1;i--) for (let j=1;j<=i;j++) {
    const q = j/(i+1);
    for (const draw of [below(q),q,above(q)]) {
      const tape = Array(draws[tier]).fill(top);
      tape[first-i] = draw;
      trial(tier,0,tape);
    }
  }
  for (const draw of [0,below(0.5),0.5,above(0.5),top]) trial(tier,0,Array(draws[tier]).fill(draw));
}
while (count<24000) {
  const tier = next()%3;
  trial(tier,next()%4,Array.from({length:draws[tier]},unit));
}

// Check the actual transition function at integer thresholds, then replay
// each transition observed in the two complete raid handoffs.
function phase(hp,cap,current,linked,want) {
  const actual = transition(hp,cap,current,linked);
  if (want!==undefined) assert.equal(actual,want);
  probes = phases.write([hp,cap,current,linked],[actual]);
}
for (const t of summary.handoffs) for (const path of [t.retained,t.copied]) {
  const cap = themes.find(x=>x.id===t.theme).finalBoss.mob.hp;
  for (const step of path) phase(step.hp,cap,step.stage,step.linked,step.phase);
}
for (let cap=1;cap<=100;cap++) for(let hp=1;hp<=cap+1;hp++)
for (let current=1;current<=3;current++) for (const linked of [0,1]) phase(hp,cap,current,linked);
while(probes<100000) phase(1+next()%1000000,1+next()%1000000,1+next()%3,next()%2);
assert.deepEqual(constants.BOSS_PHASE_THRESHOLDS,[0.5,0.25]);
console.log(JSON.stringify({layout:layouts.close(),phase:phases.close(),...summary},null,2));
