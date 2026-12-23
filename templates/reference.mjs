import assert from 'node:assert/strict';
import { grid, bits, generator } from '../measure/grid.mjs';
import { converter, BASE_ACTION_DEFINITIONS, actions, definition, kinds, makeSpell, stats } from './game.mjs';

const make = name => grid('ordered/templates/'+name);
const defs = make('definition'), rotations = make('rotation'), ids = make('name'), mobs = make('mob');
const next = generator(20261225);
const summary = {checksum:0,channelEmpty:0,damageAndHeal:0,replaced:0,overwrittenUnused:0,
  noSlots:0,normal:0,selected:0,repeat:0,unbounded:0,nonAscii:[]};
let count = 0, probes = 0;
const prefix = 'mob_spell_';

function action(d,p,h,e,s,m,t) {
  const a = definition(makeSpell(d,p,h,e,s,m,t));
  assert.equal(a.name,'Frost wave');
  assert.equal(a.description,'Mob spell: Frost wave');
  assert.equal(a.id,prefix+'frost_wave');
  if (e === 1 && !d && !(p && h) && a.isChanneling) summary.channelEmpty++;
  if (d && p && h) summary.damageAndHeal++;
  const result = [kinds.indexOf(a.actionType),Number(a.category==='offensive'),
    Number(a.damageMultiplier!==undefined),a.damageMultiplier??0,Number(a.healFlat!==undefined),a.healFlat??0,
    Number(a.isChanneling),Number(a.effect!==undefined),a.effect ? stats.indexOf(a.effect.stat) : 0,
    bits(a.effect?.modifier??0),a.effect?.duration??0,Number(a.effect?.isDebuff??false),
    Number(a.damageType==='magic'),a.cost.stamina,a.cost.mana];
  count = defs.write([d,p,h,e,s,bits(m),t],result);
  for (const x of result) summary.checksum += typeof x==='bigint' ? Number((x>>32n)^(x&0xffffffffn)) : x;
}

for (const d of [0,1,5,1000,1000000]) for (const p of [0,1]) for (const h of [0,1,7,1000000])
for (const e of [0,1,2]) for (let s=0;s<stats.length;s++) for (const m of [-1000000,-0.2,-Number.MIN_VALUE,
  0,Number.MIN_VALUE,0.2,1000000]) for (const t of [0,1,10,1000000]) action(d,p,h,e,s,m,t);
while (count<60000) {
  action(next()%2 ? 0 : next()%1000001,next()%2,next()%2 ? 0 : next()%1000001,next()%3,
    next()%5,next()/2**31-1,next()%1000001);
}
assert.ok(Number.isSafeInteger(summary.checksum));

function nameCode(name) {
  const row = converter.mobToTemplate({spellPattern:[{round:1,name}]})[0];
  assert.ok(row.actionId.startsWith(prefix));
  return row.actionId.slice(prefix.length);
}
const ascii = s => Array.from(s,x=>x.charCodeAt(0));
function named(name) {
  const id = nameCode(name);
  ids.write([name.length,...ascii(name)],[id.length,...ascii(id)]);
}
for (const s of ['','Ash-Ice','Ash Ice','Ash Icy','a      b','Été','İ','火','😀']) {
  if (/^[\x00-\x7f]*$/.test(s)) named(s);
  else summary.nonAscii.push([s,nameCode(s)]);
}
for (let i=0;i<128;i++) named(String.fromCharCode(i));
named(String.fromCharCode(...Array.from({length:256},(_,i)=>i%128)));
for (let i=0;i<4096;i++) named(String.fromCharCode(...Array.from({length:next()%35},()=>next()%128)));

const names = ['Ash-Ice','Ash Ice','ASH_ICE','Ash Icy','Mend','mend','Fire!','Fire?','', 'X','X2','Fire'];
const symbols = new Map();
const keys = names.map(s=>{
  const id = prefix+nameCode(s);
  if (!symbols.has(id)) symbols.set(id,symbols.size+1);
  return symbols.get(id);
});

function rotation(rows,split,turn) {
  // The getter records which source event the real first-round lookup reads.
  // A unique heal amount identifies each source in the definition dictionary.
  const chosen = [];
  const spells = rows.map(([round,k],i)=>({round,get name(){chosen.push(i+1);return names[k];},heal:i+1}));
  const mob = {spellPattern:spells.slice(0,split)}, extra = spells.slice(split);
  const slots = converter.mobToTemplate(mob,extra);
  const selected = chosen.slice();
  const definitions = converter.buildMobActionDefinitions(mob,extra);
  let cursor = 0;
  const origins = slots.map((s,i)=>{
    assert.equal(s.sortOrder,i);
    assert.equal(s.id,'mob-slot-'+i);
    if (s.actionId==='normal_attack') return 0;
    const origin = selected[cursor++];
    assert.equal(symbols.get(s.actionId),keys[rows[origin-1][1]]);
    return origin;
  });
  assert.equal(cursor,selected.length);
  const length = slots.length;
  summary.maxSlots = Math.max(summary.maxSlots??0,length);
  const slot = length ? (turn-1)%length+1 : 0;
  const first = slot ? origins[slot-1] : 0;
  let last = 0, key = 0;
  if (length) {
    const resolved = actions.resolveAction(slots,turn,10,10,Infinity,Infinity,Infinity,Infinity,
      [],'combatantA',definitions);
    const id = slots[slot-1].actionId;
    assert.equal(resolved.action.id,id);
    assert.equal(resolved.action,definitions[id]);
    if (first) {
      key = symbols.get(id);
      last = resolved.action.healFlat;
      summary.selected++;
      if (first!==last) {
        summary.replaced++;
        if (!origins.includes(last)) summary.overwrittenUnused++;
      }
    } else summary.normal++;
    summary.repeat += Number(turn>length);
  } else summary.noSlots++;
  probes = rotations.write([turn,rows.length,...rows.flatMap(([r,k])=>[Math.max(0,r),keys[k]])],
    [length,slot,first,key,last]);
}

rotation([],0,1);
rotation([[0,0],[-1,1]],1,1);
rotation([[1,0],[2,1]],1,1);
rotation([[1,0],[1,1]],1,1);
rotation([[1,0],[2,3],[0,1]],2,3);
rotation(Array.from({length:4096},(_,i)=>[i%3+1,i%3]),2048,1000000);
while (probes<30000) {
  const n = next()%13;
  rotation(Array.from({length:n},()=>[next()%10-1,next()%names.length]),next()%(n+1),1+next()%100);
}
// Large source lists and long rotations exercise different operations.
rotation([[1000000,0]],1,2000000);

for (let i=0;i<20000;i++) {
  const inputs = [next()%1000001,next()%2,next()%1000001,next()%2,next()%1000001,
    ...Array.from({length:6},()=>next()%1000001),next()%2];
  const [hp,a,current,b,cap,accuracy,defence,magicDefence,evasion,damageMin,damageMax,magic] = inputs;
  const raw = {id:'test',name:'Probe',hp,currentHp:a ? current:undefined,maxHp:b ? cap:undefined,
    accuracy,defence,magicDefence,evasion,damageMin,damageMax,damageType:magic?'magic':'physical',
    spellPattern:[{round:1,name:'Ash-Ice',damage:1}]};
  const extra = [{round:2,name:'Ash Ice',heal:5}];
  const result = converter.mobToTemplateCombatant(raw,extra), s = result.stats;
  assert.equal(result.id,raw.id);
  assert.equal(result.name,raw.name);
  assert.deepEqual(result.template,converter.mobToTemplate(raw,extra));
  assert.deepEqual(result.actionDefinitions,converter.buildMobActionDefinitions(raw,extra));
  for (const [key,def] of Object.entries(BASE_ACTION_DEFINITIONS)) assert.equal(result.actionDefinitions[key],def);
  for (const key of ['mana','maxMana','stamina','maxStamina']) assert.equal(result[key],Infinity);
  assert.equal(result.staminaRegenPerRound,0);
  assert.equal(result.manaRegenPerRound,0);
  summary.unbounded++;
  mobs.write(inputs,[s.hp,s.maxHp,s.attack,s.accuracy,s.defence,s.magicDefence,s.dodge,s.evasion,
    s.damageMin,s.damageMax,s.speed,Number(s.damageType==='magic')]);
}
console.log(JSON.stringify({definition:defs.close(),rotation:rotations.close(),name:ids.close(),mob:mobs.close(),
  ...summary},null,2));
