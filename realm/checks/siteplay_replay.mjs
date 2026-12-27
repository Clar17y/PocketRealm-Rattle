// Node 24. Run with [--game PATH] [--reference-only | path/to/siteplay/probe].
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {poolBits} from './tactics-reference.mjs';
import {revision} from '../../inventory/pinned.mjs';
import {HOUR, START, kinds, reference} from './siteplay-reference.mjs';

const {values, positionals} = parseArgs({allowPositionals:true, options:{
  game:{type:'string'}, 'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.equal(positionals.length,Number(compared),
  'usage: node realm/checks/siteplay_replay.mjs [--game PATH] (--reference-only | PROBE)');
const {play, start, lock, kit, mobs, groups, actions, names, load, events, kindOf} = await reference(values.game);
const {random, floor} = Math;

const requests = [], answers = [], counts = {}, executed = new Set(), moves = new Map(), drunk = Array(14).fill(0);
const bump = (name, n = 1) => { counts[name] = (counts[name] ?? 0) + n; };
const ask = (request, answer) => { requests.push(request.join('\t')); answers.push(['OK',...answer].join('\t')); };

// Independent fixed sequence for the choice of cases.
let word = 0x51e7;
const pick = n => {
  word = (Math.imul(word,1103515245) + 12345) >>> 0;
  return floor((word >>> 8) / 2**24 * n);
};
const one = xs => xs[pick(xs.length)];
const id = name => { const i = actions.findIndex(a => a.id === name); assert.ok(i >= 0,name); return i; };
const code = name => { const i = mobs.findIndex(m => m.name === name); assert.ok(i >= 0,name); return i; };
const always = (...xs) => xs.map(x => [x,0,0,0,50,'-']);
const below = (pool,pct,yes,no) => [no,1,pool,pct,yes,'-'];
const above = (pool,pct,yes,no) => [no,2,pool,pct,yes,'-'];
const effect = (kind,name,yes,no) => [no,kind,0,0,yes,name];

const bare = await kit([]), sword = await kit([41]), bow = await kit([42]), staff = await kit([43]);
const old = await kit([1,2,3,4]), wolf = await kit([33,14,28,36,3,2,1]), wraith = await kit([30,24,28,36,3,2]);
const lich = await kit([32,24,28,36,3,2]), broken = await kit([42,14],[42]);
const hands = [bare,sword,bow,staff,old,wolf,wraith,lich,broken];
const plain = [5,0,0,0,0,0], tank = [104,0,0,0,0,0], quick = [5,0,0,0,0,99], strong = [30,60,14,0,0,0];
const wise = [30,0,0,70,4,0], sharp = [30,0,70,0,4,0], mixed = [17,21,12,14,19,20];
const profiles = [plain,tank,quick,strong,wise,sharp,mixed];
const veteran = [85,93,97], novice = [1,1,1], full = Array(14).fill(3);
const potions = actions.flatMap((a,i) => a.potionType ? [i] : []);
assert.deepEqual([actions.length,potions.length],[50,6]);
const statuses = [...new Set([...actions.flatMap(a => a.effect ? [a.effect.name] : []),'Enraged','Frenzied','Rooted',
  'Blinded','Withered','Weakened','Venom-Touched','Potion Sickness','Resist Potion','Resist Potion (Magic)',
  'Elixir of Power','Nothing'])];

function inspect(r, templates) {
  const last = r.seen.at(-1).result, n = r.seen.length;
  bump(['unfinished','cleared','defeated','bothFell'][r.outcome]);
  bump('rounds',n);
  bump('enemies',r.order.length);
  if (r.auto) {
    bump('automatic');
    if (r.outcome === 1 && last.allPlayersDead) bump('automaticWinWithoutHealth');
    if (r.outcome === 2 && !last.allPlayersDead) { assert.equal(n,100); bump('automaticLimit'); }
    if (r.outcome === 2 && last.mobsAfter.length < r.order.length) bump('automaticPartialDefeat');
  } else {
    if (n > 100) bump('manualBeyondHundred');
    if (r.outcome === 2 && last.mobsAfter.length < r.order.length) bump('manualPartialDefeat');
  }
  if (Object.values(r.contributions.damageByScalingStat).filter(Boolean).length > 1) bump('mixedDamage');
  let previous = null;
  for (const [i,{before,choice,result}] of r.seen.entries()) {
    const [hero] = before.participants, [after] = result.participantResults, {phases, telegraphs} = result.roundLog;
    executed.add(after.actionId);
    const [index,target] = r.choices[i] ?? [0], slots = templates[index].length ? templates[index] : always(0);
    const [normal,kind,,,then] = slots[i%slots.length];
    if (previous !== null && previous !== index) bump('templateSwitch');
    previous = index;
    if (kind && normal !== then) bump('condition'+kind+(choice.intendedActionId === actions[then].id ? 'met' : 'unmet'));
    const rooted = hero.activeEffects.some(e => e.stat === 'rooted');
    if (rooted) bump('rooted');
    if (after.wasExhausted) bump('exhausted_'+choice.exhaustedReason);
    if (choice.action.potionType && !rooted && !after.potionsConsumed.length) {
      bump(after.actionId === choice.action.id ? 'potionRefused' : 'potionReplaced');
      if (hero.activeEffects.some(e => e.stat === 'potionSickness')) bump('potionSick');
      if (after.actionId !== choice.action.id) bump('replacedBy_'+choice.alternateAction.category);
    }
    if (choice.action.potionType === 'cleanse' && after.potionsConsumed.length) bump('cleansed');
    for (const {name} of after.potionsConsumed) drunk[names.indexOf(name)]++;
    if (target !== undefined) {
      const there = before.mobs.some(m => m.id === 'encounter-mob-'+target);
      bump(there ? 'targetChosen' : r.order.includes('encounter-mob-'+target) ? 'targetDead' : 'targetUnknown');
    }
    const blows = phases.playerAttacks.filter(e => e.entryType === 'attack');
    if (blows.length > 1) bump('sweep');
    for (const b of blows) {
      if (b.crit) bump('critical');
      if (!b.hit) bump('miss');
      if (b.splashCascade?.length) bump(b.hit ? 'jumpHit' : 'jumpMiss');
      if (b.splashCascade?.length > 2) bump('longJump');
      if (actions[id(b.actionId)].effect?.alwaysApplies && !(b.hit && !b.splashCascade)) bump('lastingAfterMiss');
      if (b.totalDamage > (before.mobs.find(m => m.id === b.targetMobId)?.hp ?? Infinity)) bump('overkill');
    }
    for (const [j,{mobId,actionId,actionLabel,targets,wasTelegraphed}] of phases.mobActions.entries()) {
      const {role, stats:{damageType}} = before.mobs.find(m => m.id === mobId);
      moves.set([actionId,Number(role === 'mini_boss'),Number(damageType === 'magic')].join('\t'),actionLabel);
      const [t] = targets;
      if (t) bump(t.blocked ? 'blocked' : t.dodged ? 'dodged' : 'struck');
      if (t?.knockedOut) bump('knockedOut');
      if (!t && !['pinned','boss_enrage','boss_frenzy'].includes(actionId)) bump('actedAfterKnockout');
      if (result.mobActionResults[j].healingDone) bump('leech');
      if (wasTelegraphed) bump('finisher');
    }
    bump('announced',telegraphs.length);
    for (const t of phases.effectTicks) {
      bump(t.targetType+'Tick'+(t.hpAfter ? '' : 'Lethal'));
      // No weapon attack leaves damage behind, so every tick earns for its skill.
      if (t.targetType === 'mob') assert.ok(t.sourceScalingStat);
    }
    const stacked = after.activeEffectsAfter.map(e => e.name);
    if (new Set(stacked).size < stacked.length) bump('stackedOnPlayer');
    if (result.mobsAfter.some(m => new Set(m.activeEffects.map(e => e.name)).size < m.activeEffects.length)) bump('stackedOnEnemy');
    if (after.staminaAfter % 1) bump('fractionalStamina');
    if (after.manaAfter % 1) bump('fractionalMana');
    if (after.healingDone && !after.potionsConsumed.length) bump('healed');
    for (const {mobId,warningText} of telegraphs) {
      const mob = result.mobsAfter.find(m => m.id === mobId);
      assert.equal(mob.role,'mini_boss');
      assert.equal(result.roundLog.round%5,4);
      assert.match(warningText,/ is preparing (EXECUTION STRIKE|ARCANE SPIKE)!$/);
    }
    if (result.mobsAfter.some(m => m.role === 'mini_boss') && result.roundLog.round%5 === 4) assert.ok(telegraphs.length);
  }
}

const base = {gear:bare, profile:tank, levels:veteran};
// A separate projection leaves the historical result and cursor record
// unchanged. Include every hit check (also the first miss of a cascade),
// the dose before regeneration, and strength of each surviving effect.
const detailRequests = [], detailAnswers = [], detailDigest = createHash('sha256');
function details(r) {
  const words = [], chances = new Set();
  function odds(e) {
    chances.add(words.length+2);
    words.push(e.attackerHitScore ?? e.mobHitScore,e.defenderAvoidScore ?? e.playerAvoidScore,
      e.hitChance === undefined ? '-' : poolBits(e.hitChance),
      e.hitRollValue === undefined ? '-' : poolBits(e.hitRollValue));
  }
  for (const {result} of r.seen) {
    const {phases} = result.roundLog, [after] = result.participantResults;
    const blows = phases.playerAttacks.filter(e => e.entryType === 'attack')
      .flatMap(e => [e,...e.splashCascade ?? []]);
    words.push(poolBits(after.potionsConsumed[0]?.healAmount ?? 0),blows.length);
    for (const e of blows) odds(e);
    for (const move of phases.mobActions) for (const target of move.targets) odds(target);
    for (const e of [...result.mobsAfter.flatMap(m => m.activeEffects),...after.activeEffectsAfter]) {
      words.push(e.stat,e.stat === 'attackPercent' ? Math.round(e.modifier*100) : e.modifier,e.damagePerRound ?? 0);
    }
  }
  detailRequests.push('D'+r.request.slice(1));
  detailAnswers.push('\t'+words.join('\t'));
  // The system's pow decides the last bit of a hit chance. The probe must give the same one, the digest leaves it out.
  detailDigest.update(words.filter((_,i) => !chances.has(i)).join('\t')+'\n');
}

async function run(args) {
  const test = {...base, templates:[[]], seed:Math.imul(requests.length+1,0x9e3779b1) >>> 0, ...args};
  const r = await play(test);
  r.auto = test.manual === false;
  assert.equal(r.error,null);
  assert.ok(r.seen.length > 0);
  details(r);
  requests.push(r.request);
  answers.push(r.reply);
  inspect(r,test.templates);
  settle(r,test);
  return r;
}

// What the original stored at the end, against the native settlement rules.
function settle(r, {strategy = [], hours = 0, end = hours, manual = true, stock = Array(14).fill(0)}) {
  if (!r.outcome) { assert.equal(r.log,null); return; }
  const now = new Date(START + (manual && r.seen.length > 1 ? end : hours)*HOUR);
  const {mobs:kept} = load.applyEncounterSiteDecayInMemory(r.first,new Date(START),now);
  const left = new Set(r.seen.at(-1).result.mobsAfter.map(m => m.id));
  const fallen = r.order.map(id => Number(!left.has(id)));
  const fresh = r.order.map(id => Number(kept[r.slotOf(id)].status === 'alive'));
  const {rewards:{xp}, mode, outcome} = r.log.result;
  assert.deepEqual([mode,outcome],[manual ? 'manual' : 'auto',r.outcome === 2 ? 'defeated' : 'cleared']);
  const killed = r.asked.quests.find(([type]) => type === 'kill_count')?.[1] ?? 0;
  let mask = 0;
  if (r.site) for (const [i,id] of r.order.entries()) {
    if (r.site.mobs.mobs[r.slotOf(id)].status === 'defeated') mask |= 1 << i;
  } else {
    for (const [i,flag] of fresh.entries()) if (flag) mask |= 1 << i;
  }
  const count = mask.toString(2).replaceAll('0','').length;
  assert.equal(killed,r.outcome === 2 ? 0 : count);
  const rooms = r.site ? r.site.roomStrategy : [...strategy.map(mode => ({mode})),{mode:manual ? 'manual' : 'auto'}];
  const byHand = rooms.filter(x => x.mode === 'manual').length;
  const bonus = r.asked.chest?.autoResolvedBonusRooms ?? rooms.length-byHand;
  assert.equal(rooms.length,strategy.length + Number(r.outcome !== 2 && count > 0));
  ask(['S',r.outcome,Number(manual),r.order.length,rooms.length,byHand,
    ...r.lineup.flatMap(([,xp],i) => [xp,fallen[i],fresh[i]])],[r.log.turnsSpent,mask,xp,bonus]);
  bump('settled');
  if (r.asked.chest) bump('chest');
  if (r.outcome !== 2 && !count) bump('nothingLeftToWin');
  if (fresh.includes(0)) bump('decayedDuringFight');
  assert.deepEqual(r.asked.hits,r.hits);
  assert.equal(r.asked.pools[0],r.seen.at(-1).result.participantResults[0].hpAfter);
  assert.equal(r.session,0);
  assert.equal(Boolean(r.asked.flee),r.outcome === 2 || r.outcome === 3);
  if (r.outcome !== 2 && xp) assert.equal(r.answer.xpGrants.reduce((sum,g) => sum+g.xp,0),xp);
  assert.deepEqual(r.bag.map(row => row.quantity),stock.map((n,i) => n - r.consumed[i]));
}

// Every enemy family with all three roles in one room.
const clans = [...new Set(groups)].map(group => groups.flatMap((g,i) => g === group ? [i] : []));
const room = (clan, size) => Array.from({length:size},(_,i) => [one(clan),pick(3) ? 0 : pick(11),(i+pick(2))%3]);

// 1. Each action alone, by hand and automatically, for its own weapon.
for (const [i,a] of actions.entries()) {
  const gear = {ranged:wraith, magic:lich}[a.scalingStat] ?? wolf;
  for (const [n,manual] of [true,false,true,false].entries()) {
    const slots = n < 2 ? always(i) : always(i,0,i);
    await run({gear, profile:n%2 ? mixed : tank, templates:[slots], manual, stock:full, party:room(one(clans),2+n%4),
      limit:40, next:() => [0,...(n ? [] : [pick(5)])]});
  }
}
assert.equal(executed.size,actions.length);

// The same for a new character, whose numbers are the smallest. The training weapons are the only ones for level 1.
for (let n=0; n<60; n++) {
  await run({gear:one([bare,sword,bow,staff]), profile:one([plain,tank,quick]), levels:novice, manual:Boolean(n%2), stock:full, limit:40,
    templates:[always(pick(3),one([0,...potions]),pick(12))], party:room(clans[n%clans.length],1+n%3)});
}

// 2. Both branches of every condition.
const [heavy,defend] = [id('heavy_attack'),id('defend')];
for (let n=0; n<60; n++) {
  const hero = {gear:one(hands.slice(5,8)), profile:one([tank,strong,wise,mixed]), manual:Boolean(n%2), limit:30, stock:full};
  await run({...hero, party:room(one(clans),1+n%5), templates:[[
    below(n%3,one([10,50,90,100]),heavy,0), above(n%3,one([0,40,99]),1,defend),
    effect(3,one(statuses),heavy,0), effect(4,one(['Rooted','Venom-Touched','Weakened','Withered','Blinded']),defend,1),
    effect(5,one(statuses),1,heavy), effect(6,one(['Venom-Touched','Weakened']),0,defend),
    [0,7,0,0,one(potions),'-'], [1,8,0,0,id('use_cleanse_potion'),'-'],
  ]]});
}
for (const a of actions.filter(a => a.actionType === 'buff')) {
  const own = actions.indexOf(a);
  await run({gear:lich, profile:wise, party:room(clans[3],2), limit:20,
    templates:[[effect(3,a.effect.name,0,own),effect(5,a.effect.name,own,1)]]});
}

// 3. Every enemy, prefix and role with random templates and room mates.
function anySlot() {
  const kind = pick(3) ? 0 : 1+pick(8), normal = pick(50);
  if (!kind) return [normal,0,0,0,50,'-'];
  const named = kind >= 3 && kind <= 6;
  return [normal,kind,kind <= 2 ? pick(3) : 0,kind <= 2 ? pick(101) : 0,pick(4) ? pick(50) : one(potions),named ? one(statuses) : '-'];
}
const anyTemplate = () => Array.from({length:1+pick(6)},anySlot);
const variants = new Set();
for (const [mob,group] of groups.entries()) {
  const peers = groups.flatMap((g,i) => g === group ? [i] : []);
  for (let prefix=0; prefix<=10; prefix++) for (let role=0; role<=2; role++) {
    const v = (11*mob+prefix)*3+role;
    const party = [[mob,prefix,role],...Array.from({length:v%5},() => [one(peers),pick(11),pick(3)])];
    for (const triple of party) variants.add(triple.join(','));
    const manual = v%2 === 0, templates = Array.from({length:manual ? 1+v%3 : 1},anyTemplate);
    const cap = 100 + 5*pick(20), gear = hands[v%hands.length];
    await run({gear, profile:profiles[floor(v/5)%profiles.length],
      levels:v%7 || gear.weapon?.requiredLevel > 25 ? veteran : [25,25,25], party, templates, manual, limit:25,
      ...(v%4 === 1 && {hp:1+pick(100)}), ...(v%4 === 2 && {stamina:pick(cap)%60, mana:pick(50)}),
      stock:Array.from({length:14},() => pick(3)), later:v%3, strategy:[[],['auto'],['manual','auto']][v%3],
      next:() => [pick(templates.length),...(pick(2) ? [pick(6)] : [])]});
  }
}
assert.equal(variants.size,107*11*3);

// 4. World events. They change health and damage after the prefix and before the role.
let forgotten = null;
for (const [mob,group] of groups.entries()) for (let n=0; n<6; n++) {
  const [own,wide] = events(mob), peers = groups.flatMap((g,i) => g === group ? [i] : []);
  const marks = n%3 === 2 ? [] : [one(own)], second = one(own);
  if (n%3 === 1 && kindOf(second) !== kindOf(marks[0])) marks.push(second);
  if (n%3 === 2 || pick(2)) marks.push(one(wide));
  const manual = n%2 === 0, args = {gear:hands[(mob+n)%hands.length], profile:profiles[(mob+3*n)%profiles.length], manual,
    party:[[mob,pick(11),floor(n/2)],...Array.from({length:pick(4)},() => [one(peers),pick(3) ? 0 : pick(11),pick(3)])],
    templates:n%4 ? [anyTemplate()] : [[]], stock:full, limit:12, events:marks};
  const r = await run(args), {mobHpMultiplier:health, mobDamageMultiplier:damage} = r.modifiers;
  bump('underEvents');
  if (marks.length > 2) bump('threeEvents');
  bump(health > 1 ? 'eventHealthier' : health < 1 ? 'eventFrailer' : 'eventSameHealth');
  bump(damage > 1 ? 'eventHarder' : damage < 1 ? 'eventSofter' : 'eventSameDamage');
  if (health === 1 && damage === 1) bump('eventForOthers');
  if (!forgotten && damage > 1) {
    const {reply} = await play({...base, ...args, events:[], seed:Number(r.request.split('\t')[41])});
    if (reply !== r.reply) forgotten = {row:requests.lastIndexOf(r.request), reply};
  }
}
assert.ok(forgotten);

// 5. Potions: sickness, empty stacks, full pools, every substitute and cleansing.
const spider = groups.flatMap((g,i) => g === groups[code('Venomous Spider')] ? [i] : []);
for (let n=0; n<240; n++) {
  const drink = potions[n%6], other = n%5 ? pick(50) : one(potions);
  await run({gear:hands[n%hands.length], profile:one([tank,strong,mixed]), manual:n%3 > 0, limit:20,
    ...(n%4 && {hp:60}), stamina:pick(200), mana:pick(150), stock:n%7 ? Array.from({length:14},() => pick(4)) : Array(14).fill(0),
    party:[[one(spider),0,1+n%2],[one(spider),8,n%3]],
    templates:[[above(1,1,drink,other),above(0,pick(100),other,drink),effect(4,'Venom-Touched',id('use_cleanse_potion'),drink)]]});
}

// 6. No template plays Light Attack. The probe also asks the older room kernel.
for (let n=0; n<90; n++) {
  await run({gear:hands[n%hands.length], profile:profiles[n%profiles.length], manual:n%3 === 0, limit:30,
    party:room(clans[n%clans.length],1+n%5)});
  bump('withoutTemplate');
}

// 7. Both round limits and the exact pools of a long fight.
const long = {profile:tank, gear:wolf, levels:[100,100,100], party:[[code('Forest Rat'),0,0]], templates:[always(defend)]};
await run({...long, manual:false});
await run({...long, limit:140});

// 8. The last enemy and the player fall in the same round. Only an effect tick can do that.
for (const manual of [true,false]) {
  let found = 0;
  for (let n=0; n<4000 && found<6; n++) {
    const args = {...base, gear:one([bare,sword,bow,staff]), profile:plain, hp:4+pick(60), manual, templates:[always(one([0,1,2]))],
      party:[[one(spider),0,1]], levels:[25,25,25], seed:Math.imul(n+7,0x9e3779b1) >>> 0};
    const r = await play(args);
    const {allPlayersDead, roomCleared} = r.seen.at(-1).result;
    if (!allPlayersDead || !roomCleared) continue;
    found++;
    await run(args);
  }
  assert.ok(found,'No simultaneous end for '+(manual ? 'manual' : 'automatic'));
}

// 9. Decay between the first and the last round, a thinner bag and chest rooms.
for (let n=0; n<120; n++) {
  const size = 1+n%5, spent = 4*pick(size+2);
  await run({gear:wolf, profile:strong, party:room(clans[n%clans.length],size), later:n%4, end:spent,
    strategy:[[],['manual'],['auto','auto'],['auto','manual','auto']][n%4], templates:[always(one([1,2]),0)],
    manual:n%6 > 0, hours:n%6 ? 0 : 4*pick(size)});
}
{
  // The bag may lose potions during the fight. Only what is left is taken.
  const drink = id('use_hp_potion'), stock = Array(14).fill(0);
  stock[0] = 3;
  for (const left of [0,1,2,3,9]) {
    const r = await play({...base, gear:bare, profile:tank, hp:40, stock, party:[[code('Forest Rat'),0,1]], seed:5,
      templates:[[[drink,0,0,0,50,'-']]], before:(db,n) => { if (n === 1) db.bag[0].quantity = left; }});
    assert.ok(r.outcome && r.consumed[0] > 1);
    assert.equal(r.bag[0].quantity,Math.max(0,left - r.consumed[0]));
  }
}
for (const manual of [true,false]) {
  // Missing turns are noticed only now. The fight is gone, nothing was paid.
  const r = await play({...base, gear:wolf, profile:strong, manual, stock:full, turns:149, seed:9,
    party:room(clans[0],3), templates:[always(2,1)]});
  assert.deepEqual([r.error,r.session,r.turns,r.log],['INSUFFICIENT_TURNS',0,149,null]);
  assert.deepEqual([r.asked.pools,r.asked.hits,r.asked.chest,r.asked.quests],[undefined,undefined,undefined,[]]);
  assert.deepEqual(r.site.mobs.mobs,r.first);
  assert.deepEqual(r.bag.map(row => row.quantity),full);
}
{
  // Defeat reads the maximum health of its own moment by hand, of the start otherwise.
  const args = {...base, profile:plain, hp:3, party:room(clans[8],3), seed:3};
  const by = async manual => (await play({...args, manual, before:db => { db.endCap = 77; }}));
  const [hand,auto] = [await by(true),await by(false)];
  assert.deepEqual([hand.outcome,auto.outcome],[2,2]);
  assert.deepEqual([hand.asked.flee.maxHp,auto.asked.flee.maxHp],[77,auto.start.cap]);
  assert.deepEqual([hand.asked.flee.mobLevel,hand.asked.flee.evasionLevel],[1,0]);
}

// 10. Every combination of refusals, the lock, the lifetime, names and the stream.
for (let n=0; n<32; n++) {
  const [recovering,heavy,dead,away,gone] = [16,8,4,2,1].map(bit => Boolean(n & bit));
  const party = [[0,0,0],[0,0,1]];
  const got = await start({...base, party, recovering, heavy, away, ...(dead && {hp:0})},gone ? 8 : 4);
  requests.push(['A',Number(recovering),Number(heavy),dead ? 0 : 10,Number(!away),gone ? 0 : 1].join('\t'));
  answers.push(got === 'OK' ? 'OK' : 'ERR\t'+got);
  assert.equal(await start({...base, party, recovering, heavy, away, unknown:true}),'NOT_FOUND');
}
// The original asks about recovery only when a room starts. That the next round has to wait is our own rule.
{
  const two = {...base, party:[[0,0,0],[0,0,1]], seed:5, limit:2};
  const [well,down] = [await play(two),await play({...two, before:(db,n) => { db.recovering = n > 0; }})];
  assert.deepEqual([down.seen.length,down.error,down.reply],[2,null,well.reply]);
}
for (const marked of [false,true]) for (const gone of [false,true]) for (const away of [false,true]) {
  const {refused, mark} = await lock({...base, party:[[0,0,0]]},{marked,gone,away});
  assert.equal(mark,refused);
  ask(['L',START,START+HOUR,Number(marked && !gone),7,away ? 8 : 7],[0,Number(refused)]);
}
for (const [age,gone] of [[0,0],[84*HOUR,0],[84*HOUR+1,1],[999*HOUR,1]]) ask(['L',START,START+age,0,1,1],[gone,0]);
ask(['L',START+5,START,0,1,1],[0,0]);
for (const [key,label] of moves) {
  const [name,mini,magic] = key.split('\t');
  assert.ok(Object.hasOwn(kinds,name),name);
  ask(['N',kinds[name],mini,magic],[label]);
}
for (const seed of [0,1,42,0x7fffffff,0xffffffff]) {
  let cursor = seed;
  for (let i=0; i<65536; i++) cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
  ask(['R',seed],[cursor]);
}
assert.equal(Math.random,random);

// Native refusals outside the reach of the original services.
const [valid] = requests, fields = valid.split('\t');
const refused = [];
for (const [at,value] of [[1,0],[7,0],[10,16],[24,0],[24,9999],[25,9999],[26,9999],[42,2]]) {
  refused.push(fields.with(at,value).join('\t'));
}
refused.push(valid+'\t0','F','X',fields.slice(0,-1).join('\t'));

for (const name of ['cleared','defeated','bothFell','unfinished','automaticLimit','automaticWinWithoutHealth',
  'automaticPartialDefeat','manualPartialDefeat','manualBeyondHundred','mixedDamage','templateSwitch','rooted',
  'exhausted_stamina','exhausted_mana','exhausted_stamina_and_mana','potionRefused','potionReplaced','potionSick',
  'replacedBy_offensive','replacedBy_defensive','replacedBy_supportive','cleansed','targetChosen','targetDead',
  'targetUnknown','sweep','critical','jumpHit','jumpMiss','longJump','lastingAfterMiss','overkill','blocked','dodged',
  'struck','knockedOut','actedAfterKnockout','leech','finisher','announced','mobTick','mobTickLethal','playerTick',
  'playerTickLethal','stackedOnPlayer','stackedOnEnemy','fractionalStamina','fractionalMana','healed',
  'chest','nothingLeftToWin','decayedDuringFight',
  'threeEvents','eventHealthier','eventFrailer','eventHarder','eventSofter','eventForOthers',
  ...[1,2,3,4,5,6,7,8].flatMap(k => ['condition'+k+'met','condition'+k+'unmet'])]) {
  assert.ok(counts[name] > 0,'Missing coverage for '+name);
}
assert.ok(drunk.every(n => n > 0),'Missing potion '+drunk);
assert.equal(new Set([...moves.keys()].map(k => k.split('\t')[0])).size,27);

// The place of a word in a reply, for the message of a failed comparison.
function where(expected, at, request) {
  if (!request.startsWith('F')) return 'field '+at;
  const head = ['status','outcome','rounds','cap','max stamina','max mana','melee damage','ranged damage','magic damage',
    'melee cost','ranged cost','magic cost',...names,'player hits','enemy hits'];
  if (at < head.length) return head[at];
  const size = Number(request.split('\t')[43]);
  let i = head.length + 3*size;
  if (at < i) return 'line-up';
  for (let round=1; i<expected.length; round++) {
    const row = ['intended','action','reason','potion','healed','hp','stamina','mana','seed'];
    if (at < i+row.length) return 'round '+round+' '+row[at-i];
    i += row.length;
    for (const [name,width] of [['strike',6],['reply',6],['tick',4],['effect',4]]) {
      const n = Number(expected[i]);
      if (at <= i+n*width) return 'round '+round+' '+name+' '+(at === i ? 'count' : 1+floor((at-i-1)/width)+' word '+(at-i-1)%width);
      i += 1+n*width;
    }
    if (at < i+size) return 'round '+round+' enemy '+(at-i+1);
    i += size;
  }
  return 'end';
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
    const rounds = requests[i].startsWith('F') ? 28 + 3*Number(requests[i].split('\t')[43]) : 0;
    let j = wanted.findIndex((w,at) => at >= rounds && w !== actual[at]);
    if (j < 0 || actual[0] !== 'OK') j = wanted.findIndex((w,at) => w !== actual[at]);
    if (j < 0) j = wanted.length;
    throw Error(`row ${i+1} ${where(wanted,j,requests[i])}: expected ${wanted[j]}, got ${actual[j]}`
      + (actual[0] === 'ERR' ? ' ('+line+')' : '') + ' for ' + requests[i].slice(0,600));
  }
}
const input = [...requests,...refused].join('\n') + '\n', output = answers.join('\n') + '\n';
const replies = input => execFileSync(positionals[0],[],{input, encoding:'utf8', env:{}, timeout:300_000, maxBuffer:2**29});
const hash = text => createHash('sha256').update(text).digest('hex');
if (compared) compare(replies(input));

function compareDetails(output) {
  const lines = output.split('\n');
  assert.equal(lines.pop(),'');
  assert.equal(lines.length,detailAnswers.length);
  for (const [i,wanted] of detailAnswers.entries()) {
    if (wanted === lines[i]) continue;
    const expected = wanted.split('\t'), got = lines[i].split('\t');
    const j = expected.findIndex((field,k) => field !== got[k]);
    throw Error('room detail '+i+' field '+j+' expected '+expected[j]+' got '+got[j]+' for '+detailRequests[i]);
  }
}
const detailOutput = detailAnswers.join('\n') + '\n';
// The recorded result says nothing of these rows, so their number and digest are frozen here.
assert.deepEqual([detailAnswers.length,detailDigest.digest('hex')],
  [4963,'b033993dc6c9e8125b3d795d8d74b39ecdc9d9d5d4f2a35aadd0c288c84b5c1c']);
if (compared) compareDetails(replies(detailRequests.join('\n') + '\n'));
// The dose, the number of blows, the four numbers of the first blow and the last word of the first fight.
const detail = detailAnswers[0].split('\t'), others = detailOutput.slice(detailAnswers[0].length);
for (const at of [1,2,3,4,5,6,detail.length-1]) {
  assert.throws(() => compareDetails(detail.with(at,'999999').join('\t')+others),new RegExp('^Error: room detail 0 field '+at+' '));
}
assert.throws(() => compareDetails(others.slice(1)));

// The comparison itself must notice single wrong words.
const right = output + refused.map(() => 'ERR\trefused\n').join('');
compare(right);
let controls = 0;
const wrong = (text, pattern) => { assert.throws(() => compare(text),pattern); controls++; };
wrong(right.slice(0,-1),/missing final LF/);
wrong(right.slice(right.indexOf('\n')+1),/probe row count/);
const first = answers[0].split('\t'), rest = right.slice(answers[0].length);
for (const at of [1,2,6,9,12,26,28,31,32,33,34,35,36,37,38,39,first.length-1]) {
  wrong(first.with(at,'999').join('\t')+rest,/^Error: row 1 /);
}
wrong(output + refused.map(() => 'OK\n').join(''),/must be refused/);
// The same fight without its events.
wrong(right.split('\n').with(forgotten.row,forgotten.reply).join('\n'),new RegExp('^Error: row '+(forgotten.row+1)+' '));

console.log(JSON.stringify({revision, compared, requests:requests.length, refused:refused.length, controls,
  variants:variants.size, actions:executed.size, moves:moves.size, drunk, counts:Object.fromEntries(Object.entries(counts).sort()),
  input_sha256:hash(input), output_sha256:hash(output)}));
