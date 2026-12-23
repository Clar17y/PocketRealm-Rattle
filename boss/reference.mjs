import assert from 'node:assert/strict';
import { bits,fromBits,grid,generator } from '../measure/grid.mjs';
import { actions,damage } from '../measure/combat.mjs';
import { moves,replies,header,width,prepare,project } from './game.mjs';

const out = grid('ordered/boss/round');
const potions = grid('ordered/boss/potion');
const limits = grid('ordered/boss/limits');
const next = generator(20261230);
const unit = () => ((next()>>>5)*67108864+(next()>>>6))/2**53;
const cutoff = damage.calculateHitChance('pve_boss',10,6);
assert.equal(cutoff.hitChance,0.5);
const near = [fromBits(bits(0.5)-1n),0.5,fromBits(bits(0.5)+1n)];
let count = 0;
const summary = {checksum:0,participants:0,defeats:0,wipes:0,overkill:0,lateHits:0,healsAfterDefeat:0,
  targetedNoDamage:0,debuffDamage:0,extraCredit:0,halfThreat:0,series:0,continuations:0,
  draws:[0,0,0,0,0],actions:moves.map(()=>0),replies:replies.map(()=>0),examples:{}};

function round(n,hp,code,raw,rows,example,destination=out) {
  const group = prepare(n,hp,code,raw,rows);
  const record = new Array(header+width*rows.length);
  const r = project(group,record,0,true);
  assert.equal(r.bossActionId,replies[code]);
  assert.equal(r.bossTargetMode,group.input.boss.template[0].targetMode);
  assert.deepEqual(r.bossActiveEffectsAfter,[{name:'probe',stat:'hp',modifier:0,roundsRemaining:3}]);
  assert.ok(record.every(x=>Number.isSafeInteger(x)&&x>=0));
  assert.equal(record[7],record[8]);
  assert.equal(record[7],r.participantResults.filter(p=>p.hit).length);
  const ordered = r.participantResults.filter((_,i)=>record[header+i*width+15]).map(p=>p.playerId);
  assert.deepEqual(ordered,r.bossTargetPlayerIds);
  const input = [rows.length,n,hp,code,raw];
  for (const row of rows) input.push(...row.slice(0,11),bits(row[11]),row[12],row[13]);
  const id = destination.write(input,record);
  if (destination===limits) {
    for (const p of r.participantResults) assert.equal(p.templateRoundAfter,n+1);
    return r;
  }
  if (destination===potions) {
    assert.equal(r.participantResults[0].wasExhausted,rows[0][1]<5);
    assert.equal(r.participantResults[0].actionId,rows[0][1]<5?'defend':'use_hp_potion');
    return r;
  }
  let dealt = 0;
  for (const [i,p] of r.participantResults.entries()) {
    assert.equal(p.playerId,String(i+1));
    assert.equal(r.threatTableAfter[i].playerId,p.playerId);
    assert.equal(p.templateRoundAfter,n+1);
    assert.equal(p.isDead,p.hpAfter===0);
    assert.ok(!p.isCritical || p.hit);
    if (dealt>=hp && p.hit) summary.lateHits++;
    dealt += p.damageDealt;
    summary.actions[moves.indexOf(p.actionId)]++;
    if (p.healingDone>0 && r.bossDefeated) summary.healsAfterDefeat++;
    if (record[header+i*width+15] && !p.damageTaken) summary.targetedNoDamage++;
    if ((code===4||code===5) && p.damageTaken) {
      assert.equal(p.damageTaken,1);
      summary.debuffDamage++;
    }
    if (r.threatTableAfter[i].threat%1) summary.halfThreat++;
    for (const e of group.input.participants[i].activeEffects) {
      assert.equal(e.stat,'defence');
      assert.equal(e.roundsRemaining,3);
      assert.ok(e.modifier===15 || e.modifier===30);
    }
  }
  assert.equal(r.bossDefeated,dealt>=hp);
  assert.equal(r.allPlayersDead,r.participantResults.every(p=>p.isDead));
  if (dealt>hp) { summary.overkill++;summary.extraCredit += dealt-hp; }
  if (r.bossDefeated) {
    assert.equal(r.bossHpAfter,0);
    assert.equal(record[9],0);
    assert.equal(ordered.length,0);
    summary.defeats++;
  }
  if (r.allPlayersDead) summary.wipes++;
  summary.replies[code]++;
  summary.participants += rows.length;
  for (let i=0;i<5;i++) summary.draws[i] += record[5+i];
  summary.checksum += record.reduce((a,b)=>a+b,0);
  count = id;
  if (example) summary.examples[example] = {id:count,hp,code,raw,rows,record};
  return r;
}

function actor(choice,hp=1000) {
  return [hp,100,100,choice,0,0,0,0,0,0,20,0.5,120,0];
}
const early = actor(1), late = actor(1);
late[12] = 600;
round(1,1,6,10,[early,late,actor(7,500),actor(10)],'overkill');
round(1,100,6,10,[early],'exactKill');
round(1,101,6,10,[early],'survivingHeal');
round(1,10000,7,10,[actor(13,400)],'unusedPotion');
round(1,10000,4,64,[actor(0,1)],'weaken');
round(1,10000,2,100,[actor(4),actor(0),actor(10)],'blocked');
round(1,8000,5,50,[actor(0),actor(5),actor(4),actor(9)],'smoke');
round(1,7000,1,30,[actor(6,100),actor(6,150),actor(1,10),actor(3,12)],'heals');
for (let k=0;k<moves.length;k++) for (let b=0;b<replies.length;b++) {
  for (const die of [1,2,19,20]) for (const roll of near) for (const resources of [0,100]) {
    const a = actor(k,1+next()%1000);
    a[1] = a[2] = resources;
    a[10] = die;
    a[11] = roll;
    a[13] = next()%2;
    round(1,10000,b,25,[a]);
  }
}
function tape() {
  return [1+next()%20,unit(),1+next()%1000,next()%2];
}
function randomActor(size) {
  return [next()%8 ? 1+next()%1000:0,next()%101,next()%101,next()%14,next()%201,next()%201,
    next()%2,next()%(size+2),next()%10001,next()%4,...tape()];
}
while (count<24000) {
  const size = 1+next()%8;
  const rows = Array.from({length:size},()=>randomActor(size));
  const start = 1+next()%100;
  let hp = 1+next()%10000;
  summary.series++;
  for (let i=0;i<4 && count<24000;i++) {
    if (i) summary.continuations++;
    const r = round(start+i,hp,next()%9,1+next()%100,rows);
    if (r.bossDefeated || r.allPlayersDead) break;
    hp = r.bossHpAfter;
    for (const [j,p] of r.participantResults.entries()) {
      const t = r.threatTableAfter[j];
      rows[j][0] = p.hpAfter;
      rows[j][1] = p.staminaAfter;
      rows[j][2] = p.manaAfter;
      rows[j][8] = 2*t.threat;
      rows[j][9] = t.tauntRoundsRemaining;
      rows[j].splice(10,4,...tape());
    }
  }
}
assert.ok(Number.isSafeInteger(summary.checksum));
for (let stamina=0;stamina<=100;stamina++) {
  const a = actor(13,320);
  a[1] = stamina;
  for (const code of [0,1,4,6,7]) round(1,10000,code,25,[a],null,potions);
  for (const id of ['use_hp_potion','use_stamina_potion','use_mana_potion']) {
    const resolved = actions.resolveAction([{actionId:id,sortOrder:0}],1,320,1000,stamina,100,100,100,
      [],'combatantA');
    assert.equal(resolved.wasExhausted,id!=='use_stamina_potion' && stamina<5);
  }
}
summary.potionRows = potions.close();
let maxThreatHalf = 0;
for (const turn of [999999,1000000]) for (const size of [1,8]) {
  for (const threat of [999999999,1000000000]) for (let timer=0;timer<=3;timer++) {
    for (let k=0;k<moves.length;k++) for (let code=0;code<replies.length;code++) {
      const party = Array.from({length:size},(_,i)=>{
        const p = actor((k+i)%moves.length,701);
        p[4] = p[5] = 200;
        p[8] = threat;
        p[9] = timer;
        p[12] = 1000;
        p[13] = 1;
        return p;
      });
      const result = round(turn,10000,code,100,party,null,limits);
      for (const t of result.threatTableAfter) maxThreatHalf = Math.max(maxThreatHalf,2*t.threat);
    }
  }
}
summary.limitRows = limits.close();
summary.maxThreatHalf = maxThreatHalf;
console.log(JSON.stringify({rounds:out.close(),...summary},null,2));
