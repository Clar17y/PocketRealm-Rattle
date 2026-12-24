// Node 24. [--game PATH] [--reference-only | path/to/tactics/probe]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {phials} from './phials-reference.mjs';

const {values,positionals} = parseArgs({allowPositionals:true,options:{
  game:{type:'string'},'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/tactics/probe/probe';
const hunt = await phials(values.game);
const requests = [], expected = [], consumed = Array(14).fill(0);
const outcomes = {victory:0,defeat:0,draw:0};
const all = Array(14).fill(1);
const held = (...indices) => all.map((_,i) => indices.filter(n => n === i).length);
const above = (yes,no) => [no,2,0,0,yes,'-'];
async function run(slots,stock,opts={}) {
  const rotation = slots.map(s => Array.isArray(s) ? s : [s,0,0,0,50,'-']);
  const r = await hunt({rotation,stock,...opts});
  requests.push(r.request);
  expected.push(r.trace);
  outcomes[r.outcome]++;
  for (const [i,n] of r.consumed.entries()) consumed[i] += n;
  return r;
}

// Compare pool snapshots, action, execution and actual potion every round,
// plus outcome, draw cursor and inventory. The engine log omits fallback reasons.
function trace(words) {
  assert.equal(words.length,36+17*words[1]);
  const out = [...words.slice(0,8),...words.slice(13,33)];
  for (let i=36; i<words.length; i+=17) {
    out.push(words[i+2],words[i+4],words[i+5],words[i+3],words[i+9],words[i+11],words[i+12]);
  }
  return out;
}

// Identical inputs in the two wire modes differ only by five empty counters
// and the no-consumption sentinel, including during sickness.
const same = await run([7],held(1),{level:1,stamina:0});
const wide = [...same.legacy.words];
wide.splice(28,0,0,0,0,0,0);
for (let i=36+12; i<wide.length; i+=17) if (wide[i] === 9) wide[i] = 14;
assert.deepEqual(trace(wide),same.trace);
assert.deepEqual(same.rounds.slice(0,2).map(r => r.potion),[1,14]);

for (const [id,order] of [[6,[3,2,0]],[7,[11,10,1]],[8,[13,8,7,6,12]]]) {
  const fight = await run([id],all,{stamina:id === 7 ? 0 : 100});
  assert.equal(fight.outcome,'draw');
  assert.equal(fight.rounds.length,100);
  assert.deepEqual(fight.rounds.flatMap((r,i) => r.potion === 14 ? [] : [[i,r.potion]]),
    order.map((n,i) => [4*i,n]));
  assert.ok(fight.rounds.slice(1,4).every(r => r.action === 3));
  assert.equal(fight.rounds[order.length*4].action,3);
}
for (const [i,amount] of [[10,95],[11,145],[12,25],[13,100]]) {
  const stamina = i < 12;
  const fight = await run([stamina ? 7 : 8,0,0,0],held(i,i,i),{level:40,stamina:stamina ? 0 : 5});
  assert.equal(fight.rounds[0].pools[stamina ? 1 : 2],amount);
  assert.equal(fight.rounds[0].potion,i);
}
for (const id of [6,7,8,9]) {
  const empty = await run([above(id,0)],held());
  assert.equal(empty.rounds[0].action,0);
  assert.ok(empty.consumed.every(n => !n));
}
const low = await run([8],held(13),{stamina:4});
assert.deepEqual([low.rounds[0].action,low.rounds[1].potion],[3,13]);
const lost = await run([7],held(11),{level:1,stamina:0,hp:1,seed:1});
assert.deepEqual([lost.outcome,lost.rounds[0].executed,lost.consumed[11]],['defeat',0,0]);
const sick = await run([7,above(8,0),8,8,8],held(10,13));
assert.deepEqual(sick.rounds.slice(0,5).map(r => r.action),[7,0,3,3,8]);
assert.equal(sick.rounds[4].potion,13);

const clean = await run([9],held(9));
assert.ok(clean.rounds.every(r => r.action === 3 && r.potion === 14));
// Flame Arrow's Burn belongs to the enemy. Only Madness Aura on the player
// is a valid target, starting with the following round.
const burn = await run([30,9,9],held(9),{mob:106,level:100,mana:50});
assert.ok(burn.log.some(e => e.round === 1 && e.tickType === 'dot_tick'));
assert.deepEqual(burn.rounds.slice(1,3).map(r => [r.action,r.potion]),[[3,14],[9,9]]);
const alternate = await run([above(9,7)],held(9,10));
assert.deepEqual([alternate.rounds[0].action,alternate.rounds[0].potion],[7,10]);
assert.equal(alternate.consumed[9],0);
// Pixie Swarm casts Confusion every even round. Sickness blocks a second
// cleanse in round five even though the target and another bottle exist.
const pixie = await run([9],held(9,9),{mob:31});
assert.deepEqual(pixie.rounds.slice(0,7).map(r => r.potion),[14,14,9,14,14,14,9]);
assert.deepEqual(pixie.log.flatMap(e => e.effectsCleansed ?? []),
  Array(2).fill({name:'Confusion',target:'combatantA',stacksRemoved:1}));
// An unavailable health potion falls back once. Confusion can arrive after
// selection but before execution only when the Pixie Swarm acts first.
for (const [seed,potion] of [[1,9],[44,14]]) {
  const {rounds} = await run([3,above(6,9),3,0],held(9),{mob:31,seed});
  assert.deepEqual([rounds[1].action,rounds[1].potion],[9,potion]);
}
const check = [3,3,9,[3,7,0,0,0,'-'],0];
for (const stock of [held(9),held()]) {
  const fight = await run(check,stock,{mob:106});
  assert.equal(fight.rounds[3].action,stock[9] ? 3 : 0);
}
assert.ok(Object.values(outcomes).every(Boolean));
assert.ok(consumed.slice(9).every(Boolean));

const input = requests.join('\n')+'\n';
if (compared) {
  const output = execFileSync(probe,[],{input:same.legacy.request+'\n'+input+'P14\t0\n',
    encoding:'utf8',timeout:120000,maxBuffer:8*1024**2,env:{}});
  const lines = output.split('\n');
  assert.equal(lines.pop(),'');
  assert.equal(lines.pop(),'ERR\tmissing field');
  assert.equal(lines.shift(),'OK\t'+same.legacy.words.join('\t'));
  assert.equal(lines.length,requests.length);
  for (const [i,line] of lines.entries()) {
    const [status,...words] = line.split('\t');
    assert.equal(status,'OK14',line);
    assert.ok(words.every(w => /^(0|[1-9]\d*)$/.test(w)));
    if (!i) assert.deepEqual(words.map(Number),wide);
    assert.deepEqual(trace(words.map(Number)),expected[i],requests[i]);
  }
}
const hash = s => createHash('sha256').update(s).digest('hex');
console.log(JSON.stringify({revision,compared,rows:requests.length,outcomes,consumed,
  input_sha256:hash(input),trace_sha256:hash(JSON.stringify(expected))}));
