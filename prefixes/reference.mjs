import assert from 'node:assert/strict';
import { grid, generator, bits, fromBits } from '../measure/grid.mjs';
import { definitions,keys,withPrefix,applyMobPrefix,generatePrefixSpells,buildEncounterRaidMob,
  applyMobEventModifiers,applyEncounterRoleModifiers,resolveEncounterRoleActionTemplate } from './game.mjs';

const next = generator(20261224);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const make = k => grid('ordered/prefixes/'+k);
const stats = make('stats'), spells = make('spell'), queries = make('query'), raids = make('raid');
const edges = make('edge');
const fields = ['hp','accuracy','defence','magicDefence','evasion','damageMin','damageMax','xpReward'];
const frequencies = Array(11).fill(0);
const summary = {checksum:0,frequencies,ratiosDiffer:0,statsDiffer:0,generatedWins:0,
  firstBaseWins:0,hpOrder:0,damageOrder:0,spellOrder:0,examples:{}};
const template = {id:'m',name:'Probe',level:3,hp:85,accuracy:40,defence:10,magicDefence:4,evasion:1,
  damageMin:5,damageMax:13,damageType:'physical',xpReward:25,spellPattern:[]};
let count = 0,spellCount = 0,raidCount = 0;
const top = fromBits(bits(1)-1n);
const total = definitions.reduce((acc,x)=>acc+x.weight,100);
assert.equal(total,156);
assert.deepEqual(keys,[null,'weak','frail','tough','gigantic','swift','ferocious','shaman','venomous',
  'ancient','spectral']);
let running = 100;
const centers = [50/total], cuts = [0,top];
for (const def of definitions) {
  const cut = bits(running/total);
  cuts.push(...[-1n,0n,1n].map(x=>fromBits(cut+x)));
  centers.push((running+def.weight/2)/total);
  running += def.weight;
}

function project(mob,draw,apply,target=stats) {
  const p = apply(mob,draw);
  const k = keys.indexOf(p.mobPrefix);
  const def = definitions[k-1];
  const name = k ? def.displayName+' '+mob.name : mob.name;
  assert.ok(k>=0);
  assert.equal(p.name,name);
  assert.equal(p.mobDisplayName,name);
  assert.equal(p.level,mob.level);
  const pattern = p.spellPattern;
  const damage = pattern[0]?.damage ?? 0;
  const first = pattern[0]?.round ?? 0;
  const last = pattern.at(-1)?.round ?? 0;
  if (pattern.length) {
    const spell = def.spellTemplate;
    assert.equal(pattern.length,1+Math.floor((100-spell.startRound)/spell.interval));
    for (let i=0; i<pattern.length; i++) {
      const s = pattern[i];
      assert.ok(s.name === spell.actionName && s.round === first+i*spell.interval && s.damage === damage);
    }
  }
  const result = [k,...fields.map(f=>p[f]),Number(p.damageType==='magic'),bits(p.dropChanceMultiplier),
    pattern.length,first,last,damage];
  const id = target.write([bits(draw),...fields.map(f=>mob[f]),Number(mob.damageType==='magic')],result);
  if (target === edges) return k;
  count = id;
  frequencies[k]++;
  for (const v of result) summary.checksum += typeof v==='bigint' ? Number((v>>32n)^(v&0xffffffffn)) : v;
  if (k) {
    let changed = false;
    const exact = {};
    for (const f of fields) {
      const rate = f==='xpReward' ? def.xpMultiplier : def.statMultipliers[f] ?? 1;
      const min = ['hp','damageMin','damageMax','xpReward'].includes(f) ? 1 : 0;
      exact[f] = Math.max(min,Math.floor(mob[f]*Math.round(rate*100)/100));
      if (f==='damageMax') exact[f] = Math.max(exact[f],exact.damageMin);
      if (p[f] !== exact[f]) {
        changed = true;
        summary.ratiosDiffer++;
        summary.examples.floor ??= {id:count,key:p.mobPrefix,field:f,raw:mob[f],rate,actual:p[f],exact:exact[f]};
      }
    }
    summary.statsDiffer += Number(changed);
  }
  return k;
}

withPrefix(apply=>{
  // Bracket the actual transition, including early changes on multiplication.
  let boundary = 100;
  summary.early = [];
  for (let i=0;i<definitions.length;i++) {
    const q = bits(boundary/total);
    const observed = [-2n,-1n,0n,1n,2n].map(j=>project(template,fromBits(q+j),apply,edges));
    assert.equal(observed[0],i);
    assert.equal(observed[4],i+1);
    if (observed[1]===i+1) summary.early.push(boundary);
    boundary += definitions[i].weight;
  }
  for (const draw of cuts) project(template,draw,apply);
  for (let k=0;k<centers.length;k++) for (const n of [0,1,2,3,5,10,45,90,100,999999,1000000]) {
    const mob = {...template,...Object.fromEntries(fields.map(f=>[f,n]))};
    assert.equal(project(mob,centers[k],apply),k);
    assert.equal(project({...mob,damageMax:0,damageType:'magic'},centers[k],apply),k);
  }
  while (count<100000) {
    const mob = {...template,...Object.fromEntries(fields.map(f=>[f,next()%1000001])),
      damageType:next()%2 ? 'physical':'magic'};
    project(mob,unit(),apply);
  }
});
assert.ok(Number.isSafeInteger(summary.checksum));

function spell(first,gap,kind,low,high,multiplier,i) {
  const t = {startRound:first,interval:gap,damageFormula:['min','max','avg'][kind],
    damageMultiplier:multiplier,actionName:'Test'};
  const out = generatePrefixSpells(t,low,high);
  assert.ok(out.every((s,j)=>s.name==='Test' && s.round===first+j*gap && s.damage===out[0].damage));
  spellCount = spells.write([Math.max(0,first),Math.max(0,gap),kind,low,high,bits(multiplier),i],
    [out.length,out[i]?.round ?? 0,out[i]?.damage ?? 0]);
}
for (const first of [-1,0,1,2,3,99,100,101,1000000]) for (const gap of [-1,0,1,2,3,4,99,100,1000000])
for (const kind of [0,1,2]) for (const i of [0,1,2,24,32,49,98,99,100]) {
  spell(first,gap,kind,5,10,1.2,i);
}
while (spellCount<50000) spell(next()%110,next()%10,next()%3,next()%3000001,next()%3000001,unit()*10,next()%101);

for (const [k,key] of keys.entries()) {
  const originals = [7,3,2,3,0,NaN,Infinity,-2,101,100,42,1000000];
  const source = originals.map((round,i)=>({round,name:'base-'+(i+1),damage:99}));
  const raw = {...template,spellPattern:source};
  const result = applyMobPrefix(raw,key);
  if (!k) {
    for (const code of [null,undefined,'unknown']) {
      const p = applyMobPrefix(raw,code);
      assert.deepEqual(p,result);
      assert.equal(p.spellPattern,source);
    }
    continue;
  }
  assert.ok(result.spellPattern.every((s,i,a)=>Number.isFinite(s.round) && s.round>0 &&
    (i===0 || s.round>a[i-1].round)));
  const rounds = originals.map(x=>Number.isInteger(x) && x>0 ? x : 0);
  for (const round of [...Array.from({length:102},(_,j)=>j+1),1000000]) {
    const s = result.spellPattern.find(x=>x.round===round);
    const index = s ? source.indexOf(s)+1 : 0;
    const generated = Number(s!==undefined && index===0);
    if (generated) {
      assert.equal(s.name,definitions[k-1].spellTemplate.actionName);
      if (rounds.includes(round)) summary.generatedWins++;
    }
    if (index) {
      assert.equal(index,rounds.indexOf(round)+1);
      if (round===3) summary.firstBaseWins++;
    }
    queries.write([k,round,rounds.length,...rounds],[generated,index]);
  }
}
const long = [...Array(4095).fill(0),100];
const large = applyMobPrefix({...template,spellPattern:long.map((round,i)=>({round,name:String(i)}))},'weak');
assert.deepEqual(large.spellPattern,[{round:100,name:'4095'}]);
queries.write([1,100,long.length,...long],[0,long.length]);

function raid(mob,k,slot) {
  const type = mob.damageType;
  const role = 'trash';
  const actionTemplate = resolveEncounterRoleActionTemplate({role,damageType:type,familyName:null,mobName:mob.name});
  const r = buildEncounterRaidMob({slot,prefix:keys[k],role},{...mob,actionTemplate});
  const s = r.stats;
  assert.equal(r.id,'encounter-mob-'+slot);
  assert.equal(r.mobTemplateId,mob.id);
  assert.equal(r.name,mob.name);
  assert.equal(r.prefix,keys[k]);
  assert.equal(r.role,role);
  assert.equal(r.actionTemplate,actionTemplate);
  assert.deepEqual(r.activeEffects,[]);
  const common = [mob.hp,mob.accuracy,mob.defence,mob.magicDefence,mob.evasion,mob.damageMin,mob.damageMax,
    Number(type==='magic')];
  raidCount = raids.write([...common,Number(mob.critChance!==undefined),bits(mob.critChance??0),
    Number(mob.critMultiplier!==undefined),bits(mob.critMultiplier??0)],
    [r.hp,r.maxHp,s.hp,s.maxHp,s.attack,s.accuracy,s.defence,s.magicDefence,s.dodge,s.evasion,s.damageMin,
     s.damageMax,s.speed,Number(s.damageType==='magic'),Number(s.critChance!==undefined),bits(s.critChance??0),
     Number(s.critDamage!==undefined),bits(s.critDamage??0)]);
  return r;
}

const view = m => [m.hp,m.damageMin,m.damageMax,m.spellPattern[0]?.damage ?? 0];
for (const [k,key] of keys.entries()) for (const factor of [0.5,1.5,2]) for (let hp=1; hp<=200; hp++) {
  const source = {...template,hp};
  const mods = {mobHpMultiplier:factor,mobDamageMultiplier:factor};
  const direct = applyMobPrefix(applyMobEventModifiers(source,mods),key);
  const room = applyMobEventModifiers(applyMobPrefix(source,key),mods);
  summary.hpOrder += Number(direct.hp!==room.hp);
  summary.damageOrder += Number(direct.damageMin!==room.damageMin || direct.damageMax!==room.damageMax);
  summary.spellOrder += Number(direct.spellPattern[0]?.damage!==room.spellPattern[0]?.damage);
  const state = raid(applyEncounterRoleModifiers(room,'trash'),k,hp);
  if (factor===1.5 && hp===85 && ['weak','shaman'].includes(key)) {
    summary.examples[key] = {direct:view(direct),room:view(room),action:state.actionTemplate};
  }
}
while (raidCount<50000) {
  const m = {...template,...Object.fromEntries(fields.map(f=>[f,next()%3000001])),
    damageType:next()%2 ? 'magic':'physical',critChance:[undefined,0,0.05,0.2][next()%4],
    critMultiplier:[undefined,0,1.5,-1.5,2][next()%5]};
  raid(m,0,raidCount);
}
console.log(JSON.stringify({stats:stats.close(),edge:edges.close(),spell:spells.close(),query:queries.close(),raid:raids.close(),
  ...summary},null,2));
