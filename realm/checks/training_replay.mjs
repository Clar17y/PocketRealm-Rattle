// Node 24. Run with [--game PATH] [--reference-only | path/to/siteplay/probe].
// The original training route, its service and the template engine behind it.
// The database, the session store and the readers of the character are stubs.
// An access that is not named here fails, so nothing is written unnoticed.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {errors, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {services} from './styles-gear.mjs';
import {reference} from './tactics-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.equal(positionals.length,Number(compared),
  'usage: node realm/checks/training_replay.mjs [--game PATH] (--reference-only | PROBE)');
const game = values.game ?? fileURLToPath(new URL('../../game/',import.meta.url));
// The direct hunt of the same character, already compared round by round.
const {kit, hunt, mobs, prefixes, actions} = await reference(game);

const api = 'apps/api/src/', combat = 'packages/game-engine/src/combat/';
const files = {
  shared,
  route:[api+'routes/training.ts',
    '158ba7a3f8ffeea7b8fcbcb82daf88babfbcd9c5dd15c164eb9f5811b760ec9d'],
  training:[api+'services/trainingService.ts',
    '4b455eb3bde6082010acdd197e08670969565ab4ed4dfe970e9b1e9959725f3e'],
  lockout:[api+'services/expeditionLockoutService.ts',
    '049900dba9e64db7d184e1895651ddbb773aacf37b33c1719fc21db58454c57c'],
  helpers:[api+'utils/routeHelpers.ts',
    '718edc966c7a6844f9839d30ac4a3b3dc63ba4c4d6fce9c900eaaedf4a6564b8'],
  mapper:[api+'services/combatLogMapper.ts',
    '8f4f5b0e04d956d2a79739e54a4ad7dbfdc04447a3b3e5072939ba6cbb2f8145'],
  preparation:[api+'services/combatOrchestrationService.ts',
    '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
  combatStats:[api+'services/combatStatsService.ts',
    '6fd5135d81a89880208cd4a683306d08e57f5e786dd371135f3d232cbbb881fd'],
  engine:[combat+'templateCombatEngine.ts',
    'bdae6d8f986f708ef7101d77851ba014dce910294bc805799a6b3f5be89e6a3a'],
  damage:[combat+'damageCalculator.ts',
    'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
  prefixes:[combat+'mobPrefixes.ts',
    'e938b5682e4b9a084479aff91c9163c913254c979a53106c1d60aa6d66f4c4cd'],
  convert:[combat+'mobTemplateConverter.ts',
    '307df903116144d9978986e6eb2c55ed14c9e0598963ab90559d6e9152cffcdb'],
  hp:['packages/game-engine/src/hp/hpCalculator.ts',
    '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  actions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
};
const url = name => JSON.stringify(pathToFileURL(resolve(game,files[name][0])).href);
const world = stub(`
  import {state} from ${JSON.stringify(services)};
  export const db = {}, routes = {};
  const only = (name,known) => new Proxy(known,{get(_,key) {
    if (!Object.hasOwn(known,key)) throw Error('Unexpected '+name+' '+String(key));
    return known[key];
  }});
  const reads = tables => only('table',Object.fromEntries(Object.entries(tables).map(([name,[verb,run]]) =>
    [name,only(name,{[verb]:async query => run(query)})])));
  export const prisma = reads({
    player:['findUnique',() => ({username:'Player', currentZoneId:'here', activeEncounterSiteId:db.site ? 'site' : null})],
    encounterSite:['findFirst',() => ({zoneId:'here'})],
    guildExpeditionMember:['findFirst',() => db.away ? {expeditionId:'away'} : null],
    zone:['findUnique',() => ({zoneType:db.town ? 'town' : 'wild'})],
    playerBestiary:['findUnique',({where:{playerId_mobTemplateId:key}}) => db.met[key.mobTemplateId] ? key : null],
    playerBestiaryPrefix:['findUnique',({where:{playerId_mobTemplateId_prefix:key}}) =>
      db.met[key.mobTemplateId]?.includes(key.prefix) ? key : null],
    mobTemplate:['findUnique',({where}) => db.mobs.find(m => m.id === where.id) ?? null],
  });
  export const redis = only('redis',{ttl:async () => db.ttl, set:async (...args) => { db.writes.push(args); }});
  export const getHpState = async () => ({currentHp:db.hp, maxHp:db.cap});
  export const getSkillPoints = async () => ({unlockedActions:state.unlocked});
  export const Router = () => Object.fromEntries(['use','get','post'].map(verb =>
    [verb,(path,...run) => { routes[verb+' '+path] = run; }]));
  export const authenticate = null, requireActiveSeason = null, asyncHandler = run => run;
  // The form is taken as it comes. A missing variant is the plain creature.
  export const z = new Proxy(() => z,{apply:() => z,
    get:(_,key) => key === 'parse' ? body => ({prefix:null,...body}) : z});
  const excluded = () => { throw Error('Unexpected dependency'); };
  export {excluded as setHp, excluded as enterRecoveringState, excluded as assertNotOverEncumbered,
    excluded as incrementStats, excluded as checkAchievements, excluded as emitAchievementNotifications,
    excluded as respawnToHomeTown, excluded as calculateFleeResult};
`);
const engine = stub(`
  import * as real from ${url('engine')};
  import {db} from ${JSON.stringify(world)};
  ${['damage','prefixes','convert'].map(name => 'export * from '+url(name)+';').join('\n')}
  export {calculateFleeResult} from ${JSON.stringify(world)};
  export const runTemplateCombat = (...args) => db.result = real.runTemplateCombat(...args);
`);
const aliases = {
  '@pocketrealm/shared':'shared', '@pocketrealm/shared/constants/combatActionDefinitions':'actions',
  '@pocketrealm/game-engine':engine, '../middleware/errorHandler':errors, '../middleware/errorHandler.js':errors,
  '../services/trainingService':'training', '../services/expeditionLockoutService':'lockout',
  '../utils/routeHelpers.js':'helpers', './combatLogMapper':'mapper', './combatStatsService':'combatStats',
  './combatOrchestrationService':'preparation', './equipmentService':services, './attributesService':services,
  './combatTemplateService':services, './resourceService':services,
};
for (const name of ['@pocketrealm/database','express','zod','../redis','./hpService','./skillPointService',
  '../middleware/auth','../middleware/seasonGuard','../utils/asyncHandler','../services/hpService.js',
  '../services/inventoryService.js','../services/statsService.js','../services/achievementService.js',
  '../services/zoneDiscoveryService.js']) aliases[name] = world;
const {urls, close} = pinned(game,files,aliases);
await import(urls.route);
const {calculateMaxHp} = await import(urls.hp), {getCooldownRemaining} = await import(urls.training);
close();
const {db, routes} = await import(world);
const post = routes['post /fight'].at(-1);
db.mobs = mobs;

const {random, floor} = Math;
async function train(mob, prefix, seed) {
  let used = 0, cursor = seed, answer, error = null;
  Object.assign(db,{writes:[], result:null});
  Math.random = () => {
    cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
    used++;
    return cursor / 2**32;
  };
  try {
    await post({player:{playerId:'player'}, body:{mobTemplateId:mobs[mob].id, ...(prefix && {prefix:prefixes[prefix]})}},
      {json:value => { answer = value; }});
  } catch (failure) {
    if (!failure.code) throw failure;
    error = failure.code;
  } finally {
    Math.random = random;
  }
  return {answer, error, used, cursor, writes:db.writes, result:db.result};
}

const requests = [], answers = [], counts = {}, executed = new Set(), variants = new Set();
const bump = name => { counts[name] = (counts[name] ?? 0) + 1; };
const skills = ['melee','ranged','magic'], cooldown = ['training:cooldown:player','1','EX',60];

// Independent fixed sequence for the choice of cases.
let word = 0x7a11;
const pick = n => {
  word = (Math.imul(word,1103515245) + 12345) >>> 0;
  return floor((word >>> 8) / 2**24 * n);
};
const one = xs => xs[pick(xs.length)];
const id = name => { const i = actions.findIndex(a => a.id === name); assert.ok(i >= 0,name); return i; };
const code = name => { const i = mobs.findIndex(m => m.name === name); assert.ok(i >= 0,name); return i; };
const always = (...xs) => xs.map(x => [x,0,0,0,50,'-']);
const bare = await kit([]), wolf = await kit([33,14,28,36,3,2,1]), wraith = await kit([30,24,28,36,3,2]);
const lich = await kit([32,24,28,36,3,2]), broken = await kit([42,14],[42]);
const hands = [bare,await kit([41]),await kit([42]),await kit([43]),await kit([1,2,3,4]),wolf,wraith,lich,broken];
const tank = [104,0,0,0,0,0], strong = [30,60,14,0,0,0];
const profiles = [[5,0,0,0,0,0],tank,[5,0,0,0,0,99],strong,[30,0,0,70,4,0],[30,0,70,0,4,0],[17,21,12,14,19,20]];
const veteran = [85,93,97], potions = actions.flatMap((a,i) => a.potionType ? [i] : []);
assert.deepEqual([mobs.length,prefixes.length,actions.length,potions.length],[107,11,50,6]);

// The hunt fills in what the readers of the character return.
async function prepare(args) {
  const test = {gear:bare, profile:tank, levels:veteran, prefix:0, rotation:always(0), ...args};
  const r = await hunt({...test, hp:test.hp || (test.hp === 0 ? 1 : undefined)}), f = r.request.split('\t');
  Object.assign(db,{site:false, away:false, town:true, ttl:-2, met:{[mobs[test.mob].id]:prefixes.slice(1)}, hp:test.hp ?? Number(f[6]),
    cap:calculateMaxHp({vitalityLevel:test.profile[0],equipmentHealthBonus:test.gear.equipment.health})});
  const request = ['P',...f.slice(0,6),...f.slice(9,26),db.hp,...f.slice(7,9),...f.slice(26,28),f[29],...f.slice(30,34),
    test.rotation.length,...test.rotation.flat()].join('\t');
  return {test, r, request};
}

async function run(args) {
  const {test, r, request} = await prepare({seed:Math.imul(requests.length+1,0x9e3779b1) >>> 0, ...args});
  const {answer, error, used, cursor, writes, result} = await train(test.mob,test.prefix,test.seed);
  assert.deepEqual([error,used,cursor,writes],[null,r.used,r.next.seed,[cooldown]]);
  assert.deepEqual(result.log,r.log);
  assert.deepEqual(result.potionsConsumed,[]);
  assert.deepEqual([result.combatantAHpRemaining,result.combatantBHpRemaining,result.combatantAStaminaRemaining,
    result.combatantAManaRemaining,result.combatantBMaxHp,...skills.map(k => result.damageByScalingStat[k]),
    ...skills.map(k => result.resourceCostByScalingStat[k])],
    [r.final[0],r.final[1],r.next.stamina,r.next.mana,r.words[8],...r.words.slice(13,19)]);
  assert.deepEqual([answer.cooldownSeconds,answer.combat.outcome,answer.combat.log.length],[60,result.outcome,r.log.length]);
  requests.push(request);
  // The reward and the potions of the hunt have no counterpart here.
  answers.push(['OK',...r.words.slice(0,9),...r.words.slice(10,19),...r.rounds.flatMap(x => [x.player,x.mob,...x.end,
    x.defend,x.spell,x.intended,x.action,x.reason,x.executed,x.healed,x.enemy_healed,x.player_tick,x.enemy_tick])].join('\t'));
  variants.add(test.mob+' '+test.prefix);
  bump(result.outcome);
  for (const x of r.rounds) {
    executed.add(x.action);
    bump('rounds');
    // A step with two potions has nothing else to play and wastes its round.
    if (x.reason === 6) bump(actions[x.action].potionType ? 'potionWasted' : 'potionReplaced');
    else assert.ok(!actions[x.action].potionType);
    if (x.reason >= 1 && x.reason <= 3) bump('exhausted');
    if (x.reason === 4) bump('notLearned');
    if (!x.executed) bump('interrupted');
    if (x.player_tick || x.enemy_tick) bump('lastingEffect');
    if (x.healed) bump('healed');
  }
  if (!r.first) bump('creatureFirst');
}

// 1. Every creature in every variant, with changing characters and templates.
const kinds = ['Venom-Touched','Weakened','Withered','Rooted','Enraged','Nothing'];
function anySlot() {
  const kind = pick(3) ? 0 : 1+pick(8), normal = pick(50);
  if (!kind) return [normal,0,0,0,50,'-'];
  return [normal,kind,kind <= 2 ? pick(3) : 0,kind <= 2 ? pick(101) : 0,pick(4) ? pick(50) : one(potions),
    kind >= 3 && kind <= 6 ? one(kinds) : '-'];
}
for (let v=0; v<107*11; v++) {
  const gear = hands[v%hands.length], young = v%7 === 0 && !(gear.weapon?.requiredLevel > 25);
  await run({gear, mob:floor(v/11), prefix:v%11, profile:profiles[floor(v/5)%profiles.length],
    levels:young ? [25,25,25] : veteran, reset:young || v%6 === 0,
    rotation:v%5 ? Array.from({length:1+pick(6)},anySlot) : always(0),
    ...(v%4 === 1 && {hp:1+pick(100)}), ...(v%4 === 2 && {stamina:pick(60), mana:pick(50)})});
}
assert.equal(variants.size,107*11);

// 2. Each action with its own weapon. A potion finds an empty bag.
for (const [i,a] of actions.entries()) {
  const gear = {ranged:wraith, magic:lich}[a.scalingStat] ?? wolf;
  for (const rotation of [always(i),always(i,0,i),[[3,1,0,90,i,'-']]]) {
    await run({gear, mob:pick(107), prefix:pick(11), profile:one([tank,strong]), hp:60, rotation});
  }
}
assert.equal(executed.size,actions.length);

// 3. Nobody falls in a hundred rounds.
await run({gear:wolf, mob:code('Forest Rat'), rotation:always(id('defend'))});
assert.ok(counts.draw > 0);

// 4. The original also starts a fight without health. Native training does not.
for (let n=0; n<400; n++) {
  const {test} = await prepare({gear:hands[n%hands.length], mob:pick(107), prefix:pick(11), profile:one(profiles), hp:0,
    seed:Math.imul(n+1,0x9e3779b1) >>> 0, rotation:always(pick(50),pick(50))});
  const {error, result:{log, totalRounds, outcome}} = await train(test.mob,test.prefix,test.seed);
  const helped = log.some(e => e.round === 1 && e.actor === 'combatantA' && (e.leechHeal || e.healAmount && (e.healResourceType ?? 'hp') === 'hp'));
  assert.equal(error,null);
  assert.ok(totalRounds === 1 || helped);
  bump(totalRounds > 1 ? 'withoutHealthLonger' : 'withoutHealth_'+outcome);
}

// 5. Every combination of refusals. None of them writes or draws anything.
const START = Date.UTC(2026,0,1), rat = code('Forest Rat');
for (let n=0; n<64; n++) {
  const [away,site,road,soon,stranger,unmet] = [32,16,8,4,2,1].map(bit => Boolean(n & bit));
  await prepare({mob:rat, seed:7});
  Object.assign(db,{site, away, town:!road, ttl:soon ? 20 : -2, met:stranger ? {} : {[mobs[rat].id]:unmet ? [prefixes[1]] : prefixes}});
  const {error, writes, used} = await train(rat,4,7);
  assert.deepEqual([Boolean(error),writes.length,used > 0],[n > 0,Number(!error),!error]);
  if (site) { assert.equal(error,'ENCOUNTER_SITE_LOCKED'); bump('lockedBySite'); continue; }
  if (away) { assert.equal(error,'EXPEDITION_LOCKED'); bump('lockedByExpedition'); continue; }
  for (const health of [0,1]) {
    requests.push(['T',Number(!road),START,START+(soon ? 40_000 : 60_000),Number(!stranger),Number(!unmet),health].join('\t'));
    answers.push(error ? 'ERR\t'+error : health ? 'OK\t0' : 'ERR\tNO_HP');
  }
  // The plain creature needs no variant.
  if (unmet && !stranger && !road && !soon) assert.equal((await train(rat,0,7)).error,null);
}
// The session store counts whole seconds down and then forgets the key.
for (const [spent,ttl] of [[0,60],[1,59],[30,30],[59,1],[60,-2],[61,-2],[86_400,-2]]) {
  db.ttl = ttl;
  const left = await getCooldownRemaining('player');
  requests.push(['T',1,START,START+1000*spent,1,1,1].join('\t'));
  answers.push(left ? 'ERR\tTRAINING_COOLDOWN' : 'OK\t0');
}
assert.equal(Math.random,random);

// Native refusals outside the reach of the original service.
const fields = requests[0].split('\t'), refused = [];
for (const [at,value] of [[1,0],[7,0],[10,16],[24,0],[24,9999],[25,9999],[26,9999],[27,107],[28,11]]) {
  refused.push(fields.with(at,value).join('\t'));
}
refused.push(requests[0]+'\t0',fields.slice(0,-1).join('\t'),'P','T\t2\t0\t0\t1\t1\t1');

for (const name of ['victory','defeat','draw','potionReplaced','potionWasted','exhausted','notLearned','interrupted','lastingEffect',
  'healed','creatureFirst','withoutHealth_defeat','withoutHealthLonger','lockedBySite','lockedByExpedition']) {
  assert.ok(counts[name] > 0,'Missing coverage for '+name);
}

function where(at) {
  const head = ['status','outcome','rounds','draws','next word','hp','stamina','mana','enemy hp','enemy maximum','first',
    'player hits','enemy hits',...skills.map(k => k+' damage'),...skills.map(k => k+' cost')];
  if (at < head.length) return head[at];
  const row = ['damage','enemy damage','hp','enemy hp','stamina','mana','defend','spell','intended','action','reason',
    'executed','healed','enemy healed','lasting damage','enemy lasting damage'];
  return 'round '+(1+floor((at-head.length)/row.length))+' '+row[(at-head.length)%row.length];
}
function compare(output) {
  assert.ok(output.endsWith('\n'),'missing final LF');
  const lines = output.slice(0,-1).split('\n');
  assert.equal(lines.length,requests.length+refused.length,'probe row count');
  for (const [i,line] of lines.entries()) {
    if (i >= requests.length) {
      assert.match(line,/^ERR\t./,'row '+(i+1)+' must be refused');
      continue;
    }
    if (line === answers[i]) continue;
    const actual = line.split('\t'), wanted = answers[i].split('\t');
    // The rounds explain a wrong total, so look at them first.
    let j = wanted.findIndex((w,at) => at > 18 && w !== actual[at]);
    if (j < 0 || actual[0] !== 'OK') j = wanted.findIndex((w,at) => w !== actual[at]);
    if (j < 0) j = wanted.length;
    throw Error(`row ${i+1} ${where(j)}: expected ${wanted[j]}, got ${actual[j]}`
      + (actual[0] === 'ERR' ? ' ('+line+')' : '') + ' for ' + requests[i].slice(0,600));
  }
}
const input = [...requests,...refused].join('\n') + '\n', output = answers.join('\n') + '\n';
if (compared) compare(execFileSync(positionals[0],[],{input, encoding:'utf8', env:{}, timeout:300_000, maxBuffer:2**29}));

// The comparison itself must notice single wrong words.
const right = output + refused.map(() => 'ERR\trefused\n').join('');
compare(right);
let controls = 0;
const wrong = (text, pattern) => { assert.throws(() => compare(text),pattern); controls++; };
wrong(right.slice(0,-1),/missing final LF/);
wrong(right.slice(right.indexOf('\n')+1),/probe row count/);
const first = answers[0].split('\t'), rest = right.slice(answers[0].length);
for (let at=1; at<=34; at++) wrong(first.with(at,'999999').join('\t')+rest,/^Error: row 1 /);
wrong(output + refused.map(() => 'OK\n').join(''),/must be refused/);
// One refusal in the place of another.
const late = answers.indexOf('ERR\tTRAINING_COOLDOWN');
wrong(right.split('\n').with(late,'ERR\tNOT_IN_TOWN').join('\n'),new RegExp('^Error: row '+(late+1)+' '));

const hash = text => createHash('sha256').update(text).digest('hex');
console.log(JSON.stringify({revision, compared, requests:requests.length, refused:refused.length, controls,
  variants:variants.size, actions:executed.size, counts:Object.fromEntries(Object.entries(counts).sort()),
  input_sha256:hash(input), output_sha256:hash(output)}));
