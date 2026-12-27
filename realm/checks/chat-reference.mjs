// Node 24. Run the original chat handlers and services with a private
// database, Redis, sockets and clock. No account, network or real text.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {database, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {table} from './people_data.mjs';
import {sources} from './people-reference.mjs';

const files = {
  shared,
  chat:['apps/api/src/services/chatService.ts',
    'd64ffa594798fb308c7ae45eade26833ffc93753e20a6d348f18aa4972481a22'],
  activity:['apps/api/src/services/chatActivityService.ts',
    '09a76e89e0ef95ef1af0d0e01ccb7dd879d813355eeee8ba3e8bb93c6b584848'],
  system:['apps/api/src/services/systemMessageService.ts',
    '03dad822f6695abda366992544fa5ba1c1f6ee5fc17ebc94f599bcb2cff59217'],
  handlers:['apps/api/src/socket/chatHandlers.ts',
    'a5ec435b661fac3d21fae5eb11f6838594d4322e2a1409d7b01d7672ba9b99ea'],
  sanitize:['apps/api/src/utils/sanitize.ts',
    'b74743e6e2bf265c9d813c57aec24a2b1f78e002bb30b209d4c3a97c45da193b'],
  words:['packages/shared/src/constants/chatActivity.ts',
    '05ce66c773618c2416e998e4446905828a0d1daaac22f88e7b2e0c6787266da5'],
  types:['packages/shared/src/types/chat.types.ts',
    '08ee495594f0da4c2ab0ffc74407b9683d03cd0537b4687a1172aa13cdbb82dc'],
  people:table,
};
// Only the seeds of the monsters' drops, to see what a fight can find.
const seeds = {
  drops:['packages/database/prisma/seed-data/drops.ts',
    '127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e'],
  ids:['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  items:['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
};
// Only single sentences, tables and conditions of these are read. The
// services and pages themselves are not run.
const quoted = {
  scheduler:['apps/api/src/services/eventSchedulerService.ts',
    'ae78567b49e991894e8e31b36e7d4c32f03f5f728081142b6d9266e6480325bd'],
  resolution:['apps/api/src/services/bossEncounter/resolution.ts',
    '088b2d6f43f112a066996082db55a53cb7f1aa398d90a3cfe45a4c6bd7d5c84a'],
  exploration:['apps/api/src/services/explorationOutcomeService.ts',
    'c3b6981a5c0f1b0245e5dbeeb05e109861ab603cfbe18703d8a9354f549f1be8'],
  weekly:['apps/api/src/jobs/weeklyLeaderboardJob.ts',
    '6f57fa93edb3d1ddb7265e51d425594499e6f2e1c46c296a7fa2ee4fa82443be'],
  loot:['apps/api/src/services/lootService.ts',
    '2f275539177e3a125522a502e75afd1193dbcaa9d685c07564c26aec0c83f21f'],
  crafting:['apps/web/src/components/screens/Crafting.tsx',
    'c6c1180739aa196aaf4ffecdbb1a058bdb0c9f5a90e7f66ec1e1d48807ce5982'],
  forge:['apps/web/src/components/screens/Forge.tsx',
    'b0394c885933b5884a0dc6af49de803c55a8b1a79d478a3308f2c0514f6ed3bf'],
  map:['apps/web/src/components/screens/ZoneMap.tsx',
    '5d684fbc6956605a8507b940af2f0a04c2447799fef70e902293935e60ecaf0b'],
  pack:['apps/web/src/components/screens/Inventory.tsx',
    'ac4f4a75e48bc91ac23711dbc4633c8333b82d6cacba78b9a77c9db403f96527'],
  quests:['apps/web/src/components/screens/Quests.tsx',
    '30fd26987414f8a747720d681c7b4abd07378d9a46195caf7af97759120b6216'],
  gathering:['apps/web/src/components/screens/Gathering.tsx',
    '3c16f0a7f371cd412640d6545f8fc7659474f3d9325cbe2d7c532170232181bd'],
  casino:['apps/web/src/components/screens/Casino.tsx',
    '9e554c8a8448364c8a2866e599bbf6ded11a10e6a8084eef6cac6376f1fcd7f1'],
  trophies:['apps/web/src/components/screens/VexScreen.tsx',
    '76d008653d147c29e7ec054d3652605a406f9c70175175c44459899da180cfdf'],
  guild:['apps/web/src/components/screens/GuildScreen.tsx',
    '8e0360da804a8b9bb7dd794e7c8e67bd7eea30174b9145f03ed6a569e09631fb'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify({files,seeds,quoted,sources})).digest('hex');

const redisStub = stub('export const redis = {};');
const socketStub = stub('export const io = {current:null}; export function getIo() { return io.current; }');
const bridgeStub = stub('export const sent = []; export async function publishChatMessageFromWorker(e) { sent.push(e); }');
const titleStub = stub('export function resolveAchievementTitleDisplay() { return {}; }');
const errorStub = stub('export class AppError extends Error { constructor(status, message, code) { super(message); this.status = status; this.code = code; } }');

const DAYS = 48*60*60*1000;
const player = n => 'player-' + n;
export const SYSTEM = '00000000-0000-0000-0000-000000000000';

// Parts of files that cannot run here, evaluated from their pinned text.
function excerpts(game) {
  const text = {};
  for (const [name,[path,hash]] of Object.entries(quoted)) {
    const bytes = execFileSync('git',['-C',game,'show',revision + ':' + path]);
    assert.equal(createHash('sha256').update(bytes).digest('hex'),hash,path);
    text[name] = bytes.toString();
  }
  const says = (name,part) => assert.ok(text[name].includes(part),part);
  return {
    says,
    quote(name,template,...names) {
      says(name,'`' + template + '`');
      return Function(...names,'return `' + template + '`');
    },
    // What a constant is set to, up to the end of its statement.
    value(name,constant,...names) {
      const parts = text[name].split('const ' + constant + ' = ');
      assert.equal(parts.length,2,constant);
      return Function(...names,'return ' + parts[1].split(';')[0]);
    },
  };
}

// Who stands on which page. Each craft, the forge and the map look at the
// name of the zone, the pack, the map and the casino at whether it is a town.
function stands({says,value}) {
  const crafts = value('crafting','CRAFTING_NPC_MAP: Record<string, Record<string, NpcKey>>')();
  const guards = value('map','GUARD_NPC_MAP: Record<string, NpcKey>')();
  const forge = value('forge','forgeNpcKey: NpcKey','zoneName');
  says('crafting',"const key = (zoneName ?? '').toLowerCase();\n  return zoneMap[key] ?? zoneMap['millbrook'];");
  says('crafting','{npcKey && <NpcDialogueBanner npcKey={npcKey}');
  says('forge','<NpcDialogueBanner npcKey={forgeNpcKey}');
  says('map',"const key = (zoneName ?? '').toLowerCase();\n  return GUARD_NPC_MAP[key] ?? GUARD_NPC_MAP['millbrook'];");
  says('map','{isInTown && <NpcDialogueBanner npcKey={guardNpcKey}');
  says('pack','{isInTown && <NpcDialogueBanner npcKey="millbrook-general-store"');
  says('quests','<NpcDialogueBanner npcKey="millbrook-quest-board"');
  const gatherers = value('gathering','GATHERING_NPC_MAP: Record<string, NpcKey>')();
  says('gathering','{npcKey && <NpcDialogueBanner npcKey={npcKey}');
  says('casino','if (!isInTown) {\n    return (');
  says('casino','<NpcDialogueBanner npcKey="millbrook-casino"');
  says('trophies',"const VEX_NPC_KEY: NpcKey = 'vex-collector';");
  says('trophies','<NpcDialogueBanner npcKey={VEX_NPC_KEY}');
  says('guild','<NpcDialogueBanner npcKey="millbrook-guild-recruiter"');
  // What they answer, and when. The page of a craft does not wait for the server.
  says('crafting',"onCraft(selectedRecipe.id, quantity);\n              triggerDialogueEvent('buy');");
  says('forge',"await onUpgrade(selected.id, selectedUpgradeSacrificeId);\n      triggerDialogueEvent('buy');");
  says('forge',"await onReroll(selected.id, selectedRerollSacrificeId);\n      triggerDialogueEvent('buy');");
  says('pack',"await onSell(itemId); triggerDialogueEvent('sell');");
  says('quests',"await onClaimReward(questId);\n      triggerDialogueEvent('sell');");
  says('quests',"await onClaimBonus();\n      triggerDialogueEvent('sell');");
  says('quests',"await onReroll(questId);\n      triggerDialogueEvent('buy');");
  says('trophies',"onStateUpdates?.(response.data.stateUpdates);\n    }\n    triggerDialogueEvent('buy');");
  says('casino',"if (myWinnings > 0) {");
  says('casino',"triggerDialogueEvent('buy');\n      const timer");
  says('casino',"if (myBets.length > 0) {\n        triggerDialogueEvent('sell');");
  return {
    craft:(skill,zone) => crafts[skill][zone.toLowerCase()] ?? crafts[skill].millbrook,
    forge:(_,zone) => forge(zone),
    map:(_,zone,town) => town ? guards[zone.toLowerCase()] ?? guards.millbrook : null,
    pack:(_,zone,town) => town ? 'millbrook-general-store' : null,
    quests:() => 'millbrook-quest-board',
    gathering:skill => gatherers[skill],
    casino:(_,zone,town) => town ? 'millbrook-casino' : null,
    trophies:() => 'vex-collector',
    guild:() => 'millbrook-guild-recruiter',
  };
}

// How many of the monsters' drops are of which type.
export async function dropped(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  const source = pinned(game,{shared,...seeds},{
    crypto:stub('let n = 0; export const randomUUID = () => "item-" + ++n;'),'./ids':'ids','@pocketrealm/shared':'shared',
  });
  try {
    const items = new Map((await import(source.urls.items)).getAllItemTemplates().map(t => [t.id,t.itemType]));
    return Object.fromEntries(Object.entries(Object.groupBy((await import(source.urls.drops)).getAllDropTables(),
      row => items.get(row.itemTemplateId))).map(([type,rows]) => [type,rows.length]));
  } finally {
    source.close();
  }
}

export async function fixture(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  process.env.GIT_NO_LAZY_FETCH = '1';
  process.env.GIT_ALLOW_PROTOCOL = 'none';
  const aliases = {
    '@pocketrealm/database':database, '@pocketrealm/shared/utils/titleDisplay':titleStub,
    '../middleware/errorHandler':errorStub, '../redis':redisStub, '../socket':socketStub,
    './realtimeBridge':bridgeStub, './chatService':'chat', '../services/chatService':'chat',
    './systemMessageService':'system', '../utils/sanitize':'sanitize',
    './gameConstants':'shared', '../types/chat.types':'types',
  };
  const source = pinned(game,files,aliases);
  aliases['@pocketrealm/shared'] = stub(['shared','words','types']
    .map(name => 'export * from ' + JSON.stringify(source.urls[name]) + ';').join(''));
  try {
    const modules = {
      chat:await import(source.urls.chat), activity:await import(source.urls.activity),
      system:await import(source.urls.system), handlers:await import(source.urls.handlers),
      sanitize:await import(source.urls.sanitize), words:await import(source.urls.words),
      constants:await import(source.urls.shared), people:await import(source.urls.people),
      prisma:(await import(database)).prisma, redis:(await import(redisStub)).redis,
      io:(await import(socketStub)).io, AppError:(await import(errorStub)).AppError,
    };
    const text = excerpts(game), {quote} = text;
    const boss = {
      appeared:[quote('scheduler','A boss has appeared in ${zoneName}: ${bossMob.name}!','zoneName','bossMob'),
        quote('scheduler','A boss has appeared: ${bossMob.name}! Sign up for the raid!','zoneName','bossMob')],
      awakened:[quote('exploration','A boss has appeared in ${zone.name}: ${bossMob.name} Awakens!','zone','bossMob'),
        quote('exploration','${bossMob.name} has awakened! Rally adventurers to defeat it.','zone','bossMob')],
      wiped:[quote('resolution','The raid against ${encounter.mobTemplate.name} in ${zoneName} has been wiped!','zoneName','encounter'),
        quote('resolution','The raid against ${encounter.mobTemplate.name} has been wiped! The boss is weakened...','zoneName','encounter')],
      round:quote('resolution','Boss round ${nextRound}: ${totalPlayerDmg} damage dealt to ${encounter.mobTemplate.name} (${hpPercent}% HP remaining)',
        'nextRound','totalPlayerDmg','encounter','hpPercent'),
    };
    const event = {
      started:[quote('scheduler','New event in ${zone.name}: ${event.title} — ${event.description}','zone','event'),
        quote('scheduler','New event: ${event.title} — ${event.description}','zone','event')],
      found:quote('exploration','New event in ${zone.name}: ${spawned.title} — ${spawned.description}','zone','spawned'),
      everywhere:quote('scheduler','World event: ${event.title} — ${event.description}','event'),
      where:text.value('scheduler','location','event'),
      ended:[quote('scheduler','Event ended: ${event.title} in ${location}','location','event'),
        quote('scheduler','Event ended: ${event.title}','location','event')],
    };
    const crowned = quote('weekly','Weekly crowns awarded! ${crownCount} crowns earned this week.','crownCount');
    // Only equipment rolls a rarity, and no monster drops any.
    text.says('loot',"const rarity = isEquipment ? rollDropRarity(mobLevel, dropChanceMultiplier) : 'common';");
    return {...modules, boss, event, crowned, stands:stands(text), reset:(players,created) => world(players,created,modules)};
  } finally {
    source.close();
  }
}

function matches(row,where,activities) {
  return Object.entries(where).every(([key,value]) => {
    if (key === 'NOT') return !matches(row,value,activities);
    if (key === 'OR') return value.some(part => matches(row,part,activities));
    if (key === 'activity') {
      const linked = activities.find(a => a.chatMessageId === row.id);
      return !!linked && linked.expiresAt >= value.is.expiresAt.gte;
    }
    assert.ok(['channelType','channelId','messageType'].includes(key),key);
    return row[key] === value;
  });
}

// Zones and guilds are numbers here and "zone:N" or "guild:N" there. Zero
// is no guild.
function world(players,created,m) {
  const rows = [], activities = [], heard = [], keys = new Map(), sockets = [], rooms = new Map();
  const zone = Array(players + 1).fill(1), guild = Array(players + 1).fill(0);
  let clock = created;
  const RealDate = Date;
  // The services read the clock through Date alone.
  globalThis.Date = class extends RealDate {
    constructor(...args) { args.length ? super(...args) : super(clock); }
    static now() { return clock; }
  };
  const number = id => Number(id.slice(7));
  m.prisma.chatMessage = {
    create({data}) {
      assert.ok(data.message.length <= 200 && data.username.length <= 32 && data.channelId.length <= 64);
      const row = {id:String(rows.length + 1),createdAt:new Date(clock),...data};
      rows.push(row);
      return {id:row.id,createdAt:row.createdAt};
    },
    // The service orders by time alone. Equal times keep the order of arrival.
    findMany({where,orderBy,take}) {
      assert.deepEqual(orderBy,{createdAt:'desc'});
      return rows.filter(r => matches(r,where,activities))
        .sort((a,b) => b.createdAt - a.createdAt || b.id - a.id).slice(0,take).map(r => ({...r}));
    },
  };
  m.prisma.chatActivity = {
    create({data}) {
      activities.push({id:String(activities.length + 1),createdAt:new Date(clock),...data});
      return data;
    },
    // The next page starts behind the last row of the one before.
    findMany({where,orderBy,take,cursor,skip}) {
      assert.deepEqual([Object.keys(where),orderBy],[['createdAt','expiresAt'],[{createdAt:'desc'},{id:'desc'}]]);
      const found = activities.filter(a => a.createdAt >= where.createdAt.gte && a.expiresAt >= where.expiresAt.gte)
        .sort((a,b) => b.createdAt - a.createdAt || b.id - a.id);
      const from = cursor ? found.findIndex(a => a.id === cursor.id) + skip : 0;
      return found.slice(from,from + take);
    },
  };
  m.prisma.playerNpcActivityReaction = {
    findMany:({where}) => heard.filter(r => r.playerId === where.playerId && r.npcKey === where.npcKey
      && r.reactedAt >= where.reactedAt.gte),
    create({data}) { heard.push({...data,reactedAt:new Date(clock)}); },
  };
  // Only the first member is an administrator.
  m.prisma.account = {findUnique:({where}) => ({role:where.id === 'account-1' ? 'admin' : 'player'})};
  m.prisma.player = {
    findUnique({where,select}) {
      const n = number(where.id);
      if (!(n >= 1 && n <= players)) return null;
      return select.currentZoneId ? {currentZoneId:String(zone[n])} : {activeTitle:null};
    },
    findMany({where}) {
      if (where.currentZoneId === undefined) return where.id.in.map(id => ({id,activeTitle:null}));
      return where.id.in.filter(id => String(zone[number(id)]) === where.currentZoneId).map(id => ({id}));
    },
  };
  m.prisma.guildMember = {
    findUnique({where}) {
      const n = number(where.playerId);
      return n >= 1 && n <= players && guild[n] ? {guildId:String(guild[n])} : null;
    },
    findMany({where}) {
      return where.playerId.in.filter(id => String(guild[number(id)]) === where.guildId).map(playerId => ({playerId}));
    },
  };
  // SET key value PX ms NX. Redis treats a key as gone only when its clock
  // is past the expiry. This boundary is Redis's, not the pinned source's.
  m.redis.set = async (key,value,px,ms,nx) => {
    assert.deepEqual([value,px,nx],['1','PX','NX']);
    if (keys.has(key) && clock <= keys.get(key)) return null;
    keys.set(key,clock + ms);
    return 'OK';
  };
  const broadcasts = [];
  const io = {
    sockets:{adapter:{rooms}},
    to:room => ({emit:(event,payload) => broadcasts.push([room,event,payload])}),
    in:room => ({fetchSockets:async () => sockets.filter(s => s && s.rooms.has(room))}),
  };
  m.io.current = io;
  async function connect(n) {
    const handlers = {}, errors = [], pins = [];
    const socket = {
      data:{accountId:'account-' + n,playerId:player(n),username:'Pilot' + n,role:'player'},
      rooms:new Set(), handlers, errors, pins,
      join(room) {
        this.rooms.add(room);
        if (!rooms.has(room)) rooms.set(room,new Set());
        rooms.get(room).add(n);
      },
      leave(room) { this.rooms.delete(room); rooms.get(room)?.delete(n); },
      emit(event,payload) {
        if (event === 'chat:error') errors.push(payload);
        if (event === 'chat:pinned') pins.push(payload);
      },
      on(event,handler) { handlers[event] = handler; },
    };
    sockets[n] = socket;
    m.handlers.registerChatHandlers(io,socket);
    await new Promise(resolve => setImmediate(resolve));
    socket.handlers['chat:join-casino']();
    return socket;
  }
  const id = (kind,scope) => kind === 0 ? (scope ? 'world:' + scope : 'world')
    : kind === 3 ? (scope ? 'casino:' + scope : 'casino')
    : (kind === 1 ? 'zone:' : 'guild:') + (scope || '');
  const type = kind => ['world','zone','guild','casino'][kind];
  return {
    id, type, rows, activities,
    connect,
    close() { globalThis.Date = RealDate; },
    at(time) { assert.ok(time >= clock); clock = time; },
    move(n,to) { zone[n] = to; },
    enlist(n,to) { guild[n] = to; },
    // 'stored', 'ignored' or the code of the error event.
    async send(n,kind,scope,message) {
      const socket = sockets[n], count = rows.length, said = broadcasts.length;
      socket.errors.length = 0;
      await socket.handlers['chat:send']({channelType:type(kind),channelId:id(kind,scope),message});
      if (rows.length === count) {
        assert.equal(broadcasts.length,said);
        assert.ok(socket.errors.length <= 1);
        return socket.errors.length ? socket.errors[0].code : 'ignored';
      }
      const row = rows.at(-1), [room,event,payload] = broadcasts.at(-1);
      assert.deepEqual([rows.length,socket.errors.length,room,event],[count + 1,0,'chat:' + row.channelId,'chat:message']);
      assert.deepEqual([payload.id,payload.message,payload.playerId],[row.id,row.message,player(n)]);
      return 'stored';
    },
    async history(n,kind,scope,filter) {
      const messageType = [undefined,'player','system','activity','non_activity'][filter];
      return m.chat.getAuthorizedChannelHistory(player(n),type(kind),id(kind,scope),messageType ? {messageType} : {});
    },
    notice:(kind,scope,message) => m.system.emitSystemMessage(io,type(kind),id(kind,scope),message),
    // The message and the words of one person, or nothing.
    async react(n,key) {
      const r = await m.activity.getNpcActivityReaction(player(n),key);
      return r && [activities.find(a => a.id === r.activityId).chatMessageId,r.line];
    },
    // What everybody in the channel is told, or the code of the refusal.
    async pin(n,kind,scope,message) {
      const said = broadcasts.length, socket = sockets[n];
      socket.errors.length = 0;
      await socket.handlers[message === null ? 'chat:unpin' : 'chat:pin']({channelId:id(kind,scope),message});
      if (broadcasts.length === said) return socket.errors[0].code;
      const [room,event,pin] = broadcasts.at(-1);
      assert.deepEqual([broadcasts.length,room,event],[said + 1,'chat:' + id(kind,scope),'chat:pinned']);
      return [pin.message,pin.pinnedBy];
    },
    // What a member who arrives now is shown.
    async pins(n) { return (await connect(n)).pins.map(pin => [pin.channelId,pin.message,pin.pinnedBy]); },
    // The services' calls are unawaited there. Awaited here, one at a time.
    async tell(call,params) {
      const count = rows.length;
      await m.activity[call](params);
      assert.equal(activities.length,rows.filter(r => r.messageType === 'activity').length);
      for (const a of activities.slice(count - rows.length || activities.length)) {
        assert.equal(a.expiresAt - rows.find(r => r.id === a.chatMessageId).createdAt,DAYS);
      }
      return rows.slice(count);
    },
  };
}
