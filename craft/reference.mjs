import assert from 'node:assert/strict';
import { bits,fromBits,generator,grid } from '../measure/grid.mjs';
import { craft,rarity,tiers,item,stats,replay,key,poolCode,input,chain,floats } from './game.mjs';

const make = name=>grid('ordered/craft/'+name);
const linked = make('chain'), awards = make('bonus'), critical = make('crit');
const random = generator(20270102);
const unit = () => ((random()>>>5)*67108864+(random()>>>6))/2**53;
const tape = n => Array.from({length:n},unit);
const top = fromBits(bits(1)-1n);
const normal = [10,20,30,40,50,60,70,80,90,100];
const bases = () => normal.map(()=>random()%3 ? random()%1000001 : 0);
const summary = {chains:0,checksum:0,series:0,continuations:0,tiers:[0,0,0,0],initialCalls:0,allCalls:0,
  afterCrit:0,nextTiersDiffer:0,earlierTotalsDiffer:0,
  awards:0,duplicates:0,criticals:0,oddDrawCounts:0,costs:[0,0,0,0],examples:{}};
const statsFor = v=>craft.getEligibleBonusStats(v.itemType,v.baseStats,v.slot);
const fold = b=>Number((b>>32n)^(b&0xffffffffn));
const absent = [undefined,NaN,Infinity,null];

function award(kind,slot,base,rank,mask,s,t,reset,count,label) {
  const data = item(kind,slot,base);
  const pool = statsFor(data);
  const n = pool.length ? rarity.getBonusSlotCount(tiers[rank]) : 0;
  const supplied = s.map((x,i)=>mask&(1<<i)?x:absent[(mask+i)%4]);
  reset(t);
  const value = rarity.rollBonusStatsForRarity({...data,rarity:tiers[rank],
    statRolls:supplied.filter((_,i)=>!(i%2)),bonusPercentRolls:supplied.filter((_,i)=>i%2)});
  const used = count();
  assert.equal(value===null,n===0);
  assert.equal(used,supplied.slice(0,2*n).filter(x=>!Number.isFinite(x)).length);
  const totals = stats.map(stat=>value?.[stat]??0);
  const picks = new Array(8).fill(0);
  const sum = new Array(12).fill(0);
  reset(t);
  for (let i=0;i<n;i++) {
    const p = craft.rollBonusStat(pool,data.baseStats,{statRoll:supplied[2*i],bonusPercentRoll:supplied[2*i+1]});
    const k = key(p.stat);
    assert.ok(k>0);
    picks[2*i] = k;
    picks[2*i+1] = p.value;
    sum[k-1] += p.value;
  }
  assert.equal(count(),used);
  assert.deepEqual(sum,totals);
  summary.duplicates += +(n>Object.keys(value??{}).length);
  summary.oddDrawCounts += +(used%2===1);
  summary.awards = awards.write([kind,slot,...base,rank,mask,...s.map(bits),...t.map(bits)],
    [poolCode(pool),n,used,...picks.map((x,i)=>i%2?bits(x):x),...totals.map(bits)]);
  if (label) summary.examples[label]={id:summary.awards,rank,mask,used,picks,totals};
}

function crit(kind,slot,base,skill,need,luck,ip,value,op,override,mask,s,t,reset,count,label) {
  const data = {...item(kind,slot,base),skillLevel:skill,requiredLevel:need,luckStat:luck,
    championMultiplier:ip?value:undefined};
  const rolls = s.map((v,i)=>mask&(1<<i)?v:absent[(i+mask)%4]);
  reset(t);
  const result = craft.calculateCraftingCrit(data,
    {critRoll:rolls[0],statRoll:rolls[1],bonusPercentRoll:rolls[2]},
    {championMultiplier:op?override:undefined});
  const used = count();
  const chosen = op?override:ip?value:1;
  const factor = Number.isFinite(chosen)?Math.max(1,chosen):1;
  const pool = statsFor(data);
  const n = pool.length ? (result.isCrit?3:1) : 0;
  assert.equal(used,rolls.slice(0,n).filter(x=>!Number.isFinite(x)).length);
  const tier = tiers.indexOf(result.rarity);
  assert.equal(result.isCrit,tier>0);
  assert.equal(result.bonusStat===null,tier===0);
  assert.equal(result.bonusValue===null,tier===0);
  summary.costs[used]++;
  summary.criticals = critical.write([kind,slot,...base,skill,need,luck,ip,bits(value),op,bits(override),
    mask,...s.map(bits),...t.map(bits)],[poolCode(pool),bits(factor),bits(result.critChance),
    bits(result.rareCraftChance),bits(result.epicCraftChance),tier,+result.isCrit,
    key(result.bonusStat),bits(result.bonusValue??0),used]);
  if (label) summary.examples[label]={id:summary.criticals,factor,used,result};
}

function series(kind,slot,base,skill,need,luck,champion,length,reset,count,prefix=[],label) {
  const data = input(kind,slot,base,skill,need,luck,champion);
  const stream = prefix.concat(tape(9*length-prefix.length));
  let pos=0, lastHit=false;
  summary.series++;
  if (label) summary.examples[label]={prefix,rows:[]};
  for (let i=0;i<length;i++) {
    const t = stream.slice(pos,pos+9), result = new Array(22);
    chain(data,t,reset,count,result);
    const [tier,success] = result;
    assert.ok(tier>=0 && tier<=3);
    assert.equal(success,+(tier>0));
    assert.equal(result[7],kind===0 ? 0 : success?3:1);
    assert.equal(result[8],result[7]+2*tier);
    assert.equal(result[9],tier);
    assert.ok(result.every(Number.isFinite));
    const fields = result.map((x,j)=>floats(j)?bits(x):x);
    summary.checksum += fields.reduce((sum,v,j)=>sum+(floats(j)?fold(v):v),0);
    summary.chains = linked.write([kind,slot,...base,skill,need,luck,champion,...t.map(bits)],fields);
    if (i) summary.continuations++;
    summary.tiers[tier]++;
    summary.initialCalls += result[7];
    summary.allCalls += result[8];
    if (label) summary.examples[label].rows.push({id:summary.chains,pos,result});
    if (lastHit) {
      // Change only the previous craft's discarded pair. This is a local
      // two-item counterfactual. Do not let it alter the next recorded row.
      reset(stream.slice(pos-2,pos+1));
      const other = craft.calculateCraftingCrit(data);
      summary.afterCrit++;
      summary.nextTiersDiffer += +(tiers.indexOf(other.rarity)!==tier);
      if (label) summary.examples[label].earlierTier = other.rarity;
    }
    if (success) {
      reset(t.slice(1));
      const earlier = rarity.rollBonusStatsForRarity({...data,rarity:tiers[tier]});
      assert.equal(count(),2*tier);
      summary.earlierTotalsDiffer += +stats.some((stat,k)=>(earlier?.[stat]??0)!==result[10+k]);
    }
    lastHit = Boolean(success);
    pos += result[8];
  }
}

replay((reset,count)=>{
  const explicit = [0,0.1,0.4,0.9,0.8,0.2,1,2];
  const fallback = [0.95,0.55,0.2,0.1,0.01,0.51,0.7,0.9];
  award(1,7,normal,4,0b10011001,explicit,fallback,reset,count,'partial');
  award(2,12,normal,4,0,explicit,fallback,reset,count,'backpack');
  for (let kind=0;kind<=2;kind++) for (let slot=0;slot<=12;slot++) {
    for (let rank=0;rank<=4;rank++) for (let mask=0;mask<=255;mask++) {
      award(kind,slot,normal,rank,mask,explicit,fallback,reset,count);
    }
  }
  while (summary.awards<65536) {
    award(1+random()%2,random()%13,bases(),random()%5,random()%256,
      Array.from({length:8},()=>unit()*4-2),tape(8),reset,count);
  }
  crit(1,7,normal,10,10,0,1,10,1,Infinity,7,[0.1,0,0],tape(3),reset,count,'nonfinite');
  crit(1,7,normal,10,10,0,1,10,0,Infinity,7,[0.1,0,0],tape(3),reset,count,'inputOnly');
  const factors = [-10,0,1,1.1,1.5,10,Infinity,-Infinity,NaN];
  for (const x of factors) for (const y of factors) for (const ip of [0,1]) for (const op of [0,1]) {
    for (const p of [0.0005,0.005,0.05]) for (const off of [-1n,0n,1n]) for (let mask=0;mask<8;mask++) {
      const d = fromBits(bits(p)+off);
      crit(1,7,normal,10,10,0,ip,x,op,y,mask,[d,2,-1],[d,0.1,top],reset,count);
    }
  }
  while (summary.criticals<50000) {
    crit(random()%3,random()%13,bases(),random()%101,random()%101,random()%1000001,
      random()%2,unit()*20-10,random()%2,unit()*20-10,random()%8,
      [unit()*1.2-0.1,unit(),unit()],tape(3),reset,count);
  }
  for (const d of [fromBits(bits(0.375)-1n),0.375,fromBits(bits(0.375)+1n)]) {
    crit(1,7,normal,10,0,0,1,2,1,2.5,7,[d,0,0],[0,0,0],reset,count,
      d===0.375?'halfStep':'');
  }
  // Nullish options select the input value. A present nonfinite option
  // selects the fallback of one, which can differ from the input.
  const args = input(1,7,normal,10,10,0,0);
  const rolls = {critRoll:0.1,statRoll:0,bonusPercentRoll:0};
  const run = (value,override) => craft.calculateCraftingCrit(
    {...args,championMultiplier:value},rolls,{championMultiplier:override});
  assert.deepEqual(run(10,null),run(10,undefined));
  assert.deepEqual(run(null,null),run(1,undefined));
  assert.equal(run(10,null).rarity,'uncommon');
  assert.equal(run(10,Infinity).rarity,'common');
  series(1,7,normal,10,10,0,0,2,reset,count,[0.025,0.89,0,0.00025,0.99,0.8],'discard');
  for (const kind of [0,1,2]) for (let slot=0;slot<=12;slot++) for (const champion of [0,1]) {
    for (const roll of [0,0.0005,0.005,0.05,top]) {
      series(kind,slot,normal,10,10,0,champion,1,reset,count,[roll,top,top,0,0,0.5,0.5,top,top]);
    }
  }
  while (summary.chains<100000) {
    series(random()%8===0?0:1+random()%2,random()%13,bases(),random()%101,random()%101,
      random()%2 ? random()%101 : random()%1000001,random()%2,Math.min(4,100000-summary.chains),
      reset,count);
  }
});
assert.equal(linked.close(),summary.chains);
assert.equal(critical.close(),summary.criticals);
assert.equal(awards.close(),summary.awards);
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify(summary,null,2));
