import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { filterAndWeightMobsByTier as filter, getHighestUnlockedTier, resolveZoneTiers,
  selectTierWithBleedthrough, withPicker } from './game.mjs';

const make = name => grid('ordered/spawns/'+name);
const picks = make('pick'), shifts = make('shift'), groups = make('pool');
const next = generator(20261223);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const top = fromBits(bits(1)-1n);
const around = x => [-1n,0n,1n].map(k => fromBits(bits(x)+k)).filter(v => v>=0 && v<1);
const cuts = [0,top,...[0.1,0.25,0.75,0.9].flatMap(around)];
const route = JSON.parse(readFileSync('ordered/spawns/routes.json','utf8')).cases;
const summary = {checksum:0,noDraw:0,zeroWeight:0,zeroDraw:0,nonzeroDraw:0,changedByStrict:0,
  different:0,bothPicked:0,differentNonempty:0,eligibleRows:0,missingTop:0,examples:{}};
let pickCount = 0, groupCount = 0;

function displacement(selected,config,draw) {
  let used = 0;
  const target = selectTierWithBleedthrough(selected,config,() => {used++; return draw;});
  assert.equal(used,Number(Object.keys(resolveZoneTiers(config)).length > 0));
  return {used,target};
}

for (const [low,high] of [[0,0],[1,1],[1,4],[1,5],[3,8],[1,1000000],[999999,1000000]]) {
  const config = high === 0 ? {} : {[low]:0,[high]:100};
  for (const selected of [0,1,2,3,4,5,6,7,8,999998,999999,1000000]) for (const draw of cuts) {
    const {target,used} = displacement(selected,config,draw);
    shifts.write([selected,low,high,bits(draw)],[target,used]);
  }
}

const item = (tier,weight,index) => ({id:String(index),index,explorationTier:tier,encounterWeight:weight});
const total = rows => rows.reduce((sum,m)=>sum+Math.max(0,m.encounterWeight),0);

withPicker(pick => {
  function selection(weights,draw) {
    const items = weights.map((w,i)=>item(1,w,i+1));
    const {index,used} = pick(items,draw);
    const amount = total(items);
    assert.equal(used,Number(amount>0));
    assert.equal(index===0,used===0);
    if (!used) summary.noDraw++;
    if (index && weights[index-1]<=0) {
      summary.zeroWeight++;
      if (draw === 0) summary.zeroDraw++;
      else {
        summary.nonzeroDraw++;
        summary.examples.nonzero ??= {weights,draw,index};
      }
    }
    if (used) {
      let left = amount*draw;
      let strict = weights.length;
      for (let i=0; i<weights.length; i++) {
        left -= Math.max(0,weights[i]);
        if (left<0) {strict = i+1;break;}
      }
      summary.changedByStrict += Number(strict !== index);
    }
    summary.checksum += index+used;
    pickCount = picks.write([weights.length,bits(draw),...weights.map(bits)],[index,used]);
  }

  for (const w of [[],[-1,0],[0,100],[-5,100],[1,0,1],[0.1,0.2,0.3,0],[0,Number.MIN_VALUE],
                   [1,1,2,0],[1000000,0.1,0.2,0.3,0]]) {
    for (const draw of [0,Number.MIN_VALUE,top,...[0.25,0.5,0.75].flatMap(around)]) selection(w,draw);
  }
  selection([...Array(4095).fill(0),1],top);
  while (pickCount<100000) {
    const w = Array.from({length:next()%17},()=>[0,-1,0.1,0.2,0.3,1,3.5,10,next()%1000][next()%9]);
    const amount = w.reduce((a,b)=>a+Math.max(0,b),0);
    let draw = unit();
    if (amount>0 && pickCount%3 === 0) {
      const n = next()%w.length;
      const subtotal = w.slice(0,n+1).reduce((a,b)=>a+Math.max(0,b),0);
      draw = Math.min(top,subtotal/amount);
    }
    selection(w,draw);
  }

  function pool(progress,config,entries,a,b,observed) {
    const mobs = entries.map(([tier,weight],i)=>item(tier,weight,i+1));
    const highest = getHighestUnlockedTier(progress,config);
    const {target,used} = displacement(highest,config,a);
    const retained = filter(mobs,progress,config);
    summary.eligibleRows += retained.length;
    summary.missingTop += Number(retained.length>0 && !retained.some(m=>m.explorationTier===highest));
    const at = (list,k) => list.filter(m => m.explorationTier===k);
    let direct = at(mobs,target);
    if (!direct.length) direct = at(mobs,highest);
    if (!direct.length) direct = mobs;
    direct = filter(direct,100,Object.fromEntries(direct.map(m=>[m.explorationTier,0])));
    let ambush = at(retained,target);
    if (!ambush.length) {
      let lower = 0;
      for (const m of retained) if (m.explorationTier<target) lower = Math.max(lower,m.explorationTier);
      ambush = lower ? at(retained,lower) : retained;
    }
    const result = (list,skipped,probe) => {
      const chosen = pick(list,used ? b : a);
      const draws = skipped ? 0 : used+chosen.used;
      if (probe) {
        const ids = list.map(m=>entries[m.index-1][2]);
        assert.deepEqual(ids,probe.candidateIds);
        assert.deepEqual(list.map(m=>m.encounterWeight),probe.weights);
        assert.equal(chosen.index ? entries[chosen.index-1][2] : null,probe.chosenMobId);
        assert.equal(draws,probe.drawCount);
        assert.equal(skipped ? null : target,probe.displacedTier);
      }
      return [list.length,bits(total(list)),chosen.index,draws];
    };
    const d = result(direct,false,observed?.directCombat);
    const x = result(ambush,!retained.length,observed?.ambush);
    summary.different += Number(d[2]!==x[2]);
    if (d[2] && x[2]) {
      summary.bothPicked++;
      summary.differentNonempty += Number(d[2]!==x[2]);
    }
    const tiers = Object.entries(resolveZoneTiers(config));
    groupCount = groups.write([bits(progress),bits(a),bits(b),tiers.length,...tiers.flatMap(([k,t])=>[Number(k),bits(t)]),
      mobs.length,...mobs.flatMap(m=>[m.explorationTier,bits(m.encounterWeight)])],
      [highest,target,used,retained.length,...retained.flatMap(m=>[m.index,bits(m.encounterWeight)]),...d,...x]);
  }

  const byTier = [1,2,3,4].map(k=>[k,100,'m'+k]);
  for (const [key,entries] of [['lockedHigherTier095',byTier],['lockedHigherTier080',byTier],
    ['configuredHoles',byTier.slice(0,2)],['zeroDraw',[[1,0,'z0'],[1,100,'z1']]],
    ['emptyEligibleAmbush',[byTier[1]]]]) {
    const probe = route[key];
    pool(probe.progress,probe.zoneTiers,entries,probe.rolls[0] ?? 0.5,probe.rolls[1] ?? 0.5,probe);
  }
  for (const config of [null,{}, {1:0,2:50,4:25},{1:10,3:1,5:12},{10:0,1000000:10}]) {
    for (const progress of [-1,0,1,10,12,25,50,75,100,...[25,50,75].flatMap(x=>
      [-1n,1n].map(k=>fromBits(bits(x)+k)))]) {
      for (const draw of cuts) pool(progress,config,byTier,draw,0.5);
    }
  }
  pool(200,{1:0,2:100},Array.from({length:4096},(_,i)=>[1+i%2,1]),0.5,top);
  while (groupCount<50000) {
    const config = {};
    for (let i=1; i<=6; i++) if (next()%4) config[i] = next()%101;
    const entries = Array.from({length:next()%13},()=>[1+next()%7,[0,-2,0.1,0.5,1,2,3,10,1000000][next()%9]]);
    pool(next()%101,config,entries,unit(),unit());
  }
});
console.log(JSON.stringify({pick:picks.close(),shift:shifts.close(),pool:groups.close(),...summary},null,2));
