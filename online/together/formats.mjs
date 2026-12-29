// What two copies of the original say to each other through Redis, byte for byte, without a Redis.
//   docker run --rm --pull=never --network none -v FOLDER_OF_THIS_FILE:/game/together:ro --entrypoint node IMAGE /game/together/formats.mjs
// Prints one JSON list with the channel, the body as hexadecimal digits and what it stands for.
import { Server } from 'socket.io'
import { createAdapter } from '@socket.io/redis-adapter'

const said = [], ears = []
let about = ''
const matches = (pattern, channel) => pattern.endsWith('*') ? channel.startsWith(pattern.slice(0, -1)) : pattern === channel
function client() {
  const mine = []
  return {
    publish(channel, body) {
      const bytes = Buffer.from(body)
      said.push({ about, channel, body: bytes.toString('hex'), text: bytes[0] === 0x7b ? JSON.parse(bytes) : undefined })
      queueMicrotask(() => ears.forEach(hear => hear(channel, bytes)))
      return Promise.resolve(2)
    },
    psubscribe(pattern) { mine.push({ pattern }); return Promise.resolve() },
    subscribe(channels) { for (const pattern of [channels].flat()) mine.push({ pattern, exact: true }); return Promise.resolve() },
    on(event, work) {
      if (event === 'pmessageBuffer') ears.push((channel, body) => mine.filter(m => !m.exact && matches(m.pattern, channel)).forEach(m => work(m.pattern, channel, body)))
      if (event === 'messageBuffer') ears.push((channel, body) => mine.filter(m => m.exact && m.pattern === channel).forEach(() => work(channel, body)))
    },
    // The number of servers that listen for requests.
    send_command: (name, words, done) => done?.(null, [words?.at(-1), 2]),
    sendCommand: () => Promise.resolve(['', 2]),
    call: (...words) => Promise.resolve([words.at(-1), 2]),
    pubsub: (...words) => Promise.resolve([words.at(-1), 2]),
    status: 'ready',
  }
}
const a = new Server({ adapter: createAdapter(client(), client()) }), b = new Server({ adapter: createAdapter(client(), client()) })
a.of('/').adapter.uid = 'aaaaaa'
b.of('/').adapter.uid = 'bbbbbb'
// One player with a connection to the second server.
const socket = { id: 'SOCKET-ID-OF-SOMEBODY', handshake: { headers: {}, time: 'T', address: '10.0.0.1', auth: {} }, rooms: new Set(['SOCKET-ID-OF-SOMEBODY', 'chat:zone:Z']), data: { playerId: 'P', username: 'Anna' } }
b.of('/').sockets.set(socket.id, Object.assign(socket, { join() {}, leave() {}, disconnect() {}, _onclose() {}, client: { conn: { close() {} }, writeToEngine() {} } }))
b.of('/').adapter.addAll(socket.id, socket.rooms)

const step = async (name, work) => { about = name; await work(); await new Promise(resolve => setTimeout(resolve, 20)) }
const values = { text: 'Grüße 👋', none: null, yes: true, no: false, zero: 0, small: 127, byte: 200, short: 40000, long: 3000000000, past: -5, deep: -40000, far: -3000000000,
  time: 1798550658002, half: 0.5, list: [1, [2, {}]], long_text: 'x'.repeat(40), longer_text: 'y'.repeat(300) }
await step('one room', () => a.to('chat:world').emit('chat:message', values))
await step('nothing after the name', () => a.to('casino').emit('casino:tick'))
await step('several rooms without one', () => a.to(['player:1', 'player:2']).except('SOCKET').emit('chat:message', { id: 1 }))
await step('everybody', () => a.emit('chat:presence', { online: 3 }))
await step('volatile and compressed', () => a.to('r').volatile.compress(false).emit('x', 1))
await step('who is in a room', () => a.in('chat:zone:Z').fetchSockets())
await step('leave a room', () => a.in('player:P').socketsLeave('chat:zone:Z'))
await step('join a room', () => a.in('player:P').socketsJoin('chat:zone:Z'))
await step('disconnect', () => a.in('account:A').disconnectSockets(true))
console.log(JSON.stringify(said, null, 1))
process.exit()
