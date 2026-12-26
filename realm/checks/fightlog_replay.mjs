// Node 24. Compare independent JSON serializations, including absence, key
// order and exact numbers. Work in batches to bound the largest live log.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {reference,names} from './tactics-reference.mjs';
import {reference as duels} from './pvp-reference.mjs';
import {entry} from './fightlog.mjs';

const {values,positionals} = parseArgs({allowPositionals:true,options:{game:{type:'string'}}});
assert.equal(positionals.length,2);
const digest = createHash('sha256'), samples = createHash('sha256');
const counts = {hunts:0,ambushes:0,arena:0,rounds:0,draws:0,entries:0,samples:0,critical:0,miss:0,
  avoided:0,leech:0,pinned:0,dot:0,hot:0,cleanse:0,partial:0,zero:0,fallen:0,regen:0,negativeAim:0};
const acted = new Set(), drank = new Set(), applied = new Set(), faces = new Set();
const effects = new Set(), foes = new Set(), ticks = new Set();
const batch = [];
function flush(arena) {
  const input = batch.map(t => 'LOG\t'+t.request+'\n').join('');
  const lines = execFileSync(positionals[+arena],[],{input,encoding:'utf8',timeout:120000,
    env:{},maxBuffer:32*1024**2}).split('\n');
  assert.equal(lines.pop(),'');
  assert.equal(lines.length,batch.length);
  for (const [i,{request,reply,log,actors}] of batch.entries()) {
    const [result,...events] = lines[i].split('|');
    assert.equal(result,reply,request+' result or cursor');
    assert.equal(events.length,log.length,request);
    assert.ok(events.length <= (arena ? 1301 : 801));
    const actual = events.map(row => entry(row,actors,arena));
    const got = JSON.stringify(actual), expected = JSON.stringify(log);
    if (got !== expected) {
      const at = actual.findIndex((e,j) => JSON.stringify(e) !== JSON.stringify(log[j]));
      throw Error(request+' entry '+at+'\nexpected '+JSON.stringify(log[at])+'\nreceived '+JSON.stringify(actual[at]));
    }
    digest.update(got+'\n');
    if (counts.samples < 20) { samples.update(got+'\n'); counts.samples++; }
    for (const e of actual) {
      counts.entries++;
      const id = e[e.actor+'Action'];
      if (id && e.actor === 'combatantA') acted.add(id);
      if (e.effectsApplied) {
        for (const a of e.effectsApplied) applied.add(a.stat);
        if (e.actor === 'combatantA' && !e.healResourceType && e.action !== 'potion' && e.action !== 'cleanse') effects.add(id);
        if (e.action === 'potion' || e.action === 'cleanse') drank.add(e.spellName);
      }
      if (e.tickType) ticks.add(e.spellName);
      if (e.roll) faces.add(e.roll);
      if (e.isCritical) counts.critical++;
      if (e.roll && !e.damage) counts.miss++;
      if (e.message.includes(' avoids ')) counts.avoided++;
      if (e.leechHeal) counts.leech++;
      if (e.forcedActionReason) counts.pinned++;
      if (e.tickType === 'dot_tick') counts.dot++;
      if (e.tickType === 'hot_tick') counts.hot++;
      if (e.effectsCleansed) counts.cleanse++;
      if (e.healResourceType && e.healAmount < 20 && e.healAmount > 0) counts.partial++;
      if (e.healAmount === 0) counts.zero++;
      if (e.message.endsWith(' falls defeated!')) counts.fallen++;
      if (e.action === 'regen') counts.regen++;
      if (e.accuracyModifier < 0) counts.negativeAim++;
    }
  }
  batch.length = 0;
}
const slots = (...xs) => xs.map(x => typeof x === 'number' ? [x,0,0,0,50,'-'] : x);
const plans = [[13,15,21,33,45],[26,26,26,26,26],[16,27,10,11,44],[30,21,43,44],
  [4,5,3,0],[45,36,45,42,0],[7,6,8,9,10,11],[25,28,37,40,29],[35,38,31,44],
  [3,[9,2,0,0,6,'-'],9,0],[7,[8,2,0,0,7,'-'],0],[48,49,16,10,0]];
const profiles = [[104,0,0,0,0,0],[0,0,0,0,0,104],[5,99,0,0,0,0],[5,0,99,0,0,0],
  [5,0,0,99,0,0],[17,21,12,14,19,20]];
const cap = [100,100,100];
const seed = i => Math.imul(i+1,0x9e3779b1) >>> 0;
const game = await reference(values.game);
const kits = [];
for (const parts of [[],[41],[42],[43],[4,1,2,3],[33,14,28,34,8,16,17,18,5,26]]) kits.push(await game.kit(parts));
for (let i=0; i<20000; i++) {
  const n = seed(i), first = i < 50, novice = !first && i%13 === 0, patrol = i%3 === 1;
  const mob = i%37 === 0 ? 31 : n%107, prefix = i%11;
  foes.add(mob);
  const rotation = first || i%4 ? slots(i%50,(i*7+13)%50,(n>>>8)%50,0) : slots(...plans[(i>>2)%plans.length]);
  const stock = names.map((_,j) => i%7 === 2 ? 0 : 2*Number((n >>> (j+2)) & 1));
  const args = {mob,prefix,seed:n,rotation,stock,gear:kits[novice ? 0 : (n>>>4)%kits.length],
    profile:profiles[(n>>>12)%profiles.length],levels:novice ? [1,1,1] : cap,
    hp:i%41 === 1 ? 1 : i%3 === 2 ? 73 : undefined,
    stamina:patrol ? (n%100)+0.5 : i%9 === 1 ? 0 : undefined,
    mana:patrol ? (n%50)+0.125 : i%7 === 1 ? 0 : undefined,reset:novice || !first && i%29 === 0};
  const r = patrol ? await game.ambush({...args,elite:i%2}) : await game.hunt14(args);
  const foe = (prefix ? game.prefixes[prefix][0].toUpperCase()+game.prefixes[prefix].slice(1)+' ' : '')+game.mobs[mob].name;
  batch.push({request:r.request,reply:r.reply ?? ['OK14',...r.words].join('\t'),log:r.log,actors:['Player',foe]});
  counts[patrol ? 'ambushes' : 'hunts']++;
  counts.rounds += r.rounds.length;
  counts.draws += r.used;
  if (batch.length === 100) flush(false);
}
assert.deepEqual(acted,new Set(game.actions.map(a => a.id)));
assert.deepEqual(effects,new Set(game.actions.filter(a => a.effect).map(a => a.id)));
assert.deepEqual(ticks,new Set(['Bleed','Poison','Burn','Death Mark','Regeneration']));
assert.equal(foes.size,game.mobs.length);
assert.deepEqual(drank,new Set(names));
assert.equal(faces.size,20);
const pvp = await duels(values.game);
const bare = await pvp.kit([]);
for (let i=0; i<1000; i++) {
  const person = (id,variant) => pvp.person({gear:bare,levels:cap,profile:profiles[variant%profiles.length],
    rotation:slots(id,...plans[variant%plans.length])});
  const a = person(i%50,i), b = person((i*13+4)%50,i+5);
  const g = pvp.group({now:1700000000000,seed:seed(i),members:[a,b],friends:[[1,2]]});
  const {fight,crash} = await g.spar(1,1);
  if (crash) throw crash;
  const {cursor,used} = g.stream();
  const outcome = {victory:1,defeat:2,draw:0}[fight.outcome];
  batch.push({request:[...a.words,a.hp,a.stamina,a.mana,...b.words,seed(i)].join('\t'),
    reply:['OK',outcome,fight.totalRounds,cursor].join('\t'),log:fight.log,actors:['Pilot01','Pilot02']});
  counts.arena++;
  counts.rounds += fight.totalRounds;
  counts.draws += used;
  if (batch.length === 100) flush(true);
}
assert.equal(batch.length,0);
for (const [name,n] of Object.entries(counts)) assert.ok(n>0,name);
console.log(JSON.stringify({revision,compared:true,...counts,foes:foes.size,actions:acted.size,
  actionsApplyingEffects:effects.size,ticks:[...ticks].sort(),bottles:drank.size,
  stats:[...applied].sort(),faces:faces.size,sample_sha256:samples.digest('hex'),json_sha256:digest.digest('hex')}));
