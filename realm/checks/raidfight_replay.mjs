// Node 24. Run with [--game PATH] [--reference-only | path/to/probe].
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {isDeepStrictEqual, parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {NOBODY, reference} from './raidfight-reference.mjs';

const {values,positionals} = parseArgs({allowPositionals:true,options:{
  game:{type:'string'},'reference-only':{type:'boolean'},
}});
const compared = !values['reference-only'];
assert.equal(positionals.length,Number(compared),
  'usage: node realm/checks/raidfight_replay.mjs [--game PATH] (--reference-only | PROBE)');
const {kit,actions,themes,rows,patterns,deeds,origins,pack,play,read} = await reference(values.game);

let word = 20261224;
const pick = n => Math.floor((word = Math.imul(word,1664525)+1013904223 >>> 0)/2**32*n);
const one = xs => xs[pick(xs.length)];
const often = percent => pick(100) < percent;
const some = (most,make) => Array.from({length:pick(most+1)},make);

const [bare,old,sword,bow,staff,blade,longbow,lich,broken] = [await kit([]),await kit([1,2,3,4]),await kit([41]),
  await kit([42]),await kit([43]),await kit([33,14,28,36,3,2,1]),await kit([30,24,28,36,3,2]),
  await kit([32,24,28,36,3,2]),await kit([43,24],[43])];
const kits = [bare,old,sword,bow,staff,blade,longbow,lich,broken];
// Five points at birth, 99 from levels and 56 from achievements.
const profiles = [[5,0,0,0,0,0],[104,0,0,0,0,0],[160,0,0,0,0,0],[5,0,0,0,0,155],[30,110,0,0,20,0],[30,0,110,0,20,0],
  [30,0,0,110,20,0],[25,30,25,30,20,30]];
const grades = [[1,1,1],[30,30,30],[85,93,97],[100,100,100]];
const able = gear => grades.filter(([melee,ranged,magic]) => !gear.weapon ||
  {melee,ranged,magic}[gear.weapon.requiredSkill] >= gear.weapon.requiredLevel);
const effects = [...new Set(origins.map(i => i < 50 ? actions[i].effect.name : null).filter(Boolean)),
  'Poisoned','Withered','Blight','Feared','Weakened','Elixir of Power','Resist Potion','Potion Sickness','Nothing'];
const debuffs = origins.filter(i => i < 50 && actions[i].effect.isDebuff);
const boons = origins.filter(i => i < 50 && !actions[i].effect.isDebuff);
const strengths = [6,14,21,24].map(i => 50+i);
const marks = origins.filter(i => i >= 50 && i < 100 && !strengths.includes(i));
const wounds = [1,8,16,22,26].map(i => 50+i);

const cases = [], expected = [], seen = {};
const count = (name,n = 1) => { seen[name] = (seen[name] ?? 0)+n; };
async function add(group,args) {
  const full = {kind:'ROUND',hazard:0,round:1,...args,seed:args.seed ?? pick(2**32)};
  const result = await play(full);
  cases.push(full);
  expected.push(result);
  count('group '+group);
  watch(full,result);
  return result;
}

const slot = action => [action,0,0,0,50,'-'];
const when = (yes,no) => [no,5,0,0,yes,'Nothing'];
const hero = (gear = blade,extra = {}) => ({gear,profile:profiles[7],levels:grades[3],...extra});
const potions = [6,7,8,9,10,11];
const full = Array(14).fill(2);

// What the comparison reached, read from the original's own logs.
function watch({theme,hazard,foes,members,kind},{logs,foes:left,members:after}) {
  count('kind '+kind);
  if (hazard) count('hazard');
  if (members.some(m => m.might > 0)) count('guild damage');
  if (members.some(m => m.guard > 0)) count('guild defence');
  if (members.some(m => m.hp === 0)) count('fallen before');
  count('party '+(members.length > 8 ? members.length === 64 ? 64 : 'large' : members.length));
  for (const {phases:p,telegraphs} of logs) {
    for (const e of p.playerAttacks) {
      if (e.entryType === 'exhausted') count('exhausted '+e.reason);
      else {
        count('attack '+e.actionId);
        count(e.hit ? e.crit ? 'critical' : 'hit' : 'miss');
        if (!e.hit && actions.find(a => a.id === e.actionId).effect?.alwaysApplies) count('effect despite a miss');
      }
    }
    for (const e of p.defences) count('stance '+e.actionId);
    for (const e of p.healing) count('help '+e.actionLabel.replace(/ \(cleanse.*/,' used'));
    if (p.healing.some(e => e.actionLabel.includes('cleanse') && e.actionLabel.includes(', '))) count('two kinds cured');
    for (const m of p.mobActions) {
      count('enemy '+m.actionId);
      if (m.targetMode === 'aoe' && m.targets.length > 1) count('several struck');
      for (const t of m.targets) count(t.blocked ? 'blocked' : t.dodged ? 'dodged' : t.knockedOut ? 'felled' : 'struck');
      if (!m.targets.length && p.outcome.wipe) count('nobody left to strike');
    }
    for (const e of p.effectTicks) {
      count('tick '+e.targetType+' '+e.damageType);
      if (e.hpAfter === 0) count('tick kills '+e.targetType);
    }
    for (const w of telegraphs) count('warning '+w.actionId);
    if (p.outcome.roomCleared) count(p.outcome.wipe ? 'both sides down' : 'cleared');
    else if (p.outcome.wipe) count('wipe');
  }
  const before = new Set(foes.map(f => f.id)), summoned = left.filter(f => !before.has(f.id)).length;
  if (kind === 'ROUND') {
    if (logs[0].phases.mobActions.some(m => m.actionId === 'boss_summon_adds')) count('summoned '+summoned);
    for (const f of foes) {
      const now = left.find(x => x.id === f.id);
      if (f.id % 8 === 7 && now && now.phase !== (f.phase ?? 1)) count(`phase ${f.phase ?? 1} to ${now.phase}`);
    }
    members.forEach((m,i) => {
      if (after[i].healed < 0) count('health falls to the maximum');
      if (after[i].threat < 0) count('negative threat');
      if (m.taunt === 1) count('taunt ends');
      if ((m.effects ?? []).length > after[i].effects.length) count('fewer effects');
    });
  } else {
    count('rounds of rooms at once',logs.length);
    if (logs.length === 100) count('room without an end');
  }
}

// Every action with every kind of weapon against a room of the final boss and two adds.
for (let action = 0; action < 50; action++) for (const gear of [bare,blade,longbow,lich]) for (const theme of [0,1,2,3]) {
  const members = [hero(gear,{rotation:[slot(action)],stock:full,hp:90,target:one([7,69,NOBODY]),ally:1}),
    hero(sword,{hp:40,rotation:[slot(1)],levels:grades[0]}),hero(gear,{rotation:[slot(action)],stamina:pick(30),mana:pick(30)})];
  await add('actions',{theme,round:3+pick(8),foes:[{id:7,hp:200+pick(900)},{id:69,hp:1+pick(60)},{id:78,hp:1+pick(40)}],members});
}
// Every potion with every alternative, whether it is there, missing, too early or without a use.
for (const potion of potions) for (let other = 0; other < 50; other++) for (const way of [0,1,2,3]) {
  const effects = [[103,2,0]].slice(way === 2 ? 0 : 1);
  if (way !== 3) effects.push([59,2,0],[51,3,5],[58,9,5],[58,9,5]);
  const members = [hero(one(kits.slice(2)),{rotation:[when(potion,other)],stock:way === 1 ? Array(14).fill(0) : full,
    hp:60,stamina:20+pick(90),mana:10+pick(90),effects,ally:1}),hero(sword,{hp:50})];
  await add('potions',{theme:pick(4),round:1+pick(6),foes:[{id:2},{id:11,hp:30}],members});
}
// Each kind of stock on its own and the strongest of all.
for (let potion = 0; potion < 14; potion++) for (const action of potions) {
  const stock = Array.from({length:14},(_,i) => Number(i === potion));
  await add('stock',{theme:0,foes:[{id:0}],members:[hero(bow,{rotation:[when(action,1)],stock,hp:20,stamina:3,mana:3,effects:[[59,2,0]]})]});
}
// Every step of every pattern against every stance.
for (let theme = 0; theme < 4; theme++) for (let line = 0; line < 10; line++) for (let round = 1; round <= 6; round++) {
  for (const stance of [1,3,4,5,42,47]) for (const effects of [[],[[60,2,0],[75,2,0],[59,3,0],[71,3,0]]]) {
    const code = Math.min(line,7), phase = Math.max(1,line-6);
    const hp = phase === 1 ? undefined : Math.floor(rows(themes[theme])[7].hp*[0.45,0.2][phase-2]);
    const members = [hero(blade,{rotation:[slot(stance)],effects,threat:pick(200)}),hero(lich,{rotation:[slot(stance)],effects,threat:pick(200)}),
      hero(old,{levels:grades[1],rotation:[slot(1)],hp:30})];
    await add('patterns',{theme,round,foes:[{id:code,hp,phase,effects:often(30) ? [[50+one([6,14]),2,0],[35,2,0]] : []}],members});
  }
}
// The boss around the health where its pattern changes.
for (let theme = 0; theme < 4; theme++) for (const phase of [1,2,3]) for (const part of [2,4]) for (const by of [-2,-1,0,1,2,30]) {
  const hp = Math.floor(rows(themes[theme])[7].hp/part)+by;
  for (const action of [3,0]) await add('phases',{theme,round:1+pick(6),foes:[{id:7,hp,phase}],members:[hero(sword,{rotation:[slot(action)]})]});
}
// Summons beside zero to eight others, one of them about to fall.
for (let theme = 0; theme < 4; theme++) for (let there = 0; there <= 8; there++) for (const action of [3,14]) {
  const summoned = Array.from({length:there},(_,i) => ({id:((1+(i >> 1))*8+(i & 1))*8+5+(i & 1),hp:i ? undefined : 1}));
  await add('summons',{theme,round:5,foes:[{id:4},...summoned],members:[hero(blade,{rotation:[slot(action)]}),hero(blade,{rotation:[slot(action)]})]});
}

function opponents(theme,round) {
  const cap = code => rows(themes[theme])[code].hp;
  const kind = pick(4), foes = [];
  const put = code => foes.push({id:foes.length*8+code,code});
  if (kind === 0) do put(pick(2)); while (foes.length < 5 && often(65));
  if (kind === 1) do put(2+pick(2)); while (foes.length < 3 && often(50));
  if (kind === 2) { put(4); for (let i = pick(4); i > 0; i--) put(5+pick(2)); }
  if (kind === 3) put(7);
  if (kind >= 2) for (let r = Math.max(1,round-6); r < round && foes.length < 9; r++) if (often(40)) {
    const first = 5+pick(2);
    foes.push({id:(r*8)*8+first,code:first},{id:(r*8+1)*8+11-first,code:11-first});
  }
  return foes.map(({id,code}) => ({id,phase:code === 7 ? 1+pick(3) : 1,
    hp:one([cap(code),1+pick(cap(code)),1+pick(40),Math.floor(cap(code)/one([2,4]))]),
    effects:often(45) ? some(4,() => {
      const origin = often(75) ? one(debuffs) : one(strengths), e = origin < 50 ? actions[origin].effect : {};
      return [origin,1+pick(4),e.damagePerRound || e.damagePerRoundPercent ? 1+pick(30) : 0];
    }) : []}));
}
function rotation() {
  return some(4,() => {
    const action = () => often(30) ? one(potions) : pick(50);
    const kind = often(45) ? 0 : 1+pick(8);
    if (!kind) return slot(action());
    return [action(),kind,kind < 3 ? pick(3) : 0,kind < 3 ? pick(101) : 0,action(),kind >= 3 && kind <= 6 ? one(effects) : '-'];
  });
}
function company(size,foes,whole = false) {
  const members = Array.from({length:size},() => {
    const gear = one(kits), stamina = one([undefined,pick(40),pick(200),400]), mana = one([undefined,pick(40),pick(200),400]);
    return {gear,profile:one(profiles),levels:one(able(gear)),rotation:rotation(),stamina,mana,
      hp:one([undefined,undefined,1+pick(60),1+pick(400),1037,often(40) ? 0 : 5]),turn:1+pick(60),
      might:one([0,0,0.05,0.1,0.05+0.1]),guard:one([0,0,0.05,0.1,0.05+0.1]),
      threat:whole ? 0 : one([0,0,pick(4000)/2,pick(400)/2-150]),taunt:whole ? 0 : one([0,0,0,0,1,2]),
      target:one([NOBODY,one(foes).id,one(foes).id,9999]),ally:one([NOBODY,pick(size),pick(size)]),
      stock:Array.from({length:14},() => one([0,0,1,3])),effects:whole || often(50) ? [] : some(5,() => {
        const origin = one([one(marks),one(marks),one(marks),one(wounds),one(boons),100,101,102,103]);
        return [origin,1+pick(4),wounds.includes(origin) ? 5 : 0];
      })};
  });
  if (members.every(m => m.hp === 0)) members[0].hp = 100;
  return members;
}
for (let i = 0; i < 6000; i++) {
  const theme = pick(4), round = 1+pick(30), foes = opponents(theme,round);
  await add('mixed rounds',{theme,round,hazard:Number(often(20)),foes,members:company(i % 200 ? 1+pick(7) : one([12,33,64]),foes)});
}
// Whole rooms, at once and round by round. Each round starts from the state that the original left.
const fresh = [[0,1,0],[0,0,1,1],[2,3],[3,2,3],[4,5],[4,6,5,5],[7]];
for (let i = 0; i < 420; i++) {
  const foes = fresh[i % 7].map((code,place) => ({id:place*8+code}));
  await add('rooms at once',{kind:'ROOM',theme:pick(4),hazard:Number(often(25)),foes,
    members:company(i % 60 ? 1+pick(9) : 64,foes,true)});
}
// Nobody can win or lose here.
await add('rooms at once',{kind:'ROOM',theme:0,foes:[{id:6}],members:[hero(blade,{profile:profiles[2],rotation:[slot(5)]})]});
for (let i = 0; i < 84; i++) {
  const theme = i % 4, hazard = Number(i % 7 === 1);
  let foes = fresh[i % 7].map((code,place) => ({id:place*8+code})), members = company(3+pick(5),foes,true);
  for (let round = 1; round <= 60; round++) {
    const next = await add('chained rounds',{theme,hazard,round,foes,members});
    if (!next.foes.length || next.members.every(m => m.hp === 0)) break;
    foes = next.foes.map(f => ({...f,effects:f.effects.map(pack)}));
    members = members.map((m,j) => {
      const {hp,stamina,mana,threat,turn,stock,effects} = next.members[j];
      return {...m,hp,stamina,mana,threat,turn,stock,effects:effects.map(pack),taunt:0,
        target:hp ? one([m.target,one(foes).id]) : NOBODY};
    });
    if (round === 60) count('chain cut');
  }
}

const reached = name => assert.ok(seen[name] > 0,'never reached: '+name);
for (const a of actions) {
  if (a.category === 'offensive') reached('attack '+a.id);
  if (a.category === 'defensive') reached('stance '+a.id);
}
for (const name of [...deeds,'pinned']) reached('enemy '+name);
for (const theme of themes) for (const step of patterns(theme).flat()) if (step.isTelegraphed) reached('warning '+step.actionId);
for (const name of ['exhausted stamina','exhausted mana','exhausted stamina_and_mana','critical','miss','effect despite a miss',
  'two kinds cured','several struck','blocked','dodged','felled','nobody left to strike','tick mob physical','tick mob magic',
  'tick player physical','tick player magic','tick kills mob','tick kills player','both sides down','cleared','wipe',
  'summoned 0','summoned 1','summoned 2','phase 1 to 2','phase 1 to 3','phase 2 to 3','phase 3 to 2','party 1','party 64',
  'health falls to the maximum','negative threat','taunt ends','fewer effects','guild damage','guild defence','hazard',
  'fallen before','room without an end']) reached(name);

const summary = {revision,compared,cases:cases.length,rounds:expected.reduce((n,e) => n+e.rounds,0),
  members:cases.reduce((n,c) => n+c.members.length,0),lines:expected.reduce((n,e) => n+e.logs.reduce((m,l) =>
    m+Object.values(l.phases).reduce((k,p) => k+(p.length ?? 1),0)+l.telegraphs.length,0),0),
  seen:Object.fromEntries(Object.entries(seen).sort(([a],[b]) => a < b ? -1 : 1)),
  supplied:'Draws, what a member brings into a room with guild bonuses, potions and Evasion as 1 for stamina, the loop of a '+
    'room fought at once, and what the database keeps of pools and taunts after a round.'};
if (compared) {
  const input = expected.map(e => e.request).join('\n')+'\n';
  const run = spawnSync(positionals[0],{input,encoding:'utf8',maxBuffer:2**30});
  assert.equal(run.status,0,run.stderr);
  const replies = run.stdout.trimEnd().split('\n');
  assert.equal(replies.length,cases.length);
  const wanted = ({request,...result}) => result;
  replies.forEach((reply,i) => {
    const found = read(reply,cases[i]);
    if (!isDeepStrictEqual(found,wanted(expected[i]))) {
      assert.deepEqual(found,wanted(expected[i]),`case ${i}\n${expected[i].request}\n${reply}`);
    }
  });
  // One changed word anywhere in a reply must show.
  const changed = [0,900,1500,3000,cases.length-1].flatMap(i => {
    const words = replies[i].split('\t');
    return words.slice(1).map((w,at) => [i,words.toSpliced(at+1,1,String(BigInt(w)+1n)).join('\t')]);
  });
  for (const [i,reply] of changed) {
    let found;
    try { found = read(reply,cases[i]); } catch { continue; }
    assert.notDeepEqual(found,wanted(expected[i]),`case ${i}\n${reply}`);
  }
  summary.changed_words = changed.length;
  summary.requests_sha256 = createHash('sha256').update(input).digest('hex');
}
console.log(JSON.stringify(summary));
