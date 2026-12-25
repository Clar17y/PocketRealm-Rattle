// Node 24. node realm/checks/chat_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, source_sha256, SYSTEM} from './chat-reference.mjs';

const first = 946684800000, DAYS = 172800000;
const [W,Z,G,C] = [0,1,2,3];
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n') + '\n');
const hex = text => Buffer.from(text,'utf8').toString('hex');
const optional = text => text == null ? '-' : hex(text);
const RARITIES = ['common','uncommon','rare','epic','legendary'];

// Synthetic texts only. Every one is well formed, so that it can be a
// request. What the services return may hold half a surrogate pair, which
// the hexadecimal form turns into U+FFFD as a database would.
function raws() {
  const list = ['',' ','hello','  hello  ','a  b','\u200b a \u200b','\u180ea\u180e','\u0085a\u0085',
    '\t\n\v\f\r x \u00a0\u1680\u2000\u2005\u200a\u2028\u2029\u202f\u205f\u3000\ufeff',
    'x\ty\nz\rw','\ufeff\ufeff','\u00a0','📬','  📬 界 é  ',
    'a'.repeat(200),'a'.repeat(201),' ' + 'a'.repeat(200) + ' ','\u0001' + 'a'.repeat(200),
    '📬'.repeat(100),'📬'.repeat(100) + 'a','界'.repeat(200),'界'.repeat(201)];
  for (let c = 0; c < 0xa1; c++) {
    const ch = String.fromCharCode(c);
    list.push('a' + ch + 'b',ch + 'a' + ch,ch,' ' + ch + ' ');
  }
  return list;
}

export async function corpus(game) {
  const f = await fixture(game);
  const limits = f.constants.CHAT_CONSTANTS, waits = f.constants.CHAT_ACTIVITY_CONSTANTS;
  assert.deepEqual(limits,{MAX_MESSAGE_LENGTH:200,HISTORY_LIMIT:50,WORLD_RATE_LIMIT_MS:2000,ZONE_RATE_LIMIT_MS:1000});
  assert.deepEqual([waits.COOLDOWN_PER_PLAYER_EVENT_MS,waits.NPC_REACTION_LOOKBACK_HOURS,waits.VISIBLE_GLOBAL_ACTIVITY_COUNT,
    waits.MIN_LOOT_RARITY,waits.MIN_CRAFT_RARITY],[60000,48,3,'rare','rare']);
  assert.deepEqual(f.constants.ITEM_RARITY_CONSTANTS.ORDER,RARITIES);
  const tidy = raw => f.sanitize.sanitizeUserText(raw.trim());
  const inputs = [], outputs = [], verbs = {}, results = {}, sessions = [];
  function record(command,response) {
    verbs[command[0]] = (verbs[command[0]] ?? 0) + 1;
    inputs.push(command.join('\t'));
    outputs.push(response.join('\t'));
  }
  const count = name => { results[name] = (results[name] ?? 0) + 1; };

  for (const raw of raws()) {
    assert.ok(raw.isWellFormed());
    const clean = tidy(raw);
    record(['TIDY',hex(raw)],['OK',hex(clean)]);
    record(['UNITS',hex(clean)],['OK',clean.length]);
  }

  // Sentences straight from the original's formatter, then cut as its service cuts.
  const events = ['rare_loot','craft_crit','zone_discovery','achievement','boss_defeat'];
  for (let event = 0; event < 5; event++) {
    for (const actor of [null,'Pilot1','Émile']) {
      for (const subject of [null,'Iron Sword','amulet','Opal Ring','Under Vault','x'.repeat(96),'📬'.repeat(90)]) {
        for (const rarity of event < 2 ? [null,...RARITIES] : [null]) {
          for (const place of event === 4 ? [null,'Forest Edge'] : [null]) {
            const text = f.words.formatChatActivityMessage(events[event],{actorUsername:actor,subjectName:subject,
              subjectRarity:rarity,metadata:place ? {zoneName:place} : {}}).slice(0,limits.MAX_MESSAGE_LENGTH);
            record(['SENTENCE',event,optional(actor),optional(subject),optional(rarity),optional(place)],['OK',hex(text)]);
          }
        }
      }
    }
  }
  for (const [name,boss,zone] of [['APPEARED','Warg Rider','Forest Edge'],['AWAKENED','Ancient Golem','Deep Mines'],
    ['WIPED','Bog Hydra','Whispering Plains']]) {
    const [far,near] = f.boss[name.toLowerCase()];
    const mob = {name:boss}, place = {name:zone}, fight = {mobTemplate:mob};
    const args = name === 'APPEARED' ? [zone,mob] : name === 'AWAKENED' ? [place,mob] : [zone,fight];
    record([name,hex(boss),hex(zone)],['OK',hex(far(...args)),hex(near(...args))]);
  }
  for (const [round,damage,percent] of [[1,0,100],[2,150,40],[37,4294967295,0]]) {
    record(['ROUND',round,damage,hex('Bog Hydra'),percent],
      ['OK',hex(f.boss.round(round,damage,{mobTemplate:{name:'Bog Hydra'}},percent))]);
  }

  let w, players, now, sent, zone, guild, session;
  async function start(name,size) {
    w?.close();
    players = size;
    now = first;
    w = f.reset(players,first);
    sent = Array(players + 1).fill(0);
    zone = Array(players + 1).fill(1);
    guild = Array(players + 1).fill(0);
    for (let n = 1; n <= players; n++) await w.connect(n);
    session = {name,players,rows:inputs.length};
    sessions.push(session);
    record(['START',players,first],['OK']);
  }
  function pass(ms) { now += ms; w.at(now); }
  function move(n,to) { zone[n] = to; w.move(n,to); }
  function enlist(n,to) { guild[n] = to; w.enlist(n,to); }
  // What the local file must still hold, from the contract's rule alone.
  function kept() {
    const newer = new Map();
    let total = 0;
    for (const r of w.rows.toReversed()) {
      const key = r.channelId + ' ' + r.messageType, rank = newer.get(key) ?? 0;
      newer.set(key,rank + 1);
      if (rank < 50 && !(r.messageType === 'activity' && r.createdAt.getTime() + DAYS < now)) total++;
    }
    return total;
  }
  let updated = first;
  function state() { record(['STATE',now],['OK',w.rows.length,updated,keptAtChange,1]); }
  let keptAtChange = 0;
  function changed() { updated = now; keptAtChange = kept(); }
  async function access(n,kind,scope) {
    let allowed = 1;
    try { await w.history(n,kind,scope,0); } catch (error) {
      assert.deepEqual([error instanceof f.AppError,error.code,error.status],[true,'FORBIDDEN',403]);
      allowed = 0;
    }
    record(['ACCESS',kind,scope,zone[n],guild[n]],['OK',allowed]);
    return allowed;
  }
  async function say(n,kind,scope,raw) {
    assert.ok(raw.isWellFormed());
    const result = await w.send(n,kind,scope,raw), clean = tidy(raw);
    const command = ['SEND',n,sent[n],kind,scope,zone[n],guild[n],now,hex(raw)];
    count(result);
    if (result === 'stored') {
      assert.equal(w.rows.at(-1).message,clean);
      sent[n]++;
      changed();
      record(command,['OK',1,w.rows.length]);
    } else if (result === 'ignored') {
      // The original gives no answer at all. The local codes name its two reasons.
      assert.ok(clean === '' || clean.length > 200);
      record(command,['ERR',clean === '' ? 'EMPTY_MESSAGE' : 'MESSAGE_TOO_LONG']);
    } else {
      assert.ok(['NOT_IN_CHANNEL','RATE_LIMITED'].includes(result));
      record(command,['ERR',result]);
    }
    return result;
  }
  async function notice(kind,scope,text) {
    await w.notice(kind,scope,text);
    changed();
    record(['NOTICE',kind,scope,now,hex(text)],['OK',w.rows.length]);
  }
  async function history(n,kind,scope,filter) {
    const messages = await w.history(n,kind,scope,filter);
    assert.ok(messages.length <= 50);
    record(['HISTORY',kind,scope,filter,now],['OK',...messages.map(e => [e.id,
      ['player','system','activity'].indexOf(e.messageType),e.playerId === SYSTEM ? 0 : Number(e.playerId.slice(7)),
      Date.parse(e.createdAt),hex(e.message)].join(':'))]);
    return messages;
  }
  async function views(n) {
    for (const [kind,scope] of [[W,0],[Z,zone[n]],[C,0],...(guild[n] ? [[G,guild[n]]] : [])]) {
      for (let filter = 0; filter < 5; filter++) await history(n,kind,scope,filter);
    }
  }
  // One original call tells at most one activity to each of its channels.
  // `notable` is false when the caller has nothing to tell at all.
  async function told(call,params,actor,event,places,texts,notable = true) {
    const rows = await w.tell(call,params);
    count(rows.length ? 'told' : notable ? 'waiting' : 'plain');
    if (!rows.length) {
      if (notable) record(['ACTIVITY',actor,event,...places[0],now,hex('waiting')],['OK',0,w.rows.length]);
      return rows;
    }
    assert.ok(notable);
    assert.equal(rows.length,places.length);
    rows.forEach((row,i) => {
      assert.deepEqual([row.channelType,row.channelId,row.messageType],[w.type(places[i][0]),w.id(...places[i]),'activity']);
      record(['SENTENCE',event,...texts[i].map(optional)],['OK',hex(row.message)]);
    });
    changed();
    const base = w.rows.length - rows.length;
    rows.forEach((row,i) => record(['ACTIVITY',actor,event,...places[i],now,hex(row.message)],['OK',1,base + i + 1]));
    return rows;
  }
  // Rarity as the local rule counts it: zero for no name or an unknown word.
  const rank = item => item.itemName ? RARITIES.indexOf(item.rarity) + 1 : 0;
  async function loot(n,items,fresh) {
    const name = 'Pilot' + n;
    // Only an input of the sentence. The original's message decides whether it is right.
    let guess = null;
    for (const drop of items) if (rank(drop) >= 3 && rank(drop) > (guess ? rank(guess) : 0)) guess = drop;
    const rows = await told('broadcastRareLootActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
      actorUsername:name,loot:items},n,0,[[Z,zone[n]]],[[name,guess?.itemName,guess?.rarity,null]],!!guess);
    // Which drop the original named. A wait or no notable drop names none.
    if (fresh) {
      const named = rows.length ? items.findIndex(i => i.itemTemplateId === w.activities.at(-1).metadata.itemTemplateId) + 1 : 0;
      record(['PICK',items.map(rank).join(',')],['OK',named]);
    }
    return rows;
  }
  const craft = (n,item,rarity) => told('broadcastCraftActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
    actorUsername:'Pilot' + n,itemName:item,rarity,skillType:'weaponsmithing'},n,1,[[Z,zone[n]]],[['Pilot' + n,item,rarity,null]],
    RARITIES.indexOf(rarity) >= 2);
  const discover = (n,place) => told('broadcastZoneDiscoveryActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
    actorUsername:'Pilot' + n,discoveredZoneName:place},n,2,[[Z,zone[n]]],[['Pilot' + n,place,null,null]]);
  const achieve = (n,title) => told('broadcastAchievementActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
    actorUsername:'Pilot' + n,achievementTitle:title},n,3,[[Z,zone[n]]],[['Pilot' + n,title,null,null]]);
  const defeat = (at,place,boss,killer) => told('broadcastBossDefeatActivity',{zoneId:at ? String(at) : null,zoneName:place,
    bossName:boss,killerName:killer},0,4,at ? [[W,0],[Z,at]] : [[W,0]],[[killer,boss,null,place],[killer,boss,null,null]]);
  const item = (id,name,rarity) => ({itemTemplateId:'item-' + id,quantity:1,rarity,itemName:name});

  await start('limits',3);
  for (const kind of [W,Z,G,C]) {
    for (const scope of [0,1,3,7,11]) {
      for (const [at,of] of [[1,0],[3,0],[3,7],[7,3],[11,11]]) {
        move(1,at); enlist(1,of);
        await access(1,kind,scope);
      }
    }
  }
  move(1,1); enlist(1,0);
  assert.equal(await say(1,W,0,'first'),'stored');
  for (const [ms,expected] of [[0,'RATE_LIMITED'],[1999,'RATE_LIMITED'],[1,'RATE_LIMITED'],[1,'stored'],[2000,'RATE_LIMITED'],[1,'stored']]) {
    pass(ms);
    assert.equal(await say(1,W,0,'again'),expected);
  }
  // Each kind and each member waits alone. A refusal starts no wait.
  assert.equal(await say(1,Z,1,'here'),'stored');
  assert.equal(await say(1,C,0,'cards'),'stored');
  assert.equal(await say(2,W,0,'second'),'stored');
  assert.equal(await say(1,G,7,'nobody'),'NOT_IN_CHANNEL');
  enlist(1,7);
  assert.equal(await say(1,G,7,'guild'),'stored');
  assert.equal(await say(1,G,3,'other'),'NOT_IN_CHANNEL');
  for (const [ms,expected] of [[1000,'RATE_LIMITED'],[1,'stored']]) {
    pass(ms);
    for (const [kind,scope] of [[Z,1],[C,0],[G,7]]) assert.equal(await say(1,kind,scope,'next'),expected);
  }
  // The zones share one wait, and so would the guilds.
  move(1,2);
  assert.equal(await say(1,Z,1,'left'),'NOT_IN_CHANNEL');
  assert.equal(await say(1,Z,2,'new'),'RATE_LIMITED');
  pass(1001);
  assert.equal(await say(1,Z,2,'new'),'stored');
  enlist(1,3);
  assert.equal(await say(1,G,7,'left'),'NOT_IN_CHANNEL');
  assert.equal(await say(1,G,3,'new'),'stored');
  // Channel before text, text before the wait.
  assert.equal(await say(1,Z,5,''),'NOT_IN_CHANNEL');
  assert.equal(await say(1,W,7,'x'),'NOT_IN_CHANNEL');
  assert.equal(await say(1,C,1,'x'),'NOT_IN_CHANNEL');
  assert.equal(await say(2,W,0,' \u0007 '),'ignored');
  assert.equal(await say(2,W,0,'a'.repeat(201)),'ignored');
  pass(5000);
  for (const raw of ['','   ','\u0001\u009f','a'.repeat(201),'📬'.repeat(100) + 'a']) assert.equal(await say(2,W,0,raw),'ignored');
  for (const raw of ['  \u0000kept\u007f  ','a\tb\r\nc','📬'.repeat(100),'界'.repeat(200),' ' + 'a'.repeat(200) + ' ']) {
    assert.equal(await say(2,W,0,raw),'stored');
    pass(2001);
  }
  for (let n = 1; n <= 3; n++) await views(n);
  state();

  await start('full',2);
  for (let i = 0; i < 60; i++) {
    pass(2001);
    assert.equal(await say(1 + i % 2,W,0,'line ' + i),'stored');
    if (i < 55) await notice(W,0,'notice ' + i);
    if (i < 52) await defeat(1,'Forest Edge','Warg Rider','Pilot' + (1 + i % 2));
    if (i % 3 === 0) assert.equal(await say(2,Z,1,'zone ' + i),'stored');
    if (i === 30 || i === 59) { await views(1); state(); }
  }
  await notice(Z,1,'long ' + 'n'.repeat(250));
  await notice(C,0,'a' + '📬'.repeat(120));
  await defeat(0,'Nowhere','Lost Shade','unknown');
  await views(2);
  // Activity leaves the history one by one as its 48 hours end.
  pass(DAYS - 60 * 2001 - 1);
  await views(1);
  for (const ms of [2001,1,2001 * 20,2001 * 40,1]) { pass(ms); await views(1); }
  await notice(W,0,'after');
  state();
  await views(2);

  await start('activity',3);
  const drops = [
    [item(1,'Old Boot','common')],
    [item(1,'Jade Ring','rare')],
    [item(1,'Old Boot','common'),item(2,'Amber Idol','epic'),item(3,'Onyx Blade','epic'),item(4,'Ember Orb','rare')],
    [item(1,null,'legendary'),item(2,'Umbral Cloak','rare'),item(3,'Sun Crown','legendary'),item(4,'Ice Shard','mythic')],
    [item(1,'Elder Staff','rare'),item(2,'Twin Staff','rare')],
    [item(1,'Plain Ore','uncommon'),item(2,'','epic'),item(3,'Nameless',null)],
    [],
  ];
  for (const items of drops) {
    pass(60001);
    await loot(1,items,true);
  }
  // The wait is per member and kind of event, and ends strictly after 60,000 ms.
  pass(60001);
  assert.equal((await loot(1,drops[1],true)).length,1);
  for (const [ms,expected] of [[0,0],[59999,0],[1,0],[1,1],[60000,0],[1,1]]) {
    pass(ms);
    assert.equal((await loot(1,drops[1],false)).length,expected);
  }
  assert.equal((await loot(2,drops[1],false)).length,1);
  assert.equal((await craft(1,'Onyx Blade','epic')).length,1);
  assert.equal((await craft(1,'Onyx Blade','legendary')).length,0);
  assert.equal((await discover(1,'Deep Mines')).length,1);
  assert.equal((await achieve(1,'First Blood')).length,1);
  // Of achievements unlocked together only the first is told.
  assert.equal((await achieve(1,'Second Wind')).length,0);
  assert.equal((await discover(1,'Ashen Peaks')).length,0);
  move(2,4);
  assert.equal((await achieve(2,'Explorer')).length,1);
  // A boss defeat has no wait.
  for (const killer of ['Pilot3','unknown',null]) assert.equal((await defeat(4,'Deep Mines','Ancient Golem',killer)).length,2);
  for (const rarity of [null,...RARITIES,'mythic']) record(['PICK',String(RARITIES.indexOf(rarity) + 1)],
    ['OK',f.words.isRarityAtLeast(rarity,waits.MIN_CRAFT_RARITY) ? 1 : 0]);
  for (let n = 1; n <= 3; n++) await views(n);
  state();

  // A long private game from one fixed sequence of draws.
  await start('mixed',8);
  let seed = 20261225;
  const draw = below => { seed = (Math.imul(seed,1664525) + 1013904223) >>> 0; return Math.floor(seed / 4294967296 * below); };
  const pauses = [0,0,0,1,250,500,999,1000,1001,1999,2000,2001,30000,60001,3600000];
  const texts = ['ok','  spaced  ','','\u0002','q'.repeat(201),'界📬 mixed','tab\there'];
  for (let step = 0; step < 1500; step++) {
    const n = 1 + draw(players), choice = draw(20);
    pass(pauses[draw(pauses.length)]);
    if (choice < 9) {
      const kind = draw(4);
      const scope = kind === Z ? (draw(5) ? zone[n] : 1 + draw(11)) : kind === G ? (draw(5) ? guild[n] : draw(4)) : 0;
      await say(n,kind,scope,texts[draw(texts.length)] + (draw(2) ? ' ' + step : ''));
    } else if (choice < 11) move(n,1 + draw(11));
    else if (choice < 12) enlist(n,draw(4));
    else if (choice < 13) await notice(draw(2) ? W : C,0,'notice ' + step);
    else if (choice < 14) await notice(Z,1 + draw(11),'zone notice ' + step);
    else if (choice < 15) await loot(n,[item(1,'Jade Ring',RARITIES[draw(5)]),item(2,'Amber Idol',RARITIES[draw(5)])],false);
    else if (choice < 16) await achieve(n,'Feat ' + step);
    else if (choice < 17) await defeat(1 + draw(11),'Forest Edge','Warg Rider','Pilot' + n);
    else if (choice < 19) await history(n,...[[W,0],[Z,zone[n]],[C,0]][draw(3)],draw(5));
    else if (guild[n]) await history(n,G,guild[n],draw(5));
    if (step % 100 === 99) { await views(n); state(); }
  }
  w.close();
  for (const s of sessions) s.rows = (sessions[sessions.indexOf(s) + 1]?.rows ?? inputs.length) - s.rows;
  return {inputs,outputs,coverage:{sessions,verbs,results}};
}

// Never print a text, or arbitrary probe output, in a diagnostic.
function compare(inputs,expected,actual) {
  if (expected.equals(actual)) return;
  let offset = 0, line = 0, start = 0;
  while (offset < expected.length && expected[offset] === actual[offset]) {
    if (expected[offset++] === 10) { line++; start = offset; }
  }
  const command = inputs[line]?.split('\t').slice(0,5).join(' ').slice(0,60) ?? 'EOF';
  throw Error('Probe mismatch at line ' + (line + 1) + ' [' + command + '], byte ' + (offset - start + 1));
}

function controls(inputs,outputs,expected) {
  const labels = [];
  compare(inputs,expected,encode(outputs));
  function change(label,i,replacement) {
    assert.ok(i >= 0 && outputs[i] !== replacement,label);
    assert.throws(() => compare(inputs,expected,encode(outputs.with(i,replacement))),
      new RegExp('Probe mismatch at line ' + (i + 1) + ' '));
    labels.push(label);
  }
  const limited = outputs.indexOf('ERR\tRATE_LIMITED');
  change('noWait',limited,'OK\t1\t2');
  change('errorOrder',outputs.indexOf('ERR\tNOT_IN_CHANNEL'),'ERR\tEMPTY_MESSAGE');
  change('silentDrop',outputs.indexOf('ERR\tMESSAGE_TOO_LONG'),'OK\t1\t1');
  const page = outputs.findIndex((s,i) => inputs[i].startsWith('HISTORY\t') && s.split('\t').length === 51);
  const entries = outputs[page].split('\t');
  change('lostMessage',page,entries.slice(0,-1).join('\t'));
  change('oldestKept',page,entries.toSpliced(1,1).join('\t'));
  change('order',page,entries.with(1,entries[2]).with(2,entries[1]).join('\t'));
  change('openChannel',outputs.findIndex((s,i) => inputs[i].startsWith('ACCESS\t1\t') && s === 'OK\t0'),'OK\t1');
  change('waitIgnored',outputs.findIndex((s,i) => inputs[i].startsWith('ACTIVITY\t') && s.startsWith('OK\t0\t')),'OK\t1\t1');
  change('wrongDrop',outputs.findIndex((s,i) => inputs[i].startsWith('PICK\t') && s === 'OK\t2'),'OK\t3');
  const state = inputs.findLastIndex(s => s.startsWith('STATE\t'));
  change('keptTooMany',state,outputs[state].split('\t').with(3,'99999').join('\t'));
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/chat_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs,outputs,coverage} = await corpus(values.game);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,expected);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  assert.equal(hashes.source_sha256,'74962384d0562f9bc8b039c8b0dadd8715f117f6fec24466c818eb2e03b442c4');
  assert.equal(hashes.input_sha256,'14e2e1b102ff95d484141ffa889d7b0072ddef16ac4750cd384e79a71a8b6359');
  assert.equal(hashes.output_sha256,'77a763a14178ac5b87f7abafbc24a2bed6cffe148282c793461145e780e3365e');
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length + 65536});
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: ' + (result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,...coverage,negativeControls,...hashes,
    supplied:'Private synthetic members, zones, guilds, texts and clock. Message numbers, the order of equal times, ' +
      'the Redis expiry boundary and the count of retained messages are local projections. ' +
      'The codes for an empty and an overlong message name what the original ignores without an answer.'}));
  // The original's presence timer would hold the process for a second.
  process.exit(0);
}

if (import.meta.main) await replay();
