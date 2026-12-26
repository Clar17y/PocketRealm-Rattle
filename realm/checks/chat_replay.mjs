// Node 24. node realm/checks/chat_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {dropped, fixture, source_sha256, SYSTEM} from './chat-reference.mjs';
import {heard, OCCASIONS} from './people_data.mjs';
import {bubble} from './people-reference.mjs';

const first = 946684800000, DAYS = 172800000;
const [W,Z,G,C] = [0,1,2,3];
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n') + '\n');
const hex = text => Buffer.from(text,'utf8').toString('hex');
const optional = text => text == null ? '-' : hex(text);
const RARITIES = ['common','uncommon','rare','epic','legendary'];
const EVENTS = ['rare_loot','craft_crit','zone_discovery','achievement','boss_defeat'];
// The local game numbers its crafts and zones. The zones' names are only examples.
const SKILLS = ['refining','alchemy','tanning','weaving','weaponsmithing','armorsmithing','leatherworking','tailoring','jewelcrafting'];
const PLACES = ['Millbrook','Forest Edge','Deep Mines','Whispering Plains','Ashen Peaks','Old Harbour','Grey Marsh','Thornwall',
  'Salt Flats','High Moor','Sunken Ruins'];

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
  assert.deepEqual([waits.NPC_REACTION_PAGE_SIZE,waits.NPC_REACTION_MAX_PAGES],[25,8]);
  assert.deepEqual(f.constants.ITEM_RARITY_CONSTANTS.ORDER,RARITIES);
  assert.deepEqual(await dropped(game),{resource:280,consumable:38});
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
  for (let event = 0; event < 5; event++) {
    for (const actor of ['Pilot1','Émile','unknown']) {
      for (const subject of ['Iron Sword','amulet','Opal Ring','Under Vault','x'.repeat(96),'📬'.repeat(90)]) {
        for (const rarity of event < 2 ? [3,4,5] : [0]) {
          for (const place of event === 4 ? [null,'Forest Edge'] : [null]) {
            const text = f.words.formatChatActivityMessage(EVENTS[event],{actorUsername:actor,subjectName:subject,
              subjectRarity:RARITIES[rarity - 1] ?? null,metadata:place ? {zoneName:place} : {}}).slice(0,limits.MAX_MESSAGE_LENGTH);
            record(['SENTENCE',event,hex(actor),hex(subject),rarity,optional(place)],['OK',hex(text)]);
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
  for (const [title,description,zone] of [['Frenzy','All monsters in this zone deal increased damage.','Deep Mines'],
    ['Eclipse','An eclipse darkens the sky — Bats swarm in unprecedented numbers.',null]]) {
    const event = {title,description,zoneName:zone}, place = {name:zone};
    const [far,near] = f.event.ended.map(say => hex(say(f.event.where(event),event)));
    record(['ENDED',hex(title),optional(zone)],['OK',far,near]);
    if (zone) {
      const texts = f.event.started.map(say => say(place,event));
      record(['STARTED',hex(title),hex(description),hex(zone)],['OK',...texts.map(hex)]);
      // Found by a traveller, it is told in the same words.
      assert.equal(f.event.found(place,event),texts[0]);
    } else record(['EVERYWHERE',hex(title),hex(description)],['OK',hex(f.event.everywhere(event))]);
  }
  for (const n of [1,63]) record(['CROWNED',n],['OK',hex(f.crowned(n))]);

  // Who speaks at all, with every line for the occasions of their pages, whom
  // any activity concerns, and on which page they stand.
  const {people,found} = await heard(game), keys = Object.keys(people);
  const listens = keys.filter(key => f.words.CHAT_ACTIVITY_EVENT_TYPES.some(eventType =>
    SKILLS.some(skillType => f.words.getNpcActivityRelevance(key,{eventType,metadata:{skillType}}).relevant)));
  assert.deepEqual([keys.length,found.size,listens.length],[35,31,23]);
  for (const key of keys) {
    record(['PERSON',key],['OK',found.has(key) ? hex(f.people.getNpcName(key)) : '-',Number(listens.includes(key))]);
    OCCASIONS.forEach((name,occasion) => {
      record(['LINES',key,occasion],['OK',...found.get(key)?.has(name) ? people[key].lines[name].map(hex) : []]);
    });
  }
  const spots = ['mining','woodcutting','foraging'];
  for (const [zone,town] of [['Millbrook',1],['Thornwall',1],['Deep Mines',0]]) {
    for (const [page,skill] of [...SKILLS.map(skill => ['craft',skill]),...spots.map(skill => ['gathering',skill]),
      ['forge'],['pack'],['map'],['quests'],['casino'],['trophies'],['guild']]) {
      record(['KEEPER',page,skill ? (page === 'craft' ? SKILLS : spots).indexOf(skill) : 0,town,Number(zone === 'Thornwall')],
        ['OK',f.stands[page](skill,zone,town) ?? '-']);
    }
  }

  let w, players, now, sent, zone, guild, session, names;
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
    names = new Map();
    PLACES.forEach(number);
  }
  // The facts of an activity number what they name, the zones from 1 to 11.
  function number(name) {
    if (!names.has(name)) {
      names.set(name,names.size + 1);
      record(['NAME',names.get(name),hex(name)],['OK']);
    }
    return names.get(name);
  }
  function pass(ms) { now += ms; w.at(now); }
  function move(n,to) { zone[n] = to; w.move(n,to); }
  function enlist(n,to) { guild[n] = to; w.enlist(n,to); }
  // What the local file must still hold, from the contract's rule alone.
  function kept() {
    const newer = new Map();
    let total = 0, deeds = 0;
    for (const r of w.rows.toReversed()) {
      const key = r.channelId + ' ' + r.messageType, rank = newer.get(key) ?? 0, deed = r.messageType === 'activity';
      newer.set(key,rank + 1);
      if (deed && r.createdAt.getTime() + DAYS < now) continue;
      if (rank < 50 || deed && deeds < 200) total++;
      deeds += deed;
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
  async function told(call,params,[event,actor,subject,rarity,skill],places,notable = true) {
    const rows = await w.tell(call,params);
    count(rows.length ? 'told' : notable ? 'waiting' : 'plain');
    assert.ok(!rows.length || notable && rows.length === places.length);
    if (!notable) return rows;
    const facts = [event,actor,number(subject),rarity,skill], before = w.rows.length - rows.length;
    const tell = ([kind,scope,place],...reply) => record(['ACTIVITY',...facts,place,kind,scope,now],['OK',...reply]);
    if (!rows.length) tell(places[0],0,before);
    else changed();
    rows.forEach((row,i) => {
      assert.deepEqual([row.channelType,row.channelId,row.messageType],[w.type(places[i][0]),w.id(...places[i]),'activity']);
      tell(places[i],1,before + i + 1);
    });
    return rows;
  }
  // Rarity as the local rule counts it: zero for no name or an unknown word.
  const rank = item => item.itemName ? RARITIES.indexOf(item.rarity) + 1 : 0;
  async function loot(n,items,fresh) {
    // Which drop goes into the facts. The sentence in the history decides whether it is right.
    let best = null;
    for (const drop of items) if (rank(drop) >= 3 && rank(drop) > (best ? rank(best) : 0)) best = drop;
    const rows = await told('broadcastRareLootActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
      actorUsername:'Pilot' + n,loot:items},[0,n,best?.itemName,best ? rank(best) : 0,0],[[Z,zone[n],0]],!!best);
    // Which drop the original named. A wait or no notable drop names none.
    if (fresh) {
      const named = rows.length ? items.findIndex(i => i.itemTemplateId === w.activities.at(-1).metadata.itemTemplateId) + 1 : 0;
      record(['PICK',items.map(rank).join(',')],['OK',named]);
    }
    return rows;
  }
  const craft = (n,item,rarity,skill = 'weaponsmithing') => told('broadcastCraftActivity',{zoneId:String(zone[n]),
    actorPlayerId:'player-' + n,actorUsername:'Pilot' + n,itemName:item,rarity,skillType:skill},
    [1,n,item,RARITIES.indexOf(rarity) + 1,SKILLS.indexOf(skill)],[[Z,zone[n],0]],RARITIES.indexOf(rarity) >= 2);
  const discover = (n,place) => told('broadcastZoneDiscoveryActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
    actorUsername:'Pilot' + n,discoveredZoneName:place},[2,n,place,0,0],[[Z,zone[n],0]]);
  const achieve = (n,title) => told('broadcastAchievementActivity',{zoneId:String(zone[n]),actorPlayerId:'player-' + n,
    actorUsername:'Pilot' + n,achievementTitle:title},[3,n,title,0,0],[[Z,zone[n],0]]);
  // Nobody knows a killer who is no player any more.
  const defeat = (at,boss,killer) => told('broadcastBossDefeatActivity',{zoneId:String(at),zoneName:PLACES[at - 1],
    bossName:boss,killerName:killer ? 'Pilot' + killer : 'unknown'},[4,killer,boss,0,0],[[W,0,at],[Z,at,0]]);
  async function react(n,key) {
    const remark = await w.react(n,key);
    count(remark ? 'remark' : 'silence');
    record(['REACT',key,n,now],remark ? ['OK',remark[0],hex(remark[1])] : ['OK',0]);
    return remark;
  }
  async function pin(kind,scope,text) {
    const seen = await w.pin(1,kind,scope,text);
    record(text === null ? ['UNPIN',kind,scope] : ['PIN',kind,scope,hex(text),hex('Pilot1')],['OK']);
    assert.deepEqual(seen,[text,'Pilot1']);
    record(['PINNED',kind,scope],text === null ? ['OK'] : ['OK',...seen.map(hex)]);
  }
  // What somebody who arrives finds pinned in the channels open to them. The
  // original never shows them the casino's pin.
  async function arrive(n) {
    const pins = new Map((await w.pins(n)).map(([id,...pin]) => [id,pin]));
    for (const [kind,scope] of [[W,0],[Z,zone[n]],...(guild[n] ? [[G,guild[n]]] : [])]) {
      record(['PINNED',kind,scope],['OK',...(pins.get(w.id(kind,scope)) ?? []).map(hex)]);
      pins.delete(w.id(kind,scope));
    }
    assert.equal(pins.size,0);
  }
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
    if (i < 52) await defeat(1,'Warg Rider',1 + i % 2);
    if (i % 3 === 0) assert.equal(await say(2,Z,1,'zone ' + i),'stored');
    if (i === 30 || i === 59) { await views(1); state(); }
  }
  await notice(Z,1,'long ' + 'n'.repeat(250));
  await notice(C,0,'a' + '📬'.repeat(120));
  await defeat(11,'Lost Shade',0);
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
  for (const killer of [3,0,3]) assert.equal((await defeat(4,'Ancient Golem',killer)).length,2);
  for (const rarity of [null,...RARITIES,'mythic']) record(['PICK',String(RARITIES.indexOf(rarity) + 1)],
    ['OK',f.words.isRarityAtLeast(rarity,waits.MIN_CRAFT_RARITY) ? 1 : 0]);
  for (let n = 1; n <= 3; n++) await views(n);
  state();

  // Everybody whom the original gives a line, with a page or without, until
  // they have nothing more to say to each of the members.
  await start('people',3);
  for (const key of keys) assert.equal(await react(1,key),null);
  for (const skill of SKILLS) {
    pass(60001);
    assert.equal((await craft(1,skill + ' piece',skill === 'tanning' ? 'legendary' : 'rare',skill)).length,1);
  }
  await loot(1,drops[1],false);
  await achieve(2,'First Blood');
  await discover(3,'Deep Mines');
  await defeat(5,'Bog Hydra',2);
  await defeat(6,'Lost Shade',0);
  for (const n of [1,2,3]) for (const key of keys) while (await react(n,key));
  // The newest comes first, and another member's news leave the craftsmen cold.
  await craft(2,'Onyx Blade','epic');
  pass(60001);
  await craft(1,'Ember Blade','epic');
  await craft(3,'Pearl Ring','rare','jewelcrafting');
  for (const n of [1,2,3]) for (const key of ['kessa-armorsmithing','thornwall-jeweller','town-guard']) while (await react(n,key));
  state();

  // They look back exactly 48 hours.
  await start('lapse',2);
  await defeat(2,'Warg Rider',0);
  await achieve(2,'First Blood');
  pass(DAYS);
  assert.ok(await react(1,'town-guard') && await react(1,'millbrook-quest-board'));
  pass(1);
  for (const key of ['town-guard','millbrook-quest-board']) for (const n of [1,2]) assert.equal(await react(n,key),null);

  // They look at 200 activities, also at those that they have mentioned.
  await start('patience',2);
  await craft(1,'Onyx Blade','epic');
  for (let i = 0; i < 99; i++) { pass(1); await defeat(2 + i % 3,'Warg Rider',0); }
  await achieve(2,'First Blood');
  assert.ok(await react(1,'kessa-weaponsmithing'));
  pass(60001);
  await achieve(2,'Explorer');
  assert.equal(await react(1,'kessa-armorsmithing'),null);
  let remarks = 0;
  while (await react(2,'town-guard')) remarks++;
  assert.equal(remarks,198);
  await defeat(1,'Bog Hydra',2);
  assert.ok(await react(2,'town-guard') && await react(2,'town-guard') && !await react(2,'town-guard'));
  state();

  await start('pins',3);
  enlist(2,7);
  for (let n = 1; n <= 3; n++) await arrive(n);
  // A member who is no administrator changes nothing.
  for (const text of ['Mine',null]) assert.equal(await w.pin(2,W,0,text),'FORBIDDEN');
  await arrive(2);
  await pin(W,0,'Raid tonight');
  await pin(Z,1,'Meet at the gate');
  await pin(G,7,'Contracts first');
  await pin(C,0,'House rules');
  for (let n = 1; n <= 3; n++) await arrive(n);
  // A new pin takes the place of the old one, and each channel has its own.
  await pin(W,0,'Raid tomorrow');
  await pin(Z,4,'Mind the golem');
  move(3,4);
  enlist(2,3);
  for (let n = 1; n <= 3; n++) await arrive(n);
  assert.equal(await w.pin(3,W,0,null),'FORBIDDEN');
  await pin(W,0,null);
  await pin(G,3,null);
  await pin(Z,1,null);
  for (let n = 1; n <= 3; n++) await arrive(n);

  // A long private game from one fixed sequence of draws.
  await start('mixed',8);
  let seed = 20261225;
  const draw = below => { seed = (Math.imul(seed,1664525) + 1013904223) >>> 0; return Math.floor(seed / 4294967296 * below); };
  const pauses = [0,0,0,1,250,500,999,1000,1001,1999,2000,2001,30000,60001,3600000];
  const texts = ['ok','  spaced  ','','\u0002','q'.repeat(201),'界📬 mixed','tab\there'];
  for (let step = 0; step < 1800; step++) {
    const n = 1 + draw(players), choice = draw(24);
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
    else if (choice < 17) await defeat(1 + draw(11),'Warg Rider',draw(2) ? n : 0);
    else if (choice < 19) await history(n,...[[W,0],[Z,zone[n]],[C,0]][draw(3)],draw(5));
    else if (choice < 20) { if (guild[n]) await history(n,G,guild[n],draw(5)); }
    else if (choice < 21) await craft(n,'Piece ' + step % 40,RARITIES[1 + draw(4)],SKILLS[draw(9)]);
    else if (choice < 22) await discover(n,PLACES[draw(11)]);
    else await react(n,listens[draw(23)]);
    if (step % 100 === 99) { await views(n); state(); }
  }
  w.close();

  // The speech bubbles. The original takes a new line when its moment comes,
  // the local game when somebody looks. So here somebody looks at each moment.
  now = first;
  const b = await bubble(game,now);
  let who, lot;
  const chance = () => b.lot(lot = draw(65536) * 65536 + draw(65536));
  // One visitor needs a fresh tab. The probe resets it with a new private group.
  function tab() { b.tab(); record(['START',2,now],['OK']); }
  function look(remark = null) { record(['LOOK',who,now,lot,optional(remark)],['OK',hex(b.line())]); }
  async function visit(key,remark = null) { who = key; chance(); await b.open(key,remark); look(remark); }
  async function wait(ms) {
    const end = now + ms;
    do {
      chance();
      await b.at(now = Math.min(end,b.next()));
      look();
    } while (now < end);
  }
  async function act(kind) { chance(); await b.act(kind); record(['ACT',who,OCCASIONS.indexOf(kind),now],['OK']); look(); }
  // Whoever goes straight to somebody else has left as well.
  function leave(told) { b.leave(); if (told) record(['LEAVE'],['OK']); }
  sessions.push({name:'visits',players:1,rows:inputs.length});
  const residents = [...found.keys()].filter(key => found.get(key).has('greeting'));
  assert.equal(residents.length,30);
  const answers = key => [...found.get(key)].filter(name => name === 'buy' || name === 'sell');
  async function stay(key,steps) {
    await visit(key,draw(6) ? null : 'A remark for ' + key);
    for (let step = 0; step < steps; step++) {
      const kinds = answers(key);
      if (kinds.length && draw(5) < 2) await act(kinds[draw(kinds.length)]);
      else await wait([1,4000,9999,10000,10001,20000,50000,60000,119999][draw(9)]);
    }
  }
  // Long enough to hear everything at least once and then some of it again.
  for (const key of residents) {
    tab();
    for (let i = 0; i < 10; i++) { await stay(key,2 + draw(4)); leave(true); }
  }
  tab();
  for (let i = 0; i < 60; i++) { await stay(residents[i * 7 % 30],1 + draw(3)); leave(draw(2)); }
  // Two moments at once: idle talk follows the farewell and is what remains.
  tab();
  await visit('millbrook-casino');
  await wait(50000);
  await act('sell');
  await wait(10000);
  leave(true);
  tab();
  await visit('millbrook-casino');
  await wait(60000);
  await act('buy');
  await wait(119999);
  leave(true);
  const tales = people['mysterious-stranger'].lines.idle.length;
  for (const n of [...Array(20).keys(),...Array(tales + 1).keys().map(i => 20 * i + 20),4294967280,4294967295]) {
    const line = b.stranger(n);
    record(['STRANGER',n],['OK',line === null ? '-' : hex(line)]);
  }
  b.close();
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
  change('silentPerson',outputs.findIndex((s,i) => inputs[i].startsWith('REACT\t') && s !== 'OK\t0'),'OK\t0');
  change('strangersCraft',outputs.findIndex((s,i) => inputs[i].startsWith('REACT\tkessa-armorsmithing\t2\t') && s === 'OK\t0'),'OK\t1\t00');
  change('otherTown',outputs.findIndex((s,i) => inputs[i] === 'KEEPER\tmap\t0\t1\t1'),'OK\ttown-guard');
  const talk = inputs.findIndex((s,i) => s.startsWith('LOOK\t') && inputs[i - 1].startsWith('LOOK\t') && outputs[i] !== outputs[i - 1]);
  change('sameLineAgain',talk,outputs[talk - 1]);
  const table = inputs.findIndex(s => s.startsWith('LINES\t'));
  change('lostLine',table,outputs[table].split('\t').slice(0,-1).join('\t'));
  change('shyStranger',inputs.indexOf('STRANGER\t20'),'OK\t-');
  change('lostPin',outputs.findIndex((s,i) => inputs[i] === 'PINNED\t0\t0' && s !== 'OK'),'OK');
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
  assert.deepEqual(hashes,{
    source_sha256:'5bdf40e20fbe69054a89c2d0e6f538085d72012ed98a99f808bd4f59a570387a',
    input_sha256:'b1292c8411290c9761617287990ebf94fb9eff1a3e59f6819c4a5dc2b10aed58',
    output_sha256:'12be7f0e897a3024439244eda1c89a0adee4e35102355e742a7a8f38ab631a32',
  });
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length + 65536});
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: ' + (result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,...coverage,negativeControls,...hashes,
    supplied:'Private synthetic members, zones, guilds, texts and clock. Message numbers, the order of equal times, ' +
      'the Redis expiry boundary, the numbers in an activity and the count of retained messages are local projections. ' +
      'The codes for an empty and an overlong message name what the original ignores without an answer.'}));
  // The original's presence timer would hold the process for a second.
  process.exit(0);
}

if (import.meta.main) await replay();
