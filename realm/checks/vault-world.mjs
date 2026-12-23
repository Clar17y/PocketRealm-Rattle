// Node 24, serial, offline. Only pinned service results feed vault_world.py.
// Synthetic discoveries, player storage, HTTP guards, respawn and recovery.
// No potions, guild, events, tax, overflow, manual combat or database writes.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {once} from 'node:events';
import {Worker} from 'node:worker_threads';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {bit, fixture as vaultFixture} from './vault-reference.mjs';

const args = process.argv.slice(2);
const sample = args.at(-1) === '--sample';
if (sample) args.pop();
assert.ok(!args.length || (args.length === 2 && args[0] === '--game'));
const game = args.length ? resolve(args[1]) : fileURLToPath(new URL('../../game/', import.meta.url));
// Install stable seed IDs before loading real combat. The advancement
// fixture binds the same helpers.ts URL to different synthetic storage.
// Isolate its module cache or decay writes will hit the combat-only stub.
const vault = await vaultFixture(game);
const {room, groups} = await import('./arena-reference.mjs');
const moduleURL = new URL('./advance-reference.mjs',import.meta.url).href;
const adapter = new Worker(new URL('data:text/javascript,' + encodeURIComponent(`
  import {parentPort,workerData} from 'node:worker_threads';
  import {fixture} from ${JSON.stringify(moduleURL)};
  const advance = await fixture(workerData);
  parentPort.on('message',async args => parentPort.postMessage(await advance(...args)));
`)), {workerData:game});
async function advance(...args) {
  adapter.postMessage(args);
  const [reply] = await once(adapter,'message');
  return reply;
}
const files = {
  shared,
  types:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  xp:['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  flee:['packages/game-engine/src/hp/fleeMechanics.ts',
    'a6e57a5c2747d895b7cbcf62bdb92e25d390935ed4023d8930ec0baf6a8bf312'],
};
const source = pinned(game, files, {
  '@pocketrealm/shared':stub(['shared','types'].map(k =>
    'export * from ' + JSON.stringify(pathToFileURL(resolve(game, files[k][0])).href) + ';').join('\n')
    + 'export const SkillType = undefined, SkillXpResult = undefined;'),
});
const {xpForLevel, levelFromXp, characterLevelFromXp, applyXpGain, calculateCharacterXpGain} =
  await import(source.urls.xp);
const {calculateFleeResult} = await import(source.urls.flee);
const {DURABILITY_CONSTANTS, HP_CONSTANTS, SKILL_POINT_CONSTANTS} = await import(source.urls.shared);
source.close();

const epoch = 1700000000000, tick = 14400000;
const next = seed => (Math.imul(seed,1664525) + 1013904223) >>> 0;
const games = [];

// Explicit fixture templates. Use discovery order even when an elite is
// ahead of a normal opponent. Mini-bosses occupy the last large-site slot.
function site(zone, family, mob, rooms, age=0) {
  const size = Math.min(rooms.length - 1, 2);
  assert.ok(vault.links.some(([z,f,lo,hi]) => z === zone && f === family && lo <= size && size <= hi));
  assert.equal(groups[mob], vault.zones[zone].id + '/' + vault.families[family].id);
  const slots = rooms.flatMap((roles, i) => roles.map(role => [mob,role,0,i+1]));
  return {zone,family,size,slots,at:epoch-age,status:[0,0,0]};
}

function start(den, seed, {armed=true, hp=armed ? 130 : 125, turns=64000, copies=1,
  level=100, window=0, forest=false}={}) {
  const {zone,at,family,size,slots} = den;
  const sites = Array.from({length:copies}, (_,i) => structuredClone({...den,id:3+i}));
  const events = sites.map(({id}) => [3,id*10,id,family,size,slots.length]);
  const journey = {at, from:zone, to:zone, end:zone, offered:100, spent:100, level, tier:1,
    before:0, after:100, revealed:0, skill_xp:0, character_xp:0, lost:0, start_hp:125, end_hp:125,
    drops:[], events};
  const s = {zone, home:zone >= 8 ? 7 : 0, previous:[,,1,1,2,3,2,,7,7,8][zone],
    rev:37, turns, seed, hp, stamina:103, mana:53, gold:119, recovery:0, time:epoch,
    melee:{xp:xpForLevel(level),window,reset_at:epoch,points:level-1}, character_xp:192, attributes:1,
    mask:armed ? 15 : 0, wear:[0,0], stacks:{}, gear:{}, recipes:0, sites, journey, next_id:3+copies};
  if (forest) {
    // A real earlier Vermin unlock. Retain the PR6 report under PR9/10.
    const word = 4055616904;
    const [won,,,end,,,,,xp] = room(125,103,53,100,word,[[1,0,0],[1,0,0]]);
    assert.equal(won,1);
    s.forest = {seed:word,end,xp,character:calculateCharacterXpGain(xp)};
  }
  return s;
}

function award(s, raw) {
  const row = s.melee, level = levelFromXp(row.xp);
  const {xpAfterEfficiency:gain,newLevel} = applyXpGain(row.xp,level,row.window,raw,'melee');
  row.xp += gain;
  row.window += gain;
  row.points += (newLevel-level)*SKILL_POINT_CONSTANTS.POINTS_PER_LEVEL;
  const before = characterLevelFromXp(s.character_xp);
  const character = calculateCharacterXpGain(gain);
  s.character_xp += character;
  s.attributes += characterLevelFromXp(s.character_xp)-before;
  return [gain,character];
}

async function reward(s, b) {
  const loot = await vault.open(b.zone,b.family,b.total,b.automatic,b.elites,b.minis,BigInt(b.known),s.seed);
  const {seed,gear,recipe,rolls,writes,stored,pending} = loot;
  assert.deepEqual(pending,[]);
  s.seed = seed;
  if (gear) {
    assert.ok(stored);
    s.gear[gear] = (s.gear[gear] ?? 0)+1;
  }
  if (recipe) s.recipes = Number(BigInt(s.recipes) | bit(recipe));
  const materials = new Map();
  for (const [id,n] of writes) {
    s.stacks[id] = (s.stacks[id] ?? 0)+n;
    const name = vault.entries.find(e => e.item === id).itemTemplate.name;
    materials.set(name,(materials.get(name) ?? 0)+n);
  }
  // Equipment already worn costs no slots. Every distinct stack fits even
  // without relying on a merge in the in-memory service adapter.
  assert.ok(Object.keys(s.stacks).length + Object.values(s.gear).reduce((a,b) => a+b,0) <= 24);
  const piece = vault.pool(b.family).find(r => r.code === (recipe || gear));
  return {gear,recipe,rolls,materials:[...materials],writes:writes.length,piece:piece?.resultTemplate.name};
}

async function play(s, den, now) {
  if (s.recovery) return 'IS_RECOVERING';
  if (!s.hp) return 'NO_HP';
  if (den.zone !== s.zone) return 'WRONG_ZONE';
  const {slots,status,id,zone,family} = den;
  const layout = slots.map(([,role,,r]) => [r,role]);
  // First obtain the service's entry order, then replay that same immutable
  // input with the real combat mask. Only the second transaction is applied.
  const run = strike => advance(layout,status,now-den.at,strike);
  const {plan} = await run(0);
  const [current,count,cost] = plan;
  if (!count) return 'SITE_DECAYED';
  if (cost > s.turns) return 'INSUFFICIENT_TURNS';
  const order = plan.slice(5,5+count);
  const party = order.map(i => slots[i].slice(0,3));
  const {hp,stamina,mana,mask,seed,gold} = s;
  const level = levelFromXp(s.melee.xp);
  const inputs = party.map(([mob,role,prefix]) => [mob,prefix,role]);
  const [won,rounds,,end,life,energy,magic,killed,raw,playerHits,mobHits,...log] =
    room(hp,stamina,mana,level,seed,inputs,mask);
  const result = await run(killed);
  assert.deepEqual(result.plan,plan);
  assert.equal(result.cleared,won);
  den.status = result.status;
  const [dead,gone,automatic] = den.status;
  const complete = Number((dead | gone) === (1 << slots.length)-1);
  const [elites,minis] = result.roles;
  const known = Number(BigInt(s.recipes) | BigInt(s.forest ? 1 : 0));
  const b = {at:now,id,zone,family,room:current,total:slots.at(-1)[3],hp,stamina,mana,level,mask,
    seed,gold,party,complete,automatic,elites,minis,known,skill_xp:0,character_xp:0};
  s.last = b;
  // The only advancing clock crosses a decay boundary by 1 ms, below
  // the whole-second resource and bank regeneration intervals.
  assert.ok(now >= s.time && now-s.time < 1000);
  Object.assign(s,{time:now,seed:end,hp:life,stamina:energy,mana:magic,turns:s.turns-cost});
  if (mask) {
    const wear = hits => Math.round(100*hits*DURABILITY_CONSTANTS.COMBAT_DEGRADATION);
    s.wear[0] += wear(mobHits);
    s.wear[1] += wear(playerHits);
    assert.ok(s.wear[0] < 6000 && s.wear[1] < 9000);
  }
  let loot = null, outcome = complete ? 'site_cleared' : 'cleared';
  if (won) {
    [b.skill_xp,b.character_xp] = award(s,raw);
    if (complete) loot = await reward(s,b);
  } else {
    assert.equal(raw,0);
    assert.equal(complete,0);
    s.seed = next(end);
    const loss = calculateFleeResult({evasionLevel:0,mobLevel:1,maxHp:mask ? 130 : 125,currentGold:gold},
      s.seed / 2**32);
    outcome = loss.outcome;
    s.hp = loss.remainingHp;
    s.gold -= loss.goldLost;
    s.recovery = loss.recoveryCost ?? 0;
    if (s.recovery) Object.assign(s,{zone:s.home,previous:11});
  }
  const history = Array.from({length:rounds}, (_,i) => log[i*(3+count)]);
  return {outcome,killed,history,loot};
}

async function campaign(group, initial, requests) {
  const s = structuredClone(initial), steps = [];
  if (s.forest) {
    const earlier = await vault.open(1,0,1,1,0,0,0n,s.forest.end);
    assert.equal(earlier.recipe,1);
  }
  let now = epoch;
  for (const {action='world-room',id=3,expect=null,restart=false,elapsed=0} of requests) {
    assert.ok(!elapsed || restart);
    now += elapsed;
    const before = structuredClone(s), stale = expect === 'STALE_FORM';
    const form = {rev:s.rev-Number(stale)};
    const den = s.sites.find(d => d.id === id);
    let code = null, result = null;
    if (action !== 'recover') form.site = id;
    if (stale) code = 'STALE_FORM';
    else if (action === 'recover') {
      assert.ok(s.recovery && s.turns >= s.recovery);
      s.turns -= s.recovery;
      s.hp = Math.floor(s.recovery*HP_CONSTANTS.RECOVERY_EXIT_HP_PERCENT);
      s.recovery = 0;
    } else if (!den) code = 'NOT_FOUND';
    else if (action === 'abandon-world') {
      if (s.zone !== den.zone) code = 'WRONG_ZONE';
      else s.sites.splice(s.sites.indexOf(den),1);
    } else {
      assert.equal(action,'world-room');
      const played = await play(s,den,now);
      if (typeof played === 'string') code = played;
      else {
        result = played;
        if (s.last.complete) s.sites.splice(s.sites.indexOf(den),1);
      }
    }
    assert.equal(code,expect,group+' '+action+' '+code);
    if (code) assert.deepEqual(s,before);
    else s.rev++;
    steps.push({action,form,code,now,restart,result,stored:code ? null : structuredClone(s)});
  }
  games.push({group,initial,steps});
  return steps;
}

const fight = {}, stale = {expect:'STALE_FORM'}, missing = {expect:'NOT_FOUND'};
const abandon = {action:'abandon-world'}, reopen = {restart:true};
const large = [[1,0],[0,0],[0,0],[0,2]];
const medium = [[0,0,0],[0,0,1]];
const wolves = age => site(2,3,11,large,age);
const rats = age => site(3,0,35,medium,age);
const pair = site(2,3,11,[[0,0]]);

// Commit every room, reopen with the same timestamp and consume exactly
// the cost of eight opponents. No XP, wear or rewards on duplicate posts.
const four = await campaign('four',start(wolves(0),17,{turns:400}),
  [fight,stale,reopen,fight,reopen,{...stale,restart:true},missing]);
const final = four[4].stored;
assert.deepEqual([final.turns,final.last.automatic,final.last.elites,final.last.minis],[0,4,1,1]);
assert.deepEqual(four[0].stored.last.party,[[11,0,0],[11,1,0]]);

// Slot two dies first in combat despite the elite's lower persistent index.
// A restart must charge just the one surviving opponent on retry.
for (const [outcome,seed] of [['clean_escape',3668339987],['wounded_escape',1161830751],['knockout',2027808452]]) {
  const fragile = site(2,3,11,[[0,1,0]],tick);
  const retry = outcome === 'knockout'
    ? [{restart:true,expect:'IS_RECOVERING'},{action:'recover'},{expect:'WRONG_ZONE'}]
    : [reopen,stale];
  const steps = await campaign(outcome,start(fragile,seed,{hp:1}),[fight,stale,...retry]);
  assert.equal(steps[0].result.outcome,outcome);
  assert.deepEqual(steps[0].stored.sites[0].status,[4,1,0]);
  if (outcome !== 'knockout') assert.deepEqual(steps[2].stored.last.party,[[11,1,0]]);
}

// Two expirations, then one kill. The third expiration skips that kill.
const timed = await campaign('boundary',start(rats(3*tick-1),17,{turns:150}),
  [fight,{expect:'INSUFFICIENT_TURNS'},{restart:true,elapsed:1},stale,missing]);
assert.deepEqual(timed[0].stored.sites[0].status,[4,3,1]);
assert.equal(timed[2].stored.turns,0);
assert.equal(timed[2].stored.last.automatic,2);
const expired = {expect:'SITE_DECAYED'};
await campaign('expired',start(rats(6*tick),17),[expired,{...expired,restart:true},abandon,missing]);
await campaign('unpaid',start(pair,17,{turns:99}),[{expect:'INSUFFICIENT_TURNS'},abandon,missing]);
await campaign('depleted',start(pair,17,{turns:100,copies:2}),
  [fight,{id:4,expect:'INSUFFICIENT_TURNS'},missing]);
const away = {...start(pair,17),zone:3};
await campaign('away',away,[{expect:'WRONG_ZONE'},{...abandon,expect:'WRONG_ZONE'}]);

// A tier-two Giant Cave Spider dies just before its lethal venom tick.
// Victory at zero HP pays the chest and XP without knockout or respawn.
const venom = start(site(3,0,37,[[0,1]],tick),0,{armed:false,hp:25,copies:2});
Object.assign(venom.journey,{tier:2,before:12000,after:12100});
const [zero] = await campaign('zero-hp-win',venom,[fight,stale,{id:4,restart:true,expect:'NO_HP'}]);
assert.deepEqual([zero.stored.hp,zero.stored.recovery,zero.stored.last.complete],[0,0,1]);
assert.ok(zero.stored.last.skill_xp > 0);

const novice = start(site(3,0,35,[[0,0]],tick),17,{armed:false,level:1});
novice.melee.xp = xpForLevel(2)-1;
const [levelled] = await campaign('level-up',novice,[fight,{...missing,restart:true}]);
assert.equal(levelled.stored.melee.points,1);

// Touch two discoveries out of order, then remove both without replacing
// the last battle. The report remains replayable even with no sites left.
await campaign('abandon',start(wolves(0),17,{copies:2}),
  [{id:4},fight,{...abandon,id:4,restart:true},abandon,{...missing,restart:true}]);

// Same family and rolls with and without a recipe learned at Forest Edge.
for (const forest of [false,true]) {
  const [step] = await campaign('vermin-'+forest,start(rats(5*tick),500282233,{forest}),
    [fight,{...missing,restart:true}]);
  assert.equal(step.result.loot.recipe,forest ? 0 : 1);
}
// A sibling site must see bit 35 even after a process restart.
const sprites = site(4,6,23,large,7*tick);
const learned = await campaign('recipe-36',start(sprites,2802362286,{copies:2}),
  [fight,{id:4,restart:true},{...stale,id:4}]);
assert.equal(learned[0].result.loot.recipe,36);
assert.equal(learned[1].stored.last.known,2**35);
const [equipped] = await campaign('gear-34',start(wolves(7*tick),774553834),[fight,{...missing,restart:true}]);
assert.equal(equipped.result.loot.gear,34);

if (!sample) {
  // Each wilderness contributes a fresh first room and a weathered final
  // room. The final survivor is a mini-boss in every zone.
  const regions = [[2,3,11],[3,8,39],[4,6,23],[5,9,47],[6,3,59],[8,13,71],[9,9,83],[10,17,99]];
  for (const [z,f,m] of regions) {
    const first = site(z,f,m,[[1,0]]);
    first.slots[1][2] = z;
    await campaign('first-'+z,start(first,17,{armed:false}),[fight,stale]);
    const last = site(z,f,m,large.slice(1),5*tick);
    const [step] = await campaign('mini-'+z,start(last,17),[fight,stale,missing]);
    assert.equal(step.stored.last.complete,1);
    assert.equal(step.stored.last.automatic,1);
  }
  for (const window of [3500,7000]) {
    const [step] = await campaign('window-'+window,start(pair,17,{window}),[fight,stale]);
    assert.equal(step.stored.last.skill_xp === 0,window === 7000);
  }
  const full = [[0,0,0,0,0],[0,0,0,0,0],[0,0,0,0,0],[0,1,0,0,2]];
  const [wide] = await campaign('twenty',start(site(2,3,11,full,14*tick),17),[fight,reopen]);
  assert.deepEqual(wide.stored.sites[0].status,[1<<14,(1<<14)-1,1]);
  const weak = start(pair,17,{hp:1,armed:false,level:1});
  const [intact] = await campaign('intact',weak,[fight,stale]);
  assert.equal(intact.result.killed,0);
}
await adapter.terminate();
console.log(JSON.stringify({revision,epoch,sample,games}));
