import assert from 'node:assert/strict';
import { generator, grid } from '../measure/grid.mjs';
import { codes, prepare, project } from './game.mjs';

const next = generator(20270113);
const choose = list => list[next()%list.length];
const round = grid('ordered/raidround/round'), pin = grid('ordered/raidround/pin');
const counts = {rows:0, players:0, enemies:0, hitCalls:0, damageCalls:0, critCalls:0,
  changes:0, absent:0, exhausted:0, rooted:0, heals:0, both:0, fullTape:0, maxParty:0,
  response:Array(6).fill(0), actions:Array(12).fill(0), checksum:0, examples:{}};
const tapeOf = n => Array.from({length:n},()=>[choose([0,499,500,999,next()%1000]),1+next()%1024,next()%2]);
const player=(k,hp=1000,def=0)=>[hp,100,100,k,def,0,0,0,0,0,0];
const mob=(hp=1000,def=0,magic=0)=>[hp,def,magic,0,0];
const hit=[499,10,0],miss=[500,10,0];

function probe(turn,players,enemies,tape,destination) {
  const n=players.length, m=enemies.length;
  assert.equal(tape.length,n+m);
  const g=prepare(turn,players,enemies,tape), out=[];
  const {result,calls}=project(g,out,0,true);
  const phases=result.roundLog.phases;
  assert.equal(out.length,10+17*n+5*m);
  assert.ok(out.every(v=>Number.isSafeInteger(v)&&v>=0));
  assert.equal(result.roomCleared,result.mobsAfter.length===0);
  assert.equal(result.allPlayersDead,result.participantResults.every(p=>p.isDead));
  assert.deepEqual(result.allPotionsConsumed,[]);
  assert.equal(result.roundLog.telegraphs.length,0);
  let cursor=0, tags='';
  for (const [i,p] of result.participantResults.entries()) {
    assert.equal(p.playerId,'p'+(i+1));
    assert.equal(p.templateRoundAfter,turn+1);
    assert.equal(p.isDead,p.hpAfter===0);
    assert.equal(result.threatTableAfter[i].playerId,p.playerId);
    assert.deepEqual(p.activeEffectsAfter,[]);
    if (p.targetMobId) {
      tags+=p.hit?'HDC':'H';
      const [chance,raw,crit]=tape[cursor++];
      const log=phases.playerAttacks.find(x=>x.entryType==='attack' && x.playerId===p.playerId);
      assert.equal(log.targetMobId,p.targetMobId);
      assert.equal(log.hitChance,0.5);
      assert.equal(log.hitRollValue,chance/1000);
      assert.equal(p.hit,chance<500);
      if (p.hit) {
        assert.equal(log.damageRoll,raw);
        assert.equal(p.isCritical,Boolean(crit));
      }
    }
  }
  for (const action of phases.mobActions) for (const t of action.targets) {
    if (t.blocked) continue;
    tags+=t.dodged?'H':'HD';
    const [chance,raw]=tape[cursor++];
    assert.equal(t.hitChance,0.5);
    assert.equal(t.hitRollValue,chance/1000);
    assert.equal(t.dodged,chance>=500);
    if (!t.dodged) assert.equal(t.damageRoll,raw);
  }
  assert.equal(tags,calls);
  assert.equal(cursor,out[7]);
  assert.equal(result.mobActionResults.length,phases.mobActions.length);
  assert.deepEqual(result.mobsAfter.map(x=>x.id),enemies.flatMap((_,i)=>out[10+17*n+5*i+4]?['m'+(i+1)]:[]));
  assert.ok(result.mobsAfter.every(x=>x.activeEffects.length===0));
  const input=[turn,n,m,...players.flat(),...enemies.flat(),...tape.flat()];
  const id=destination.write(input,out);
  return {id,g,out,calls};
}

function sample(turn,p,e,t=tapeOf(p.length+e.length),label) {
  const {id,g,out,calls}=probe(turn,p,e,t,round);
  const again=[];
  project(g,again);
  assert.deepEqual(again,out);
  counts.rows=id;
  counts.players+=p.length;
  counts.enemies+=e.length;
  counts.hitCalls+=out[7];
  counts.damageCalls+=out[8];
  counts.critCalls+=out[9];
  counts.both+=+(out[5]&&out[6]);
  counts.fullTape+=+(out[7]===t.length);
  counts.maxParty+=+(p.length===8 && e.length===8);
  for (let i=0;i<p.length;i++) {
    const j=10+17*i;
    counts.actions[out[j]]++;
    counts.absent+=+(out[j]===1 && !out[j+2]);
    counts.exhausted+=out[j+1];
    counts.rooted+=+(p[i][0]>0 && p[i][9]);
    counts.heals+=+(out[j+6]>0);
  }
  let first=0;
  for (let i=0;i<e.length;i++) {
    const j=10+17*p.length+5*i;
    counts.response[out[j]]++;
    if (out[j+1]) {
      if (first && first!==out[j+1]) counts.changes++;
      first=out[j+1];
    }
  }
  for (const v of out) counts.checksum+=v;
  if (label) counts.examples[label]={id,turn,players:p,enemies:e,tape:t,out,calls};
}

const lead=player(8,1), nextTarget=player(0,15);
sample(1,[lead,nextTarget],[mob(),mob(),mob()],[hit,hit,hit,miss,miss],'retarget');
sample(2,[player(1),player(1)],[mob(1)],[hit,hit,hit],'noTarget');
sample(3,[[1,20,10,0,0,0,0,0,1,0,1]],[[1,0,0,1,1]],[hit,miss],'doubleEnd');
sample(4,[player(6,700),player(6,700),player(0,900)],[mob()],[hit,hit,hit,hit],'heals');
sample(65535,Array.from({length:8},()=>player(1)),Array.from({length:8},()=>mob()),Array(16).fill(hit),'capacity');
for (const k of codes) for (const stamina of [0,19,20,34,35,100]) {
  for (const mana of [0,19,20,29,30,34,35,100]) for (const root of [0,1]) {
    sample(1,[[25,stamina,mana,k,0,1,0,0,0,root,0]],[mob(1),mob(1,0,1)],[hit,hit,hit]);
  }
}
while (counts.rows<8192) {
  const n=1+next()%8,m=1+next()%8;
  const life=()=>choose([0,1,100,1000,1+next()%1000,1+next()%1000]);
  const burn=()=>choose([0,0,0,1,50,next()%1025]);
  const p=Array.from({length:n},()=>[life(),next()%101,next()%101,choose([...codes,1,1,1]),next()%1025,
    next()%(m+2),next()%(n+2),choose([0,1,1000,1000000000,next()%3001]),next()%4,
    Number(next()%8===0),burn()]);
  const e=Array.from({length:m},()=>[life(),next()%1025,next()%2,Number(next()%6===0),burn()]);
  sample(1+next()%65535,p,e);
}
assert.equal(round.close(),counts.rows);
assert.ok(Number.isSafeInteger(counts.checksum));

// A taunt draws no random values. The physical attack precedes the magic one.
// Holding the stream fixed and holding the magic user's own roll fixed differ.
const contrast = {groups:0, rows:0, baselineAlive:0, sameAlive:0, alignedAlive:0,
  sameLosses:0, alignedLosses:0, sameSaves:0, alignedSaves:0, examples:[]};
for (let hp=1;hp<=100;hp++) for (let d=1;d<=60;d++) {
  for (const first of [499,500]) for (const second of [499,500]) {
    const p=[player(8,hp,900)], e=[mob(),mob(1000,0,1)];
    const a=[first,d,0], b=[second,d,0];
    const baseline=probe(1,p,e,[a,b,miss],pin);
    e[0][3]=1;
    const same=probe(1,p,e,[a,b,miss],pin);
    const aligned=probe(1,p,e,[b,a,miss],pin);
    contrast.groups++;
    for (const [k,r] of [['baseline',baseline],['same',same],['aligned',aligned]]) {
      contrast[k+'Alive']+=r.out[2];
      if (k!=='baseline') {
        contrast[k+'Losses']+=+(baseline.out[2]>r.out[2]);
        contrast[k+'Saves']+=+(baseline.out[2]<r.out[2]);
      }
    }
    if (hp===10 && d===10) {
      const runs=[baseline,same,aligned].map(({id,calls,out})=>({id,calls,remaining:out[20],
        physical:out[29],magic:out[34]}));
      contrast.examples.push({first,second,runs});
    }
  }
}
contrast.rows=pin.close();
console.log(JSON.stringify({...counts,contrast},null,2));
