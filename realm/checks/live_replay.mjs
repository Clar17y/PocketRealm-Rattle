// Drive actual masked WebSocket conversations. The application boundary supplies database rows,
// committed notifications, pins, rate decisions and confirmed admin refusals from the fixtures.
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {compare, recordings} from './live_compare.mjs';

const recorded = recordings();

const {users} = JSON.parse(gunzipSync(readFileSync('online/reference/recordings/players.json.gz')));
const rows = [];
const json = JSON.stringify;
function sign(playerId, exp = 999) {
  const part = obj => Buffer.from(json(obj)).toString('base64url');
  const header = part({alg: 'HS256', typ: 'JWT'});
  const body = part({accountId: 'account-' + playerId, playerId, username: 'test', seasonId: null, role: 'player', iat: 1, exp});
  const signed = header + '.' + body;
  return signed + '.' + createHmac('sha256', 'test').update(signed).digest('base64url');
}

function frame(text, mask = false) {
  const bytes = Buffer.from(text);
  const head = bytes.length < 126 ? [129, bytes.length] : [129, 126, bytes.length >> 8, bytes.length & 255];
  if (mask) {
    head[1] |= 128;
    head.push(1, 2, 3, 4);
    for (let i = 0; i < bytes.length; ++i) bytes[i] ^= 1 + (i % 4);
  }
  return Buffer.concat([Buffer.from(head), bytes]).toString('hex');
}

let total = 0, openings = 0, actions = 0;
function conversation({suite, opening, steps}) {
  const peers = new Map(), pins = new Map();
  const zones = new Map(Object.values(users).map(user => [user.id, user.currentZoneId])), guilds = new Map();
  let now = 0, ticket = 0, received = {};
  function run(args, ...effects) {
    rows.push([[now, ...args].join('\t'), effects.map(e => e + '\t').join('')]);
  }
  run(['reset']);
  const send = (peer, text) => 'wire:' + peer.id + ':' + frame(text);
  const incoming = (peer, text) => ['bytes', peer.id, frame(text, true)];
  function record(peer, event) {
    (received[peer.key] ??= []).push(event);
    return send(peer, event[0] === 'disconnect' ? '41' : '42' + json(event));
  }
  // Whoever comes into a room gets its pinned message at once.
  function pinned(peer, channel) {
    return pins.has(channel) ? [record(peer, ['chat:pinned', pins.get(channel)])] : [];
  }
  // The answer of the application puts the peer into the rooms where the player belongs now.
  function lookup(peer, packet, ...effects) {
    run(incoming(peer, packet), 'lookup:' + peer.key + ':' + (++peer.serial), ...effects);
    peer.zone = zones.get(peer.player);
    peer.guild = guilds.get(peer.player);
    return ['member', peer.key, peer.serial, peer.zone ?? '', peer.guild ?? ''];
  }
  function connect(key, player, denied = false) {
    const peer = {key, id: ++ticket, serial: 0, player, zone: zones.get(player)};
    run(['open', peer.id, key], 'accept:' + peer.id, send(peer, '0' + json({
      sid: 'sid-' + key, upgrades: [], pingInterval: 25000, pingTimeout: 20000, maxPayload: 1000000,
    })));
    if (denied) {
      const token = key === 'anonymous' ? undefined : key === 'expired' ? sign('expired', 99) : 'invalid';
      const message = token ? 'Invalid or expired token' : 'Missing auth token';
      run(incoming(peer, '40' + json({token})), send(peer, '44' + json({message})));
      received[key] = [['connect_error', message]];
      return;
    }
    peers.set(key, peer);
    const member = lookup(peer, '40' + json({token: sign(player)}), send(peer, '40' + json({sid: key})), ...pinned(peer, 'world'));
    run(member, ...pinned(peer, 'zone:' + peer.zone), ...pinned(peer, 'guild:' + peer.guild));
  }
  function presence() {
    const zoneOnline = {};
    for (const {zone} of peers.values()) if (zone) zoneOnline[zone] = (zoneOnline[zone] ?? 0) + 1;
    const event = ['chat:presence', {worldOnline: peers.size, zoneOnline}];
    now += 1000;
    run(['tick'], ...Array.from(peers.values(), peer => record(peer, event)));
  }
  function publish(room, event) {
    // Before a pin and a player's own message the original removes from the room whoever has left the zone or the
    // guild. Messages of the system carry a type and still go to everybody there. The list of members follows the original
    // here too. The server's own list (realm/online/app/src/messages.rt) leaves out whoever is gone from every message,
    // and this comparison doesn't test it.
    if (!event[1].messageType) {
      for (const p of peers.values()) {
        if (room === 'chat:zone:' + p.zone && zones.get(p.player) !== p.zone) p.zone = undefined;
        if (room === 'chat:guild:' + p.guild && guilds.get(p.player) !== p.guild) p.guild = undefined;
      }
    }
    if (event[0] === 'chat:pinned') {
      if (event[1].id) pins.set(event[1].channelId, event[1]);
      else pins.delete(event[1].channelId);
    }
    const interested = [...peers.values()].filter(p => room === 'chat:world' || room === p.player ||
      (room === 'chat:casino' && p.casino) || (p.zone && room === 'chat:zone:' + p.zone) ||
      (p.guild && room === 'chat:guild:' + p.guild));
    run(['publish', room, event[0], json(event[1]), interested.map(p => p.player).join(',')],
      ...interested.map(p => record(p, event)));
  }
  function action({who, event, args}) {
    actions++;
    const p = peers.get(who);
    const packet = '42' + json([event, ...args]);
    const chat = value => 'chat:' + who + ':' + event + ':' + json(value);
    const data = args[0];
    if (event === 'chat:refresh-rooms' || (event === 'chat:switch-zone' && typeof data?.zoneId === 'string')) {
      const {zone, guild} = p, member = lookup(p, packet), isSwitch = event === 'chat:switch-zone';
      if (isSwitch) p.guild = guild;
      if (isSwitch && data.zoneId !== p.zone) {
        run(member);
        p.zone = zone;
      } else {
        run(member, ...pinned(p, 'zone:' + p.zone), ...(isSwitch ? [] : pinned(p, 'guild:' + p.guild)));
        presence();
      }
    } else if (event === 'chat:pin' || event === 'chat:unpin') {
      run(incoming(p, packet), chat(data));
    } else if (event === 'chat:send' && typeof data?.message === 'string' &&
               ['world', 'zone', 'guild', 'casino'].includes(data.channelType)) {
      const member = lookup(p, packet);
      const {channelType, channelId} = data;
      const message = data.message.trim();
      const rooms = {world: 'world', zone: 'zone:' + p.zone, guild: 'guild:' + p.guild, casino: p.casino && 'casino'};
      if (rooms[channelType] !== channelId) {
        run(member, record(p, ['chat:error', {code: 'NOT_IN_CHANNEL', message: 'You are not in that channel.'}]));
      } else if (message.length && message.length <= 200) run(member, chat({channelType, channelId, message}));
      else run(member);
    } else {
      if (event === 'chat:join-casino' || event === 'chat:leave-casino') p.casino = event === 'chat:join-casino';
      run(incoming(p, packet));
    }
  }
  for (const key of Object.keys(opening)) {
    if (!Object.keys(opening[key][0][1].zoneOnline).length) zones.delete(users[key].id);
    connect(key, users[key].id);
  }
  if (peers.size) presence();
  assert.deepEqual(received, opening, suite + ' opening');
  openings += peers.size;
  for (const step of steps) {
    received = {};
    for (const {table, before, after} of [...step.setup ?? [], ...step.rows]) {
      if (table === 'players' && after) zones.set(after.id, after.current_zone_id);
      if (table === 'guild_members') {
        if (before) guilds.delete(before.player_id);
        if (after) guilds.set(after.player_id, after.guild_id);
      }
    }
    step.requests.forEach((req, i) => {
      if (req.handshake) connect(req.who, null, true);
      if (req.event) action(req);
      if (req.bind && !peers.has(req.bind) && step.responses[i]?.json?.accessToken) {
        connect(req.bind, step.responses[i].json.player.id);
        presence();
      }
    });

    // Merge each recipient's ordered observations at shared broadcasts. A room event is injected only once.
    const pending = Object.entries(step.messages).map(([key, events]) => [key, events.filter(([name, value]) =>
      !['chat:presence', 'disconnect', 'connect_error'].includes(name) &&
      !(name === 'chat:error' && value.code === 'NOT_IN_CHANNEL') &&
      !(name === 'chat:pinned' && received[key]?.some(event => event[0] === name && event[1].id === value.id)))]);
    while (pending.some(([, events]) => events.length)) {
      const ready = pending.find(([, events]) => events.length && (events[0][0] === 'achievement_unlocked' ||
        !pending.some(([, other]) => other.findIndex(event => json(event) === json(events[0])) > 0)));
      assert(ready, suite + '/' + step.name);
      const [key, events] = ready, event = events[0], [name, value] = event, p = peers.get(key);
      if (name === 'session:revoked') {
        events.shift();
        run(['revoke', p.player, value.reason], record(p, event), record(p, ['disconnect', 'io server disconnect']),
          'wire:' + p.id + ':880203e8', 'close:' + p.id);
        peers.delete(key);
        presence();
      } else if (name === 'chat:error') {
        events.shift();
        run(['direct', key, name, json(value)], record(p, event));
      } else if (name === 'achievement_unlocked') {
        events.shift();
        publish(p.player, event);
      } else {
        for (const [, group] of pending) if (json(group[0]) === json(event)) group.shift();
        publish(name.startsWith('casino:') ? 'chat:casino' : 'chat:' + value.channelId, event);
      }
    }
    assert.deepEqual(received, step.messages, suite + '/' + step.name);
    total += Object.values(received).flat().length;
  }
}

for (const suite of recorded.all) conversation(suite);
assert.equal(total, recorded.deliveries);
assert.equal(actions, recorded.actions);
console.log(total, 'deliveries,', openings, 'opening deliveries,', actions, 'client events');
compare(rows);
