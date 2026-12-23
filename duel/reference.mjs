import assert from 'node:assert/strict';
import { generator,grid } from '../measure/grid.mjs';
import { damage } from '../measure/combat.mjs';
import { actions,fields,fighter,play } from './game.mjs';

const next = generator(20261231);
const draw = () => next()%1000;
const output = grid('ordered/duel/battle');
const summary = {battles:0,rounds:0,checksum:0,draws:0,aFirst:0,ties:0,skipped:0,postLogCost:0,
  simultaneous:0,timeouts:0,poison:0,regeneration:0,critical:0,leech:0,damage:0,
  outcomes:[0,0,0],choices:actions.map(()=>0),examples:{}};
assert.equal(damage.calculateHitChance('pve_open_world',10,7).hitChance,0.5);

function evaluate(a,b,tape) {
  const record = new Array(4+100*fields);
  const r = play(fighter('A',a),fighter('B',b),tape,record,0,true);
  const [outcome,rounds,used,melee] = record;
  assert.ok(outcome>=1 && outcome<=3 && rounds>=1 && rounds<=100);
  assert.ok(used>=2 && used<=2+8*rounds);
  record.length = 4+fields*rounds;
  assert.ok(record.every(n=>Number.isSafeInteger(n) && n>=0));
  assert.deepEqual(r.damageByScalingStat,{melee,ranged:0,magic:0});
  assert.deepEqual(r.resourceCostByScalingStat,{melee:0,ranged:0,magic:0});
  assert.deepEqual(r.potionsConsumed,[]);
  const lead = (a[3]+Math.floor(tape[0]/1000*20))-(b[3]+Math.floor(tape[1]/1000*20));
  assert.equal(r.log[0].actor,lead>=0?'combatantA':'combatantB');
  return {record,r,lead};
}

function battle(a,b,prefix=[],label) {
  const tape = Array.from({length:802},(_,i)=>prefix[i]??draw());
  const {record,r,lead} = evaluate(a,b,tape);
  const [outcome,rounds,used,melee] = record;
  summary.aFirst += +(lead>=0);
  summary.ties += +(lead===0);
  let total = 0;
  for (let i=4;i<record.length;i+=fields) {
    summary.choices[record[i]]++;
    summary.choices[record[i+1]]++;
    assert.ok(record[i+2]+record[i+3]>=1);
    if (record[i+2]+record[i+3]===1) {
      assert.equal(i+fields,record.length);
      summary.skipped++;
    }
    total += record[i+4];
  }
  assert.equal(melee,total);
  for (const entry of r.log) {
    if (entry.roll!=null) assert.equal(entry.hitChance,0.5);
    if (entry.isCritical) summary.critical++;
    if (entry.leechHeal>0) summary.leech++;
    if (entry.tickType==='dot_tick') summary.poison++;
    if (entry.tickType==='hot_tick') summary.regeneration++;
  }
  const end = r.log.at(-1);
  const snapshot = [end.combatantAStaminaAfter,end.combatantBStaminaAfter,
    end.combatantAManaAfter,end.combatantBManaAfter];
  if (snapshot.some((v,i)=>v!==record.at(-4+i))) {
    assert.equal(record.at(-12)+record.at(-11),1);
    summary.postLogCost++;
  }
  summary.rounds += rounds;
  summary.draws += used;
  summary.outcomes[outcome-1]++;
  summary.damage += melee;
  summary.simultaneous += +(record.at(-6)===0 && record.at(-5)===0);
  summary.timeouts += +(rounds===100 && record.at(-6)>0 && record.at(-5)>0);
  summary.checksum += record.reduce((x,y)=>x+y,0);
  summary.battles = output.write([...a,...b,...tape],record);
  if (label) summary.examples[label] = {id:summary.battles,a,b,prefix,header:record.slice(0,4),
    first:record.slice(4,18),second:rounds>1?record.slice(18,32):null,last:record.slice(-14),snapshot};
}

// Directed tapes start with the initiative rolls. Both actors have two slots even when identical.
const actor = (k,second=k,hp=100,raw=10) => [hp,100,100,0,0,0,raw,raw,k,second];
const hit = [950,0,50];
const tie = [500,500];
battle(actor(1),actor(6,6,1),[...tie,...hit],'paidAfterDeath');
battle(actor(5,5,1),actor(1),[0,999,...hit],'reverseLethal');
battle(actor(8,8,10,10),actor(8,8,10,10),[...tie,...hit,...hit],'doubleKnockout');
battle(actor(8,8,100,1),actor(9),[...tie,...hit,...hit],'poisonFirst');
battle(actor(8,8,100,1),actor(9),[0,999,...hit,...hit],'healingFirst');
battle(actor(8,0,100,10),actor(9,0,10),[...tie,...hit],'signedRecovery');
battle(actor(10,0),actor(1),[...tie,...hit,...hit],'fortify');
battle(actor(7,1,2,60),actor(6,0,1),[...tie,...hit],'overkillLeech');
battle(actor(13,14),actor(12,0),tie,'timeout');
battle(actor(1,2),actor(3,4),tie,'blocked');
for (const d of [0,49,50,949,950,999])
  for (const h of [499,500])
    for (const c of [49,50])
      battle(actor(1,0,100,20),actor(0,0,1),[...tie,d,h,999,c]);
for (let a=0;a<actions.length;a++)
  for (let b=0;b<actions.length;b++)
    for (const order of [tie,[0,999]])
      battle(actor(a,(a+1)%15),actor(b,(b+2)%15),[...order,...hit,...hit]);

function randomFighter() {
  const low = 1+next()%60;
  return [1+next()%100,next()%101,next()%101,next()%31,next()%101,next()%101,low,
    low+next()%(61-low),next()%15,next()%15];
}
while (summary.battles<2048) battle(randomFighter(),randomFighter());
assert.equal(output.close(),summary.battles);
assert.ok(Number.isSafeInteger(summary.checksum));

// Supplemental fixtures isolate intermediate HP and repeated effect order.
// Keep the original random stream, checksums and timed battle grid unchanged.
const effects = grid('ordered/duel/effect');
summary.effects = {};
function edge(a,b,prefix,label) {
  const tape = prefix.concat(new Array(802-prefix.length).fill(500));
  const {record} = evaluate(a,b,tape);
  const id = effects.write([...a,...b,...tape],record);
  if (label) summary.effects[label] = {id,a,b,prefix,record};
}

for (let hp=1;hp<=30;hp++) for (let raw=1;raw<=20;raw++) {
  edge(actor(8,1,20,raw),actor(9,1,hp,50),[...tie,...hit,...hit,...hit],
    hp===6 && raw===6 ? 'signed' : null);
}

// Encode the center of each of the 60 damage intervals in thousandths.
const roll = raw => Math.floor((raw-0.5)*1000/60);
for (let opening=1;opening<=10;opening++) for (let high=50;high<=60;high++) {
  for (let last=1;last<=12;last++) {
    const a = actor(8,8,15,1);
    a[7] = 60;
    const weak = [950,roll(opening),50];
    edge(a,actor(9,1),[...tie,...weak,...weak,...hit,950,roll(high),0,950,roll(last),50,...hit],
      opening===1 && high===60 && last===4 ? 'refresh' : null);
  }
}
summary.effectRows = effects.close();
console.log(JSON.stringify(summary,null,2));
