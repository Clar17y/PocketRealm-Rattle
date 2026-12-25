// Node 24. Run the original chat handlers and services with a private
// database, Redis, sockets and clock. No account, network or real text.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {database, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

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
};
// Only their sentences are read. The services themselves are not run.
const quoted = {
  scheduler:['apps/api/src/services/eventSchedulerService.ts',
    'ae78567b49e991894e8e31b36e7d4c32f03f5f728081142b6d9266e6480325bd'],
  resolution:['apps/api/src/services/bossEncounter/resolution.ts',
    '088b2d6f43f112a066996082db55a53cb7f1aa398d90a3cfe45a4c6bd7d5c84a'],
  exploration:['apps/api/src/services/explorationOutcomeService.ts',
    'c3b6981a5c0f1b0245e5dbeeb05e109861ab603cfbe18703d8a9354f549f1be8'],
};
export const source_sha256 = createHash('sha256').update(JSON.stringify({files,quoted})).digest('hex');

const redisStub = stub('export const redis = {};');
const socketStub = stub('export const io = {current:null}; export function getIo() { return io.current; }');
const bridgeStub = stub('export const sent = []; export async function publishChatMessageFromWorker(e) { sent.push(e); }');
const titleStub = stub('export function resolveAchievementTitleDisplay() { return {}; }');
const errorStub = stub('export class AppError extends Error { constructor(status, message, code) { super(message); this.status = status; this.code = code; } }');

const DAYS = 48*60*60*1000;
const player = n => 'player-' + n;
export const SYSTEM = '00000000-0000-0000-0000-000000000000';

// A sentence of a service that cannot run here, evaluated from its pinned text.
function sentences(game) {
  const text = {};
  for (const [name,[path,hash]] of Object.entries(quoted)) {
    const bytes = execFileSync('git',['-C',game,'show',revision + ':' + path]);
    assert.equal(createHash('sha256').update(bytes).digest('hex'),hash,path);
    text[name] = bytes.toString();
  }
  return (name,template,...names) => {
    assert.ok(text[name].includes('`' + template + '`'),template);
    return Function(...names,'return `' + template + '`');
  };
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
      constants:await import(source.urls.shared),
      prisma:(await import(database)).prisma, redis:(await import(redisStub)).redis,
      io:(await import(socketStub)).io, AppError:(await import(errorStub)).AppError,
    };
    const quote = sentences(game);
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
    return {...modules, boss, reset:(players,created) => world(players,created,modules)};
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
  const rows = [], activities = [], keys = new Map(), sockets = [], rooms = new Map();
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
  m.prisma.chatActivity = {create({data}) { activities.push({...data}); return data; }};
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
    const handlers = {}, errors = [];
    const socket = {
      data:{accountId:'account-' + n,playerId:player(n),username:'Pilot' + n,role:'player'},
      rooms:new Set(), handlers, errors,
      join(room) {
        this.rooms.add(room);
        if (!rooms.has(room)) rooms.set(room,new Set());
        rooms.get(room).add(n);
      },
      leave(room) { this.rooms.delete(room); rooms.get(room)?.delete(n); },
      emit(event,payload) { if (event === 'chat:error') errors.push(payload); },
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
