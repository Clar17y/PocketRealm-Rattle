// Node 24. Reads one JSON order per line and prints one JSON answer per line.
// The pinned expedition services play whole campaigns on tables in memory,
// with the pinned round resolver and the original's own preparation of every
// player. The clock stands still during an order, and each draw is the next
// word of the native game's stream. The order "agree" reads the native game's
// own files and holds every field against the tables.
import assert from 'node:assert/strict';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';
import {errors, pinned, shared, stub} from '../../inventory/pinned.mjs';
import {database, fixture, next} from './raid-reference.mjs';
import {NOBODY, original, poolBits, reference} from './raidfight-reference.mjs';
import {services} from './styles-gear.mjs';

const {kit,actions,themes,rows:enemies,read,effect,slot,phases,drinks,src} = await reference();
const f = await fixture();
const {state:one} = await import(services);
const {rows,state} = f;
const STATES = ['','recruiting','in_progress','completed','failed'];
const KINDS = ['trash','elite','mini_boss','event','final_boss'];
const SKILLS = ['melee','ranged','magic'];
const STATS = ['vitality','strength','dexterity','intelligence','luck','evasion'];

const id = actor => `@${actor}@`;
const actorOf = id => Number(id.slice(1,-1));
const keyed = (names,values) => Object.fromEntries(names.map((name,i) => [name,values[i]]));
const plain = value => JSON.parse(JSON.stringify(value));
const time = date => date ? +date : 0;

// What a guild adds for a member at this moment and what a new member brings it,
// from the original's guild services on the same tables.
async function guildRules() {
  const game = fileURLToPath(new URL('../../game/',import.meta.url));
  const service = (name,hash) => [`apps/api/src/services/${name}.ts`,hash];
  const constants = new URL(shared[0],new URL('../../game/',import.meta.url)).href;
  const {urls,close} = pinned(game,{
    guilds:service('guildService','0cfdf0f9043573dc98032dc531e20e4c9e16d25e5494c1aa463d86e51d622b1b'),
    upgrades:service('guildUpgradeService','4b1e7ab48ee68244288f69f062668c42011048c872a0c91a6629128594501e8f'),
  },{
    '@pocketrealm/database':database,
    // guildService imports four names of types without saying so.
    '@pocketrealm/shared':stub(`export * from ${JSON.stringify(constants)};
      export const GuildData = 0, GuildMemberData = 0, GuildLogEntry = 0, GuildSearchResult = 0;`),
    '../middleware/errorHandler':errors,
    '../logger':stub('export const logger = {info() {}, warn(x) { throw Error(JSON.stringify(x)); }};'),
    './turnBankService':stub('export const spendPlayerTurnsTx = null;'),
    './achievementService':stub('export const checkAchievements = null, emitAchievementNotifications = null;'),
    './cacheService':stub('export const cachedQuery = (key,load) => load(), invalidateCache = () => {};'),
    './guildService':'guilds', './guildUpgradeService':'upgrades',
  });
  const [{addGuildXp},{getPlayerGuildModifiers},{GUILD_CONSTANTS}] = await Promise.all(
    [urls.guilds,urls.upgrades,constants].map(url => import(url))).finally(close);
  return {modifiers:getPlayerGuildModifiers, async welcome(guild) {
    guild.xp = BigInt(guild.xp);
    await addGuildXp(guild.id,GUILD_CONSTANTS.XP_PER_MEMBER_JOIN);
    guild.xp = guild.seen = Number(guild.xp);
  }};
}
const {modifiers,welcome} = await guildRules();
const UPGRADES = ['xp_boost','gathering_yield','crafting_fortune','warriors_might','iron_skin'];
const guildId = number => `guild-${number}`;
const guildOf = id => Number(id.slice(6));

// The campaign, and what only the native game counts: decisions and their marks.
let people, word, now, revision, updated, history;
// The expedition of the order. Somebody who changed the guild can be on two.
let acting;
const person = id => people[actorOf(id)-1];

// The original's preparation reads its player from one place, so one at a time.
let line = Promise.resolve();
function alone(id,work) {
  const p = person(id), [melee,ranged,magic] = p.skills;
  return line = line.then(() => {
    const pool = (max,regenPerRound) => ({current:max,max,regenPerRound});
    Object.assign(one,{equipment:p.gear.equipment,weapon:p.gear.weapon,levels:keyed(SKILLS,p.skills),
      attributes:keyed(STATS,p.stats),template:p.rotation.map(slot),unlocked:[],
      rows:p.stock.flatMap((quantity,i) => quantity ? [{quantity,template:drinks[i]}] : []),
      pools:{stamina:pool(src.calculateMaxStamina({meleeLevel:melee,rangedLevel:ranged,evasionLevel:1,equipmentStaminaBonus:0}),
        src.calculateStaminaRegenPerRound(melee,ranged,1)),
      mana:pool(src.calculateMaxMana({magicLevel:magic,equipmentManaBonus:0}),src.calculateManaRegenPerRound(magic))}});
    return work();
  });
}

const brings = {
  equipment:id => person(id).gear.equipment,
  attributes:id => keyed(STATS,person(id).stats),
  skills:id => keyed(SKILLS,person(id).skills),
  async prepare(id,options) {
    const p = person(id), guildMods = await modifiers(id), {combatDamage,defenseBoost} = guildMods;
    // The native game keeps the same choice of equipment until the room ends.
    p.dressed[acting] = {stats:p.stats,levels:p.skills,mask:p.gear.mask,broken:p.broken.includes(p.gear.main) ? p.gear.main : 0,
      worn:p.gear.worn,bonus:[combatDamage,defenseBoost]};
    if (combatDamage || defenseBoost) counted.bonuses++;
    return alone(id,() => src.preparePlayerForCombat(id,{...options,preloaded:{...options.preloaded,guildMods}}));
  },
  fresh:(id,maxHp) => alone(id,() => src.fetchFreshTemplateData(id,maxHp)),
  modify:src.applyGuildCombatModifiers,
  async drink(id,used) {
    const {stock} = person(id), items = stock.map((quantity,i) => ({id:i,quantity,template:drinks[i]}));
    await src.deductConsumedPotions(id,used,{item:{
      findMany:({where}) => items.filter(r => r.template.id === where.templateId && r.quantity),
      update({where,data}) { items[where.id].quantity = data.quantity; },
      delete({where}) { items[where.id].quantity = 0; },
    }});
    items.forEach((r,i) => { stock[i] = r.quantity; });
  },
};
for (const name of ['calculateMaxHp','calculateMaxStamina','calculateMaxMana','buildPlayerCombatStats','initThreatTable',
  'resolveRaidRound']) f.impl[name] = src[name];

// Enemies by place and code, and later by the round that summoned them.
function number(theme,mobId,mobName) {
  const code = enemies(theme).findIndex(m => m.name === mobName);
  const [,round,place] = /^mob-(?:summon-(\d+)|\d+)-(\d+)$/.exec(mobId);
  assert.ok(code >= 0,mobName);
  return (Number(round ?? 0)*8+Number(place))*8+code;
}

// The original looks for the name of every action in what the first fighter
// knows, and falls back to its key. The native game always has the name.
const spelled = new Map(actions.map(a => [a.id.replaceAll('_',' '),a.name]));

// A round's log with places instead of players and rooms.
function localised(value,theme,party) {
  if (Array.isArray(value)) return value.map(v => localised(v,theme,party));
  if (value === null || typeof value !== 'object') return value;
  const next = Object.fromEntries(Object.entries(value).map(([k,v]) => [k,localised(v,theme,party)]));
  const player = (key,name) => {
    const place = party.indexOf(next[key]);
    assert.ok(place >= 0,key);
    Object.assign(next,{[key]:String(place),[name]:`P${place}`});
  };
  const mob = (key,name) => { next[key] = original(number(theme,next[key],next[name])); };
  for (const key of ['actionLabel','intendedActionLabel','fallbackActionLabel']) if (spelled.has(next[key])) {
    next[key] = spelled.get(next[key]);
    counted.keys++;
  }
  if (next.playerId) player('playerId','username');
  if (next.targetPlayerId) player('targetPlayerId','targetUsername');
  if (next.mobId) mob('mobId','mobName');
  if (next.targetMobId) mob('targetMobId','targetMobName');
  if (next.targetType) (next.targetType === 'mob' ? mob : player)('targetId','targetName');
  return next;
}

const themeOf = e => themes.find(t => t.id === e.themeId);
const partyOf = e => rows.guildExpeditionMember.filter(m => m.expeditionId === e.id);
const lock = (id,tier) => time(rows.expeditionCooldown.find(c => c.playerId === id && c.tier === tier)?.expiresAt);
const bank = id => rows.turnBank.find(b => b.playerId === id);
const tokens = id => rows.player.find(p => p.id === id).expeditionTokens;
// Everything an expedition can change about a character.
const turns = id => { const b = bank(id); return [b.currentTurns,b.regenProgress,+b.lastRegenAt]; };
const fate = id => JSON.stringify([turns(id),tokens(id),[1,2,3].map(tier => lock(id,tier)),person(id).stock]);

const counted = {orders:0,refused:0,rounds:0,keys:0,agreed:0,lines:0,bonuses:0};
async function decide(work,always = false) {
  const parties = new Map(rows.guildExpedition.map(e => [e.id,partyOf(e).map(m => m.playerId)]));
  const fates = people.map((_,i) => fate(id(i+1)));
  const before = JSON.stringify([rows,state.redis.size],(_,v) => typeof v === 'bigint' ? String(v) : v);
  const said = f.calls.length;
  const answer = await f.at(now,work,word);
  counted.orders++;
  const changed = before !== JSON.stringify([rows,state.redis.size],(_,v) => typeof v === 'bigint' ? String(v) : v);
  if (answer.code !== 'OK') {
    assert.ok(!changed && answer.used === 0,'a refusal changes nothing');
    counted.refused++;
    return {code:answer.code,status:answer.status};
  }
  word = answer.word;
  // The timer decides nothing while nobody is due. The same choice twice does.
  if (!changed && !always) return {code:'OK',changed};
  revision++;
  updated = now;
  for (const e of rows.guildExpedition) {
    if (!e.native) {
      let invited = 0n;
      for (const m of rows.guildMember) {
        if (m.guildId === e.guildId) invited |= 1n << BigInt(actorOf(m.playerId)-1);
      }
      e.native = {id:revision,invited:String(invited)};
    }
    // The last draws of a launch or a wipe are the new rooms.
    if (e.rooms !== e.wipeCount && e.status === 'recruiting') Object.assign(e,{rooms:e.wipeCount,after:word});
    const party = parties.get(e.id);
    const fresh = log => log.at ? log : (counted.rounds++,{...localised(log,themeOf(e),party),at:now});
    if (e.roundSummaries) e.roundSummaries = e.roundSummaries.map(fresh);
    if (e.expeditionAttemptLogs) e.expeditionAttemptLogs = e.expeditionAttemptLogs.map(a => ({...a,roundLogs:a.roundLogs.map(fresh)}));
    for (const m of partyOf(e)) for (const pool of ['currentStamina','currentMana']) m[pool] = Math.trunc(m[pool]);
  }
  // Whoever speaks for the guild: the first of the party who is still in it,
  // or else its first member.
  const logs = f.calls.slice(said).filter(([what]) => what === 'addGuildLog');
  for (const log of logs) history.push({guild:guildOf(log[1]),at:now,text:log[3]});
  const paid = rows.guild.filter(g => g.xp !== g.seen);
  const carriers = [...new Set([...logs.map(log => log[1]),...paid.map(g => g.id)])].map(guild => {
    const [e] = rows.guildExpedition.filter(e => e.guildId === guild).slice(-1);
    const seated = id => rows.guildMember.some(m => m.playerId === id && m.guildId === guild);
    return [...parties.get(e.id) ?? [e.launchedBy],...people.map((_,i) => id(i+1))].find(seated);
  });
  for (const g of rows.guild) g.seen = g.xp;
  people.forEach((p,i) => {
    const mine = id(i+1);
    if (fate(mine) === fates[i] && !carriers.includes(mine)) return;
    p.mark = revision;
    p.steps++;
  });
  return {code:'OK',changed,revision};
}

const call = (route,actor,params,body) => () => {
  acting = params.id;
  return f.call(route,id(actor),params,body);
};
const row = number => rows.guildExpedition.find(e => e.native.id === number)?.id ?? '00000000-0000-4000-8000-000000000000';

// Who is in which guild, and what each guild has. Its experience stays, but
// somebody may just have joined one.
async function seat({seats,guilds,joined}) {
  rows.guildMember.length = rows.guildUpgrade.length = 0;
  seats.forEach(({guild,role,active},i) => {
    if (guild) rows.guildMember.push({playerId:id(i+1),guildId:guildId(guild),role,lastActiveAt:new Date(active)});
  });
  guilds.forEach(({level,treasury,upgrades},i) => {
    Object.assign(rows.guild[i],{level,treasuryTurns:treasury});
    upgrades.forEach(([tier,until],kind) => {
      if (tier) rows.guildUpgrade.push({guildId:guildId(i+1),upgradeType:UPGRADES[kind],tier,expiresAt:new Date(until)});
    });
  });
  if (joined) await welcome(rows.guild[joined-1]);
  return {code:'OK'};
}

const orders = {
  async open(order) {
    f.reset();
    state.brings = brings;
    [word,revision,updated,history] = [order.seed,0,0,[]];
    people = [];
    for (const [i,p] of order.people.entries()) {
      const playerId = id(i+1);
      people.push({...p,gear:await kit(p.worn,p.broken),mark:0,steps:0,joined:0,dressed:{}});
      rows.player.push({id:playerId,username:`P${i}`,characterLevel:p.level,expeditionTokens:0,currentZoneId:'zone',isBot:false});
      rows.turnBank.push({playerId,currentTurns:p.turns[0],regenProgress:p.turns[1],lastRegenAt:new Date(p.turns[2])});
    }
    rows.zone.push({id:'zone',zoneType:'wild'});
    rows.guild.push(...order.guilds.map((_,i) => ({id:guildId(i+1),specialization:null,xp:0,seen:0})));
    return seat(order);
  },
  seat,
  // The database deletes the expeditions of a guild with it.
  disband({guild,...order}) {
    const gone = rows.guildExpedition.filter(e => e.guildId === guildId(guild)).map(e => e.id);
    for (const [name,key] of [['guildExpedition','id'],['guildExpeditionMember','expeditionId']]) {
      rows[name].splice(0,Infinity,...rows[name].filter(r => !gone.includes(r[key])));
    }
    assert.equal(rows.guild.pop().id,guildId(guild));
    if (gone.length) [revision,updated] = [revision+1,now];
    return seat(order);
  },
  launch:({actor,tier}) => decide(call('POST /launch',actor,{},{tier})),
  async join({actor,run}) {
    const answer = await decide(call('POST /:id/signup',actor,{id:row(run)}));
    if (answer.code === 'OK') people[actor-1].joined++;
    return answer;
  },
  start:({actor,run}) => decide(call('POST /:id/force-start',actor,{id:row(run)})),
  round:({actor,run}) => decide(call('POST /:id/force-round',actor,{id:row(run)})),
  sweep:({actor,run}) => decide(call('POST /:id/auto-resolve',actor,{id:row(run)})),
  abandon:({actor,run}) => decide(call('POST /:id/abandon',actor,{id:row(run)})),
  target({actor,run,choice}) {
    const e = rows.guildExpedition.find(e => e.native.id === run);
    const mob = e?.roomDefinitions[e.currentRoom].mobs.find(m => number(themeOf(e),m.id,m.name) === choice);
    return decide(call('PATCH /:id/target',actor,{id:row(run)},{targetMobId:choice === NOBODY ? null : mob?.id ?? 'nobody'}),true);
  },
  ally:({actor,run,choice}) => decide(call('PATCH /:id/heal-target',actor,{id:row(run)},{targetPlayerId:choice ? id(choice) : null,
    healTargetPlayerId:choice ? id(choice) : null}),true),
  // The background timer. One step for each expedition that is due, and the
  // one that has waited longest comes first.
  async tick() {
    const due = rows.guildExpedition.filter(e => time(e.nextRoundAt) && +e.nextRoundAt <= now).sort((a,b) => a.nextRoundAt-b.nextRoundAt);
    for (const e of due) {
      acting = e.id;
      const answer = await decide(() => f.services.rounds.resolveDueExpeditionStep(e.id,null));
      assert.ok(answer.changed);
    }
    return {code:'OK',steps:due.map(e => guildOf(e.guildId))};
  },
  // What somebody does between rounds, as it is after that.
  async change({actor,...now}) {
    const p = Object.assign(people[actor-1],now);
    p.gear = await kit(p.worn,p.broken);
    return {code:'OK'};
  },
  agree,
};

// The shared record, field by field as realm/app/src/raid_store.rt writes it.
function decode(bytes) {
  let at = 0, kit;
  const take = (size,get) => { const value = bytes[get](at); at += size; return value; };
  const byte = () => take(1,'readUInt8'), short = () => take(2,'readUInt16LE'), word = () => take(4,'readUInt32LE');
  const long = () => Number(take(8,'readBigUInt64LE')), signed = () => Number(take(8,'readBigInt64LE'));
  const real = () => take(8,'readDoubleLE'), text = size => bytes.toString('latin1',at,at += size);
  const small = () => {
    for (let value = 0, by = 1;; by *= 128) {
      const b = byte();
      value += (b & 127)*by;
      if (b < 128) return value;
    }
  };
  const list = (count,make) => Array.from({length:count},make);
  const effects = () => list(small(),() => [small(),small(),small()]);
  const entry = () => {
    const first = small(), fields = list(9,(_,i) => Math.floor(first/16) >> i & 1 ? small() : 0);
    assert.ok(first < 16 << 9,'nine fields');
    return {kind:first % 16,...keyed(['who','what','whom','amount','rolled','word','score','avoid','mark'],fields)};
  };
  const bouts = () => list(short(),() => ({at:long(),room:small(),round:small(),log:list(small(),entry)}));
  const mate = () => {
    const m = {actor:byte(),caps:list(3,small),pools:list(3,small),target:small(),ally:small(),turn:small(),signed:long(),
      threat:signed()/2,room:[long(),signed()],total:[long(),signed()],active:effects(),kit:null};
    const present = byte();
    if (present === 1) kit ??= at - 1;
    assert.ok(present === 0 || present === 1, 'invalid kit flag');
    if (present) m.kit = {stats:list(6,small),levels:list(3,small),mask:small(),broken:small(),worn:list(12,small),bonus:[real(),real()]};
    return m;
  };
  const run = () => ({id:word(),guild:word(),seed:word(),tier:byte(),theme:byte(),by:byte(),status:byte(),room:byte(),wipes:byte(),
    start:long(),next:long(),ended:long(),round:small(),foes:list(byte(),() => ({id:small(),hp:small(),phase:small(),active:effects()})),
    party:list(byte(),mate),bouts:bouts(),tries:list(byte(),() => {
      const [room,recalled,count] = [byte(),byte(),byte()];
      return {room,recalled,sides:list(count,() => [byte(),long(),signed()]),bouts:bouts()};
    })});
  const record = {magic:text(4),created:long(),names:list(byte(),() => text(byte())),pending:byte(),revision:word(),seed:word(),updated:long()};
  record.marks = record.names.map(word);
  record.runs = list(short(),run);
  if (record.magic === 'PRX2') {
    for (const r of record.runs) r.invited = String(take(8,'readBigUInt64LE'));
  }
  assert.equal(at,bytes.length,'the whole file');
  return {native:record,kit};
}

// The entries that the original wrote for these lines of a native log.
function told({at,room,round,log},theme) {
  const fields = log.flatMap(l => [l.kind,l.who,l.what,l.whom,l.amount,l.rolled,l.word,l.score,l.avoid,l.mark,
    poolBits(src.calculateHitChance('pve_expedition',l.score,l.avoid).hitChance)]);
  const {logs} = read(['OK',1,0,0,log.length,...fields].join('\t'),{theme,round,members:[]});
  counted.lines += log.length;
  return {...logs[0],roomIndex:room,at};
}

const shown = (theme,mobs) => mobs.map(m => ({id:number(theme,m.id,m.name),hp:m.hp,active:m.activeEffects,
  phase:m.phaseTemplates ? phases(theme).findIndex(p => JSON.stringify(p) === JSON.stringify(m.actionTemplate))+1 : 1}));
const zero = n => n === 0 ? 0 : n;

// The page of a guild shows these numbers and the last lines of its log.
function chronicle(guild,{treasury,xp,lines,whole}) {
  const g = rows.guild[guild-1], own = history.filter(h => h.guild === guild);
  assert.deepEqual([treasury,xp],[g.treasuryTurns,g.xp],`guild ${guild}`);
  const told = own.map(h => [h.text,new Date(h.at).toISOString().slice(0,16).replace('T',' ')]);
  assert.deepEqual(lines,whole ? told : told.slice(told.length-lines.length));
  counted.lines += lines.length;
}

function agree({record,created,names,characters,guilds}) {
  const {native,kit} = decode(Buffer.from(record,'base64'));
  const magic = rows.guildExpedition.length ? 'PRX2' : 'PRX1';
  assert.deepEqual([native.magic,native.created,native.names,native.pending],[magic,created,names,0]);
  assert.deepEqual([native.revision,native.updated,native.seed],[revision,updated,word]);
  assert.deepEqual(native.marks,people.map(p => p.mark));
  assert.equal(native.runs.length,rows.guildExpedition.length);
  for (const [i,e] of rows.guildExpedition.entries()) {
    const {id:key,seed,...found} = native.runs[i], theme = themeOf(e), index = themes.indexOf(theme);
    const open = STATES.indexOf(e.status) < 3, fighting = e.status === 'in_progress' && e.roundNumber > 0;
    const room = e.roomDefinitions[e.currentRoom], signed = partyOf(e);
    const lasting = list => list.map(effect);
    for (const m of [...found.foes,...found.party]) m.active = lasting(m.active);
    found.bouts = found.bouts.map(b => told(b,index));
    for (const t of found.tries) t.bouts = t.bouts.map(b => told(b,index));
    const wanted = {invited:e.native.invited,guild:guildOf(e.guildId),tier:e.tier,theme:index,by:actorOf(e.launchedBy),status:STATES.indexOf(e.status),room:e.currentRoom,
      wipes:e.wipeCount,start:time(e.startedAt),next:time(e.nextRoundAt),ended:time(e.completedAt),round:fighting ? e.roundNumber : 0,
      foes:fighting ? shown(theme,room.mobs.filter(m => m.hp > 0)) : [],
      party:open ? signed.map(m => {
        assert.equal(m.isKnockedOut,m.currentHp === 0);
        const target = room.mobs.find(x => x.id === m.targetMobId);
        return {actor:actorOf(m.playerId),caps:[m.maxHp,m.maxStamina,m.maxMana],pools:[m.currentHp,m.currentStamina,m.currentMana],
          target:m.targetMobId === null ? NOBODY : number(theme,target.id,target.name),
          ally:m.healTargetPlayerId ? actorOf(m.healTargetPlayerId) : 0,turn:m.templateRound,signed:time(m.signedUpAt),
          threat:zero(m.threatValue),room:[Number(m.roomDamage),Number(m.roomHealing)],
          total:[Number(m.totalDamage),Number(m.totalHealing)],active:m.activeEffects,kit:fighting ? person(m.playerId).dressed[e.id] : null};
      }) : [],
      bouts:open ? e.roundSummaries ?? [] : [],
      tries:(e.expeditionAttemptLogs ?? []).map(a => ({room:a.roomReached,recalled:Number(a.abandoned === true),
        sides:a.participants.map(p => [actorOf(p.playerId),p.totalDamage,p.totalHealing]),bouts:a.roundLogs}))};
    assert.deepEqual(found,plain(wanted));
    assert.equal(key,e.native.id);
    // The kept word draws the same rooms and ends where the original ended.
    let cursor = seed;
    const again = f.generate(e.tier-1,theme,() => (cursor = next(cursor))/2**32,new Map());
    const layout = all => all.map(r => [KINDS.indexOf(r.roomType),r.environmentalDotPercent ?? 0,
      r.mobs.filter(m => !m.id.startsWith('mob-summon')).map(m => m.name)]);
    assert.deepEqual([layout(again),cursor],[layout(e.roomDefinitions),e.after]);
  }
  characters.forEach((c,i) => {
    const p = people[i], playerId = id(i+1);
    assert.deepEqual(c,{log:[p.mark,p.steps,p.joined,tokens(playerId),...[1,2,3].map(tier => lock(playerId,tier))],stock:p.stock,
      turns:turns(playerId)},`character ${i+1}`);
  });
  guilds.forEach((g,i) => chronicle(i+1,g));
  counted.agreed++;
  return {code:'OK',kit};
}

// What the original says about the last expedition of a guild, for a driver
// that has no game.
function view({id:guild,treasuryTurns:treasury,xp}) {
  const e = rows.guildExpedition.findLast(e => e.guildId === guild);
  if (!e) return {id:0,status:0,party:[],treasury,xp};
  return {id:e.native.id,status:STATES.indexOf(e.status),room:e.currentRoom,rooms:e.totalRooms,round:e.roundNumber,wipes:e.wipeCount,
    next:time(e.nextRoundAt),ended:time(e.completedAt),kind:KINDS.indexOf(e.roomDefinitions[e.currentRoom].roomType),
    foes:e.roomDefinitions[e.currentRoom].mobs.filter(m => m.hp > 0).map(m => number(themeOf(e),m.id,m.name)),
    party:partyOf(e).map(m => [actorOf(m.playerId),m.currentHp]),treasury,xp};
}

for await (const text of createInterface({input:process.stdin})) {
  const {order,...what} = JSON.parse(text);
  now = what.now ?? now;
  let answer;
  try {
    answer = await orders[order](what);
  } catch (e) {
    // Whatever stops the comparison means that the files are different.
    if (order !== 'agree') throw e;
    answer = {code:'DIFFERENT',message:`${e.name} ${e.message}`.slice(0,3000)};
  }
  process.stdout.write(JSON.stringify({...answer,views:rows.guild.map(view),counted})+'\n');
}
