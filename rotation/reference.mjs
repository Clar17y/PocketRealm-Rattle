import assert from 'node:assert/strict';
import { bits, generator, grid } from '../measure/grid.mjs';
import { actions, BASE_ACTION_DEFINITIONS, converter } from '../measure/combat.mjs';
import { prepare, project, key } from './game.mjs';

const next=generator(20270112), source=grid('ordered/rotation/build'), ids=grid('ordered/rotation/id');
const summary={rows:0,names:0,sources:0,slots:0,places:0,unavailable:0,empty:0,tooSmall:0,
  selected:0,changedSource:0,unusedWinner:0,crossList:0,zeroRoundWinner:0,refusedChanges:0,
  normal:0,resolutions:0,checksum:0,examples:{}};
const bytes = text => Array.from(text,x=>x.charCodeAt(0));
const rawStats=[15,1,10,1,25,70,4,5,8,1,10,0];
const spell=(r,name,damage=0,h=0,heal=0,e=0,stat=0,m=0,d=0)=>[r,name,damage,h,heal,e,stat,m,d];
const damage=spell(1,'Ice-Arc',7);
const heal=spell(2,'ice Arc',0,1,17);
const contact=spell(1,'Ice Arc',10,1,0,2,3,-0.25,4);
const prefix='mob_spell_';
assert.ok(Object.keys(BASE_ACTION_DEFINITIONS).every(k=>!k.startsWith(prefix)));

function identifier(word) {
  const [slot]=converter.mobToTemplate({spellPattern:[{round:1,name:word}]});
  assert.equal(slot.actionId,key(word));
  summary.names=ids.write([word.length,...bytes(word)],[slot.actionId.length,...bytes(slot.actionId)]);
}

for (let i=0;i<128;i++) identifier(String.fromCharCode(i));
for (const word of ['',damage[1],heal[1],contact[1],'x'.repeat(256),' ! '.repeat(85)]) identifier(word);
for (let i=0;i<2048;i++) identifier(String.fromCharCode(...Array.from({length:next()%35},()=>next()%128)));

// The original first-match lookup reads the name of its selected spell.
// A second pass with boxed names distinguishes equal strings by source identity.
function trace(group, value, sources) {
  const observations=[];
  const taps=sources.map(([round,name],i)=>({round,get name(){observations.push(i+1);return name;}}));
  const n=group.mob.spellPattern.length;
  assert.deepEqual(converter.mobToTemplate({spellPattern:taps.slice(0,n)},taps.slice(n)),value.template);
  const boxes=sources.map(s=>new String(s[1]));
  const marked=group.mob.spellPattern.concat(group.extra).map((s,i)=>({...s,name:boxes[i]}));
  const defs=converter.buildMobActionDefinitions({spellPattern:marked.slice(0,n)},marked.slice(n));
  return {observations,boxes,defs};
}

function sample(entries,split,capacity,stats=rawStats,label) {
  const id=1+next()%1000000,name=1+next()%1000000;
  const group=prepare(id,name,stats,entries.slice(0,split),entries.slice(split));
  const out=[];
  const value=project(group,capacity,out);
  const {observations,boxes,defs}=trace(group,value,entries);
  for (const [k,base] of Object.entries(BASE_ACTION_DEFINITIONS)) assert.equal(value.actionDefinitions[k],base);
  const firsts=new Map(),seen=new Set(observations);
  let cursor=0;
  for (const [i,s] of entries.entries()) {
    const keyId=key(s[1]);
    if (!firsts.has(keyId)) firsts.set(keyId,i+1);
    const current=value.actionDefinitions[keyId];
    assert.equal(current.id,keyId);
    assert.equal(current.description,'Mob spell: '+current.name);
    const [canonical,last]=out.slice(22+17*i,24+17*i);
    assert.equal(firsts.get(keyId),canonical);
    assert.equal(boxes.indexOf(defs[keyId].name)+1,last);
    assert.equal(current.name,entries[last-1][1]);
    if (current.effect) assert.equal(current.effect.name,current.name);
  }
  assert.deepEqual(Object.keys(value.actionDefinitions).filter(k=>k.startsWith(prefix)),[...firsts.keys()]);
  const n=value.template.length;
  const ready=n<=capacity;
  summary.sources+=entries.length;
  summary.empty+=+(entries.length===0);
  summary.unavailable+=+(n===0);
  summary.tooSmall+=+!ready;
  summary.slots+=n;
  summary.places+=ready?n:0;
  for (const [j,s] of value.template.entries()) {
    assert.equal(s.id,'mob-slot-'+j);
    assert.equal(s.sortOrder,j);
    const pos=22+17*entries.length+4*j;
    if (s.actionId==='normal_attack') {
      summary.normal++;
      if (ready) assert.deepEqual(out.slice(pos,pos+4),[j,0,0,0]);
    } else {
      const original=observations[cursor++];
      const handle=firsts.get(s.actionId);
      const final=boxes.indexOf(defs[s.actionId].name)+1;
      assert.equal(key(entries[original-1][1]),s.actionId);
      if (ready) assert.deepEqual(out.slice(pos,pos+4),[j,original,handle,final]);
      summary.selected++;
      if (original!==final) {
        summary.changedSource++;
        summary.unusedWinner+=+!seen.has(final);
        summary.crossList+=+(original<=split && final>split);
        summary.zeroRoundWinner+=+(entries[final-1][0]===0);
        summary.refusedChanges+=+!ready;
      }
    }
  }
  assert.equal(cursor,observations.length);
  if (n) for (const turn of [1,n,n+1,2*n+1]) {
    const slot=value.template[(turn-1)%n];
    const action=actions.resolveAction(value.template,turn,10,10,Infinity,Infinity,Infinity,Infinity,
      [],'combatantA',value.actionDefinitions);
    assert.equal(action.action,value.actionDefinitions[slot.actionId]);
    summary.resolutions++;
  }
  assert.equal(out.length,22+17*entries.length+(ready?4*n:0));
  const args=[id,name,...stats,split,entries.length-split,capacity];
  for (const [r,word,d,p,h,e,s,m,t] of entries) {
    args.push(r,word.length,...bytes(word),d,p,h,e,s,bits(m),t);
  }
  if (label) summary.examples[label]={id:summary.rows+1,split,capacity,entries,stats,aliases:out.slice(22,22+17*entries.length),
    slots:out.slice(22+17*entries.length),required:n,fit:ready};
  for (let i=14;i<20;i++) out[i]=bits(out[i]);
  for (let i=0;i<entries.length;i++) {
    const index=22+17*i+11;
    out[index]=bits(out[index]);
  }
  for (const word of out) summary.checksum+=typeof word==='bigint'?Number((word^(word>>32n))&0xffffffffn):word;
  summary.rows=source.write(args,out);
}

sample([],0,1,rawStats,'empty');
sample([damage,heal],1,2,rawStats,'collision');
sample([damage,contact,spell(0,'Ice_Arc',0,1,17)],1,5,rawStats,'unused');
sample([damage,heal],1,1,rawStats,'short');
sample([spell(0,'')],0,0,rawStats,'invalidRound');
sample([spell(1,'x',7,1,2,1),spell(2,'y',0,0,0,1)],1,2,rawStats,'channel');
sample(Array.from({length:128},(_,i)=>spell(2*i+2,'X'.repeat(255)+(i%2?'!':'-'),i,1,i,2,4,-1,3)),
  64,256,[1000000,1,0,1,1000000,1000000,0,1000000,1000000,1,1000000,1]);
const names=['','!','?','Ice-Arc','ice Arc','Ice_Arc','IceArc','Mend','mend','Spike','Strong','0','1','Tap!'];
while (summary.rows<8192) {
  const n=next()%13;
  const list=Array.from({length:n},()=>spell(next()%13,names[next()%names.length],next()%2?next()%200:0,
    next()%2,next()%2?next()%200:0,next()%3,next()%5,[-1,-0.5,0,1,0.75,Number.MIN_VALUE][next()%6],next()%101));
  const s=[next()%1001,next()%2,next()%1001,next()%2,next()%1001,...Array.from({length:6},()=>next()%1001),next()%2];
  sample(list,next()%(n+1),next()%16===0?next()%12:16,s);
}
assert.equal(summary.rows,source.close());
assert.equal(summary.names,ids.close());
assert.ok(Number.isSafeInteger(summary.checksum));
console.log(JSON.stringify(summary,null,2));
