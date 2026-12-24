// Node 24. Synthetic encounters, with original preparation, combat and XP split.
// [--game PATH] [--reference-only | path/to/tactics/probe]
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {poolBits,reference} from './tactics-reference.mjs';

const {values,positionals} = parseArgs({allowPositionals:true,options:{
  game:{type:'string'},'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.ok(positionals.length <= Number(compared));
const probe = positionals[0] ?? 'bazel-bin/realm/tactics/probe/probe';
const {ambush,kit,mobs,prefixes,actions} = await reference(values.game);
const random = Math.random;
const requests = [], answers = [], intended = new Set(), executed = new Set();
const consumed = Array(14).fill(0), full = Array(14).fill(1), empty = Array(14).fill(0);
const counts = {victories:0,defeats:0,draws:0,rounds:0,rngDraws:0,playerFirst:0,enemyFirst:0,
  elite:0,prefixedElite:0,mixedXp:0,threeSkills:0,locked:0,sick:0,alternate:0,paidAfterDeath:0,
  hot:0,dot:0,terminalTick:0,spell:0,fractionalStamina:0,fractionalMana:0,chains:0,continuations:0,
  changedByFloor:0};
const plain = [5,0,0,0,0,0], tank = [104,0,0,0,0,0], veteran = [85,93,97];
const bare = await kit([]);
const slots = (...ids) => ids.map(id => Array.isArray(id) ? id : [id,0,0,0,50,'-']);
const above = (pool,pct,yes,no) => [no,2,pool,pct,yes,'-'];

function decode(word) {
  const bytes = Buffer.alloc(8);
  bytes.writeBigUInt64BE(BigInt(word));
  return bytes.readDoubleBE();
}

async function run(args) {
  const seed = Math.imul(requests.length+1,0x9e3779b1) >>> 0;
  const test = {gear:bare,profile:tank,levels:veteran,mob:106,prefix:0,stock:full,seed,...args};
  const r = await ambush(test);
  const {request,reply,words,rounds,choices,next,log,shares} = r;
  const fields = request.split('\t'), result = reply.split('\t');
  assert.equal(fields.length,53+6*test.rotation.length);
  assert.equal(words.length,36+17*rounds.length);
  assert.equal(fields[0],'A14');
  assert.equal(result[0],'OKA14');
  assert.deepEqual(fields.slice(1,3).map(decode),[choices[0].stamina,choices[0].mana]);
  assert.deepEqual(fields.slice(11,13).map(Number),fields.slice(1,3).map(x => Math.floor(decode(x))));
  assert.deepEqual(result.slice(1,3).map(decode),[next.stamina,next.mana]);
  assert.equal(choices[0].sick,false);
  let cursor = test.seed;
  for (let i=0; i<r.used; i++) cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
  assert.equal(cursor,next.seed);
  counts[['','victories','defeats','draws'][r.outcome]]++;
  counts[r.first ? 'playerFirst' : 'enemyFirst']++;
  counts.rounds += rounds.length;
  counts.rngDraws += r.used;
  if (test.elite) counts.elite++;
  if (test.elite && test.prefix) counts.prefixedElite++;
  if (shares.filter(Boolean).length >= 2) counts.mixedXp++;
  if (shares.every(Boolean)) counts.threeSkills++;
  if (!Number.isInteger(choices[0].stamina)) counts.fractionalStamina++;
  if (!Number.isInteger(choices[0].mana)) counts.fractionalMana++;
  if (r.logged[2] !== r.final[2] || r.logged[3] !== r.final[3]) {
    assert.equal(rounds.at(-1).executed,0);
    counts.paidAfterDeath++;
  }
  for (const [i,n] of r.consumed.entries()) consumed[i] += n;
  for (const [i,row] of rounds.entries()) {
    intended.add(row.intended);
    if (row.executed) executed.add(row.action);
    if (row.spell) counts.spell++;
    if (row.reason === 4) counts.locked++;
    if (row.reason === 6 && choices[i].sick) counts.sick++;
    if (row.reason === 6 && choices[i].choice.alternateAction) counts.alternate++;
  }
  for (const entry of log) {
    if (entry.tickType === 'hot_tick') counts.hot++;
    if (entry.tickType === 'dot_tick') counts.dot++;
  }
  if (log.at(-1).tickType === 'dot_tick' && (!next.hp || !r.final[1])) counts.terminalTick++;
  requests.push(request);
  answers.push(reply);
  return r;
}

// Only combat draws advance these synthetic sequences. Hold departure gear,
// levels, talents and slots fixed. No loot, encounter selection or flee rolls.
async function chain(start,opponents) {
  const fights = [];
  let carry = {};
  for (const [mob,prefix=0,elite=0] of opponents) {
    const r = await run({...start,...carry,mob,prefix,elite});
    if (fights.length) {
      assert.deepEqual([r.choices[0].stamina,r.choices[0].mana],[carry.stamina,carry.mana]);
      counts.continuations++;
    }
    fights.push(r);
    if (r.outcome !== 1) break;
    carry = r.next;
  }
  assert.ok(fights.length >= 2);
  counts.chains++;
  return fights;
}

const start = {profile:plain,seed:1,stamina:5,mana:15};
// Round two of the first win leaves 16.8 / 277 and 34.55 / 341.
// Floor only the tested pool while preserving the opponent and cursor.
for (const [pool,pct,key] of [[1,6,'stamina'],[2,10,'mana']]) {
  const args = {...start,rotation:slots(above(pool,pct,0,3),0)};
  const [win,exact] = await chain(args,[[0],[0]]);
  const floored = await run({...args,...win.next,mob:0,[key]:Math.floor(win.next[key])});
  assert.deepEqual([win.outcome,exact.outcome,exact.rounds[0].action,floored.rounds[0].action],[1,1,0,3]);
  counts.changedByFloor++;
}

const departure = {profile:plain,seed:44,hp:100,stamina:25,mana:4};
for (const [id,order] of [[6,[3,2,0]],[7,[11,10,1]],[8,[13,8,7,6,12]]]) {
  const fights = await chain({...departure,rotation:slots(id,0)},[[0],[0],[0],[106]]);
  assert.deepEqual(fights.map(f => f.outcome),[1,1,1,2]);
  assert.deepEqual(fights.flatMap(f => f.rounds.map(r => r.potion).filter(i => i !== 14)),order);
  assert.ok(fights[0].choices.at(-1).sick);
  assert.equal(fights[1].rounds[0].potion,order[2]);
  if (id === 8) assert.equal(fights[3].consumed[12],1);
  else assert.equal(fights[2].rounds[0].reason,6);
}
const mixed = await chain({...departure,rotation:slots(12,23,34,0)},[[0],[0],[0],[106]]);
assert.deepEqual(mixed.map(f => f.shares),[[6,0,0],[0,1,5],[6,0,0],[38,43,39]]);
const reset = await chain({...departure,reset:true,rotation:slots(12,0)},[[0],[0,1,1],[106,8,1]]);
assert.ok(reset.every(f => f.rounds[0].reason === 4));

// A lethal interruption charges even the stamina potion's exceptional cost.
// The integer payload clamps to zero, while the returned double stays negative.
const lost = await run({profile:plain,levels:[1,1,1],mob:0,hp:1,seed:1,rotation:slots(7),stamina:0});
assert.deepEqual([lost.outcome,lost.rounds[0].executed,lost.next.stamina,lost.final[2]],[2,0,-5,0]);
assert.deepEqual(lost.next.stock,full);
const regen = await run({rotation:slots(45,3,3,3,3,3),elite:1,seed:44});
assert.deepEqual(regen.log.filter(e => e.tickType === 'hot_tick' && e.round <= 6).map(e => e.round),[1,2,3,4]);
const cleansed = await run({rotation:slots(9),mob:31,seed:44});
assert.equal(cleansed.rounds[2].potion,9);
const fallback = await run({rotation:slots(above(0,0,6,0)),stock:empty});
assert.deepEqual([fallback.rounds[0].action,fallback.rounds[0].reason],[0,6]);

// Probe each exact cost, the fractional shortfall and every talent after reset.
const exhaustion = new Set();
for (const [id,{cost}] of actions.entries()) {
  const rotation = slots(id,0,23,34);
  const exact = await run({rotation,...cost,hp:250});
  assert.equal(exact.rounds[0].intended,id);
  assert.equal(exact.rounds[0].reason,id === 9 ? 6 : 0); // Nothing to cleanse on entry.
  if (id >= 12) {
    const locked = await run({rotation,reset:true});
    assert.equal(locked.rounds[0].reason,4);
  }
  if (cost.stamina || cost.mana) {
    const low = await run({rotation,stamina:Math.max(0,cost.stamina-0.125),mana:Math.max(0,cost.mana-0.125)});
    const reason = low.rounds[0].reason;
    assert.equal(reason,id === 7 ? 0 : Number(!!cost.stamina)+2*Number(!!cost.mana));
    if (reason) exhaustion.add(reason);
  }
}
assert.deepEqual(exhaustion,new Set([1,2,3]));

const kits = [bare,await kit([1,2,3,4]),await kit([41]),await kit([42]),await kit([43]),
  await kit([42,14],[42]),await kit([43,24],[43,24]),await kit([32,24,28,36,3,7,15,9])];
const rotations = [
  slots(12,23,34,0),slots(13,24,15,30,44),slots(26,26,15,45,34),
  slots(16,[0,3,0,0,17,'Battle Cry'],27,19),slots(10,11,6,8,7,9,0),
  slots(45,39,48,49,47,36,42),slots(35,38,29,33,34,43),
  slots([0,1,0,65,6,'-'],above(1,25,2,7),[46,1,2,50,8,'-'],11,0),
  slots(3,above(1,10,0,3),above(2,10,34,3),[23,1,1,20,7,'-']),
];
for (const mob of mobs.keys()) for (const prefix of prefixes.keys()) for (const elite of [0,1]) {
  const i = (mob*prefixes.length+prefix)*2+elite;
  await run({mob,prefix,elite,rotation:rotations[i%rotations.length],gear:kits[(mob+prefix+elite)%kits.length],
    profile:[tank,plain,[17,21,12,14,19,20],[0,0,0,0,0,104]][(mob+2*prefix+elite)%4],
    stamina:[undefined,0,9.999999999999998,10,25.5][i%5],mana:[0,14.75,15,undefined][i%4],
    hp:i%31 ? undefined : 1,stock:i%7 ? full : empty});
}

assert.equal(Math.random,random);
assert.deepEqual(intended,new Set(actions.keys()));
assert.deepEqual(executed,new Set(actions.keys()));
assert.ok(consumed.every(Boolean));
for (const [key,n] of Object.entries(counts)) assert.ok(n > 0,'Missing '+key);

const input = requests.join('\n')+'\n', expected = answers.join('\n')+'\n';
const hash = s => createHash('sha256').update(s).digest('hex');
const input_sha256 = hash(input), output_sha256 = hash(expected);
assert.equal(requests.length,2520);
assert.equal(input_sha256,'7d8cc4d5116a643ca16ba9624252a43357b17ce8830052ca38e5bf53da888f97');
assert.equal(output_sha256,'7456109ab648188ebf78b943b106b1cd15b8d3385b18b4d05d8761441da78259');

function compare(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(),'','missing final LF');
  assert.equal(lines.length,answers.length,'probe row count');
  for (const [i,answer] of answers.entries()) {
    if (lines[i] === answer) continue;
    const actual = lines[i].split('\t'), wanted = answer.split('\t');
    let j = 0;
    while (j < wanted.length && wanted[j] === actual[j]) j++;
    const label = j < 3 ? ['status','stamina bits','mana bits'][j] : j < 39 ? 'payload '+(j-3) :
      'round '+(1+Math.floor((j-39)/17))+' field '+((j-39)%17);
    throw Error('row '+(i+1)+' '+label+' expected '+wanted[j]+' got '+actual[j]+
      (actual[0] === 'ERR' ? ' '+actual[1] : '')+' input ['+requests[i]+']');
  }
}

// Keep malformed cases separate from the pinned valid wire. Try fractional
// overflows whose integer payload still fits the exact departure cap.
const change = overrides => Object.assign(requests[0].split('\t'),overrides).join('\t');
const invalid = ['A14','A14\t0','A14\t0\t0',change({1:''}),change({2:'x'}),
  change({1:'18446744073709551616'}),change({1:poolBits(-0.5)}),change({2:poolBits(Infinity)}),
  change({1:poolBits(NaN)}),change({3:2}),change({3:'x'}),change({32:1}),
  change({11:4}),change({12:16}),change({1:poolBits(277.5),11:277}),
  change({2:poolBits(341.5),12:341}),requests[0]+'\t0'];
function checkErrors(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(),'');
  assert.equal(lines.pop(),answers[0],'probe failed to recover');
  assert.equal(lines.length,invalid.length);
  for (const [i,line] of lines.entries()) assert.match(line,/^ERR\t\S[^\t\r\n]*$/,invalid[i]);
}
compare(expected);
const changed = answers[0].split('\t');
changed[1] = String(BigInt(changed[1])+1n);
assert.throws(() => compare(changed.join('\t')+expected.slice(answers[0].length)),/row 1 stamina bits/);
assert.throws(() => compare(expected.replace(/\d+\n/,'99\n')),/row 1 round 2 field 16/);
assert.throws(() => compare(expected.slice(0,-1)),/missing final LF/);
assert.throws(() => compare(expected.slice(answers[0].length+1)),/probe row count/);
const errors = 'ERR\tinvalid\n'.repeat(invalid.length)+answers[0]+'\n';
checkErrors(errors);
assert.throws(() => checkErrors(errors.replace('ERR\tinvalid','ERR\t')));
if (compared) {
  const execute = input => execFileSync(probe,[],{input,encoding:'utf8',timeout:120000,
    env:{},maxBuffer:64*1024**2});
  compare(execute(input));
  checkErrors(execute([...invalid,requests[0],''].join('\n')));
}
console.log(JSON.stringify({revision,compared,rows:requests.length,foes:mobs.length,prefixes:prefixes.length,
  intended:intended.size,executed:executed.size,consumed,counts,malformed:invalid.length,input_sha256,output_sha256}));
