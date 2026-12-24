// Node 24. Run with [--game PATH] [--reference-only | path/to/probe].
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {reference} from './tactics-reference.mjs';

const {values,positionals} = parseArgs({allowPositionals:true,options:{
  game:{type:'string'},'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/tactics/probe/probe';
const {hunt,kit,mobs,actions,templates} = await reference(values.game);
const requests = [], answers = [], intended = new Set(), executed = new Set(), reasons = new Set();
const counts = {victories:0,defeats:0,draws:0,rounds:0,rngDraws:0,playerFirst:0,enemyFirst:0,
  locked:0,pinnedFoe:0,sick:0,alternate:0,potionDefend:0,paidAfterDeath:0,threshold:0,
  spell:0,heal:0,enemyHeal:0,hot:0,dot:0,critical:0,mixedXp:0,threeSkills:0,injured:0};
const consumed = Array(9).fill(0);
const random = Math.random;
const base = [5,0,0,0,0,0], tank = [104,0,0,0,0,0], swift = [0,0,0,0,0,104];
const profiles = [tank,swift,[5,99,0,0,0,0],[5,0,99,0,0,0],[5,0,0,99,0,0],[17,21,12,14,19,20]];
const novice = [1,1,1], cap = [100,100,100], veteran = [85,93,97];
const bare = await kit([]), old = await kit([1,2,3,4]), ward = await kit([3,7,13,24,27,36]);
const kits = [bare,old,ward,await kit([41]),await kit([42]),await kit([43]),
  await kit([33,14,28,34,8,16,17,18,5,26]),await kit([30,24,28,36,3,7,15,23,5,19]),
  await kit([32,24,28,36,3,7,15,9]),await kit([4,1,2,3],[4]),
  await kit([42,14],[42]),await kit([43,24],[43,24])];
const full = [2,3,1,1,2,2,1,2,1], partial = [1,1,0,0,0,1,1,0,0];
// Each slot is normal, condition, pool, threshold, then, effect (dash = absent).
const slots = (...xs) => xs.map(x => typeof x === 'number' ? [x,0,0,0,50,'-'] : x);
const below = (pool,pct,yes,no) => [no,1,pool,pct,yes,'-'];
const above = (pool,pct,yes,no) => [no,2,pool,pct,yes,'-'];
const effect = (kind,name,yes,no) => [no,kind,0,0,yes,name];
const mixed = [
  slots(12,23,34,0), slots(26,26,26,0,4), slots(13,24,15,30,44),
  slots(16,effect(3,'Battle Cry',17,0),27,effect(5,'Eagle Eye',27,23),19),
  slots(45,39,48,49,47,36,42), slots(35,38,29,33,34,43),
  slots(below(0,65,6,10),above(1,25,2,7),below(2,50,8,46),11,0),
  slots(effect(6,'Potion Sickness',11,0),effect(4,'Potion Sickness',34,10),6,7,8),
  slots(effect(7,'-',9,41),effect(8,'-',9,5),4,21,32),
  slots(3,above(1,10,0,3),above(2,10,34,3),below(1,20,7,23)),
  slots(10,11,6,8,7,9,0), slots(26,24,45,44,26,34), slots(16,27,39,48,11,49,12),
  slots(below(0,100,6,0),below(2,80,8,34),above(1,25,23,7),13,15),
];

async function run(args) {
  const seed = Math.imul(requests.length+1,0x9e3779b1) >>> 0;
  const test = {gear:bare,profile:tank,levels:veteran,mob:106,prefix:0,seed,...args};
  const {rotation=[],enemy} = test;
  const fight = await hunt(test);
  const {words,request,rounds,log,choices,outcome,used,first,shares,logged,final} = fight;
  assert.equal(words.length,31+17*rounds.length,request);
  let cursor = test.seed;
  for (let i=0; i<used; i++) cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
  assert.equal(cursor,words[3],request);
  counts[['','victories','defeats','draws'][outcome]]++;
  counts[first ? 'playerFirst' : 'enemyFirst']++;
  counts.rounds += rounds.length;
  counts.rngDraws += used;
  if (enemy) counts.injured++;
  if (shares.filter(Boolean).length >= 2) counts.mixedXp++;
  if (shares.every(Boolean)) counts.threeSkills++;
  if (logged[2] !== final[2] || logged[3] !== final[3]) {
    assert.equal(rounds.at(-1).executed,0);
    counts.paidAfterDeath++;
  }
  for (const [i,n] of fight.consumed.entries()) consumed[i] += n;
  for (const [i,r] of rounds.entries()) {
    const c = choices[i];
    intended.add(r.intended);
    reasons.add(r.reason);
    if (r.executed) executed.add(r.action);
    if (r.reason === 4) counts.locked++;
    if (c.foe.forcedActionReason === 'pinned') counts.pinnedFoe++;
    if (r.reason === 6) {
      if (c.sick) counts.sick++;
      counts[c.choice.alternateAction ? 'alternate' : 'potionDefend']++;
    }
    const slot = rotation.length ? rotation[i%rotation.length] : undefined;
    if (slot && (slot[1] === 1 || slot[1] === 2) && slot[2]) {
      const [,kind,pool,pct] = slot;
      const [x,max] = pool === 1 ? [c.stamina,c.maxStamina] : [c.mana,c.maxMana];
      const met = v => kind === 1 ? v/max*100 < pct : v/max*100 > pct;
      if (met(x) !== met(Math.floor(x))) counts.threshold++;
    }
    if (r.spell) counts.spell++;
    if (r.healed) counts.heal++;
    if (r.enemy_healed) counts.enemyHeal++;
  }
  for (const entry of log) {
    if (entry.tickType === 'hot_tick') counts.hot++;
    if (entry.tickType === 'dot_tick') counts.dot++;
    if (entry.isCritical) counts.critical++;
  }
  requests.push(request);
  answers.push('OK\t'+words.join('\t'));
  return fight;
}

// Every roster index at both ends of progression, including legacy no-template fights.
for (const mob of mobs.keys()) {
  for (const gear of [bare,old]) {
    await run({mob,gear,profile:base,levels:gear.weapon ? [gear.weapon.requiredLevel,1,1] : novice});
    await run({mob,gear,profile:swift,levels:[100,1,1],prefix:10,stamina:9,mana:0,enemy:1});
  }
  for (const [j,rotation] of mixed.entries()) {
    const i = mob*mixed.length+j;
    await run({mob,rotation,gear:kits[(mob+j)%kits.length],prefix:(mob+3*j)%11,
      profile:profiles[(mob+j)%profiles.length],levels:i%3 ? veteran : cap,
      stock:[full,partial,undefined][(mob+j)%3],hp:i%31 ? undefined : 1,
      stamina:[undefined,0,9,10,19,35,undefined][(mob+j)%7],mana:[0,14,30,undefined][(mob+j)%4],
      enemy:i%5 ? 0 : Math.max(1,Math.floor(mobs[mob].hp/2))});
  }
  await run({mob,rotation:slots(12,23,34,0),gear:kits[3+mob%3],levels:cap,prefix:mob%11});
  await run({mob,rotation:slots(12,below(0,100,23,34),0),reset:true,profile:base,levels:novice});
  await run({mob,gear:kits[6+mob%3],rotation:slots(26,26,15,45,34),prefix:10,levels:cap});
}

for (const [id,{cost}] of actions.entries()) {
  const {stamina,mana} = cost;
  const rotation = slots(id);
  for (const [s,m] of [[stamina,mana],[Math.max(0,stamina-1),mana],[stamina,Math.max(0,mana-1)],[0,0]]) {
    await run({rotation,stamina:s,mana:m,hp:250,stock:full});
  }
  for (const gear of [bare,...kits.slice(3,6),...kits.slice(9)]) {
    await run({gear,rotation:slots(id,0,23,34),levels:cap,stock:full,hp:300,prefix:8});
  }
  if (id >= 12) await run({rotation:slots(id,0),reset:true,levels:novice});
}

for (const [i,t] of templates.slice(0,43).entries()) {
  if (t.slot !== 'main_hand' || (i >= 36 && i < 40)) continue;
  for (const broken of [[],[i+1]]) {
    const gear = await kit([i+1,14],broken);
    await run({gear,rotation:slots(0,34,23,12,26),levels:cap,mob:37,prefix:8,enemy:160});
  }
}
for (const gear of kits.slice(3,6)) {
  for (const [seed,hit] of [[3191077019,true],[654160396,false]]) {
    const {log} = await run({gear,seed,levels:novice,profile:[5,0,0,0,0,10],mob:37,stamina:10,mana:0});
    assert.deepEqual([log[0].hitChance,log[0].hitRollValue,!!log[0].damage],[0.25,0.25-Number(hit)/2**32,hit]);
  }
}
for (const levels of [[1,100,2],[2,1,100],[25,25,25],[1,25,25]]) await run({levels,rotation:slots(0,1,2)});
for (const id of [6,7,8,9,10,11]) {
  for (const stock of [full,partial,undefined]) {
    await run({rotation:slots(id),stock,hp:200,stamina:5,mana:0,mob:0});
    await run({rotation:slots(below(0,100,id,0)),stock,hp:300});
  }
}
// Alternate potions are not preflighted a second time. Cleanse has no
// carried item in the native roster, even at maximum stock.
const cleanse = await run({rotation:slots(above(0,0,6,9))});
assert.equal(cleanse.rounds[0].action,9);
assert.equal(cleanse.rounds[0].potion,9);
await run({rotation:slots(3),gear:ward,profile:swift,levels:novice,mob:35,prefix:10,enemy:160,seed:0xffffffff});
// Round two reaches 35.2/103 stamina and 9.15/53 mana. Flooring either
// before evaluating the condition would select Defend instead.
for (const [pool,pct] of [[1,34],[2,17]]) {
  const test = await run({rotation:slots(3,above(pool,pct,0,3)),levels:novice,stamina:25,mana:4});
  assert.equal(test.rounds[1].action,0);
}
for (const pool of [1,2]) for (const pct of [1,5,10,20,25,50,75,99]) {
  await run({rotation:slots(3,above(pool,pct,0,3),below(pool,pct,3,0)),levels:novice,
    stamina:0,mana:0,gear:ward,mob:35,prefix:10,enemy:160});
}
// Two different buffs leave room for only half of Resist. Refreshing the
// same buff leaves both slots free. Make that difference visible in round 4.
for (const second of [27,16]) {
  const test = await run({rotation:slots(16,second,10,effect(3,'Resist Potion (Magic)',34,0)),stock:full});
  assert.equal(test.rounds[2].potion,4);
  assert.equal(test.rounds[3].action,second === 27 ? 0 : 34);
}
const locked = await run({rotation:slots(above(0,0,6,12)),reset:true});
assert.deepEqual([locked.rounds[0].action,locked.rounds[0].reason],[3,6]);

// The first elixir attempt is blocked by sickness. After the rotation
// wraps, the same slot consumes it. All the required talents are funded.
const later = await run({rotation:slots(16,45,10,11,49,48,27,19,32,44),gear:bare,profile:base,
  levels:cap,mob:106,prefix:0,seed:10,hp:100,stamina:180,mana:175,stock:[0,0,0,0,1,1,0,0,0]});
assert.deepEqual([later.rounds[3].action,later.rounds[3].reason,later.rounds[13].potion],[3,6,5]);
assert.deepEqual(later.consumed,[0,0,0,0,1,1,0,0,0]);

// The native two-report campaign starts its second hunt unarmed at level
// one, with no mana and one carried Greater Mana Potion. The first roll
// has already selected a normal prefix, leaving the cursor at 44.
const fresh = await run({rotation:slots(8,23,34),gear:bare,profile:base,levels:novice,
  mob:11,prefix:0,seed:44,hp:125,stamina:100,mana:0,stock:[0,0,0,0,0,0,0,0,1]});
assert.deepEqual(fresh.words.slice(0,7),[1,36,198,2819133458,11,98,38]);
assert.deepEqual(fresh.words.slice(16,19),[5,180,180]);
assert.deepEqual(fresh.shares,[0,10,8]);

assert.equal(Math.random,random);
assert.deepEqual(intended,new Set(actions.keys()));
assert.deepEqual(executed,new Set(actions.keys()));
assert.ok([0,1,2,3,4,6].every(code => reasons.has(code)));
assert.ok(consumed.every(Boolean));
for (const [key,count] of Object.entries(counts)) assert.ok(count > 0,'Missing '+key);

const header = 'outcome rounds used seed hp stamina mana enemy maximum xp first player_hits mob_hits damageMelee damageRanged damageMagic costMelee costRanged costMagic'.split(' ');
header.push(...consumed.map((_,i) => 'consumed['+i+']'),'xpMelee','xpRanged','xpMagic');
const fields = 'player mob hp enemy stamina mana defend spell intended action reason executed potion healed enemy_healed player_tick enemy_tick'.split(' ');
function compare(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(),'','missing final LF');
  assert.equal(lines.length,answers.length,'probe row count');
  for (const [i,expected] of answers.entries()) {
    if (lines[i] === expected) continue;
    const actual = lines[i].split('\t'), wanted = expected.split('\t');
    let j = 0;
    while (j < wanted.length && wanted[j] === actual[j]) j++;
    const offset = j-1-header.length;
    const field = j === 0 ? 'status' : offset < 0 ? header[j-1] :
      'round '+(1+Math.floor(offset/fields.length))+' '+fields[offset%fields.length];
    throw Error('row '+(i+1)+' '+field+' expected '+wanted[j]+' got '+actual[j]+' input ['+
      requests[i]+']'+(actual[0] === 'ERR' ? ' '+lines[i] : ''));
  }
}
const input = requests.join('\n')+'\n', expected = answers.join('\n')+'\n';
const execute = input => execFileSync(probe,[],{input,encoding:'utf8',timeout:120000,
  env:{},maxBuffer:64*1024**2});
if (compared) {
  compare(execute(input));
  const row = requests[0];
  const invalid = ['', 'x', row+'\t0', row.slice(0,-1)+'1\t50\t0\t0\t0\t50\t-'];
  assert.equal(execute(invalid.join('\n')+'\n'),
    'ERR\tbad word\nERR\tbad word\nERR\textra fields\nERR\tinvalid slot\n');
}
assert.throws(() => compare(expected.slice(0,-1)),/missing final LF/);
assert.throws(() => compare(expected.slice(expected.indexOf('\n')+1)),/probe row count/);
assert.throws(() => compare(expected.replace(/^OK\t\d+/,'OK\t99')),/row 1 outcome expected/);
const changed = answers[0].split('\t');
changed[1+header.length+fields.indexOf('action')] = '99';
assert.throws(() => compare(changed.join('\t')+expected.slice(answers[0].length)),/row 1 round 1 action expected/);
const hash = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({revision,compared,rows:requests.length,foes:mobs.length,
  intended:intended.size,executed:executed.size,consumed,counts,input_sha256:hash(input),output_sha256:hash(expected)}));
