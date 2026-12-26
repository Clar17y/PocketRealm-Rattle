import assert from 'node:assert/strict'
import { Clients, original, serve } from './session.mjs'
import { prepare, pristine } from './fixtures.mjs'
import { Server } from 'socket.io'
import { createServer } from 'node:http'
import { setTimeout as wait } from 'node:timers/promises'
import { benchmark } from './bench.mjs'
import { Comparator, differences } from './compare.mjs'
import { parse, delta, load } from './storage.mjs'
import { execFileSync } from 'node:child_process'
import { replay } from './replay.mjs'

async function checks() {
  assert.equal(JSON.stringify(parse('{"amount":9007199254740993}')), '{"amount":9007199254740993}')
  assert.deepEqual(differences({ a: null, b: [], c: false }, { a: null, c: 0, z: 2 }).map(d => d.path),
    ['/b', '/c', '/z'])
  assert.equal(differences(['first', 'second'], ['second', 'first']).length, 2)
  assert.equal(differences({}, []).length, 1)
  const initial = load('migrated.json.gz')
  assert.ok(pristine(initial))
  Object.values(initial.item_templates)[0].name = 'Changed'
  assert.ok(!pristine(initial))
  assert.ok(!pristine(load('world.json.gz')))
  assert.ok(!pristine({ players: {} }))
  const id = '00000000-0000-4000-8000-000000000001'
  const other = '00000000-0000-4000-8000-000000000002'
  const third = '00000000-0000-4000-8000-000000000003'
  const result = (id, eventId = id) => ({
    responses: [{ status: 201, json: { id } }], messages: { a: [['awarded', { id: eventId }]] },
    rows: [{ table: 'items', before: null, after: { id, quantity: 2 } }],
  })
  const step = { name: 'insert', requests: [{}], ...result(id) }
  const compare = new Comparator({}, [{ name: 'items', keys: ['id'] }])
  assert.deepEqual(await compare.compare(step, result(other)), [])
  assert.equal(compare.materialize('/items/' + id), '/items/' + other)
  assert.deepEqual((await compare.compare(step, result(other, third))).map(d => d.path),
    ['/insert/messages/a/0/1/id'])
  const wrong = result(other)
  wrong.responses[0].status = 200
  wrong.rows[0].after.quantity = 3
  wrong.messages.b = wrong.messages.a
  assert.equal((await compare.compare(step, wrong)).length, 3)
  const fixed = new Comparator({ stableId: third }, [{ name: 'items', keys: ['id'] }])
  assert.ok((await fixed.compare(step, result(third))).length, 'cannot alias a pre-existing fixture ID')
  for (const setup of [
    { setup: [{ table: 'items', before: null, after: { id: third } }] },
    { cacheSetup: [{ key: 'roulette:current_round', value: { roundId: third } }] },
  ]) {
    const fixture = new Comparator({}, [{ name: 'items', keys: ['id'] }])
    assert.ok((await fixture.compare({ ...step, ...setup }, result(third))).length,
      'cannot reuse a mid-suite fixture ID as a fresh identity')
    assert.equal(fixture.materialize(id), id)
  }
  const duplicate = result(other)
  duplicate.rows[0].after.id = third
  assert.ok((await compare.compare(step, duplicate)).length, 'one response ID cannot refer to two rows')
  const deleted = delta({ items: { first: { id } } }, {})
  assert.deepEqual(deleted, [{ table: 'items', before: { id }, after: null }])
  const extra = result(other)
  extra.rows.push(...deleted)
  assert.equal((await compare.compare(step, extra)).length, 1)
  const empty = result(other)
  empty.rows = []
  assert.equal((await compare.compare(step, empty)).length, 1)
}

async function sockets() {
  const server = createServer()
  const io = new Server(server)
  io.use((socket, next) => next(socket.handshake.auth.token ? Error('denied') : undefined))
  io.on('connection', socket => socket.emit('greeting', 'hello'))
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  const clients = new Clients('http://127.0.0.1:' + server.address().port, {})
  const connect = async () => {
    await clients.play({ who: 'guest', handshake: true })
    for (let i = 0; i < 100 && clients.messages.guest.at(-1)[0] !== 'greeting'; ++i) await wait(10)
    assert.deepEqual(clients.messages.guest.slice(-2), [['connect'], ['greeting', 'hello']])
  }
  try {
    clients.messages.guest = [['earlier']]
    await connect()
    assert.deepEqual(clients.messages.guest[0], ['earlier'])
    const first = clients.sockets.guest
    await connect()
    assert.equal(first.connected, false)
    assert.notEqual(first, clients.sockets.guest)
    await clients.play({ who: 'invalid', handshake: true })
    assert.deepEqual(clients.messages.invalid, [['connect_error', 'denied']])
    assert.ok(!clients.sockets.invalid)
  } finally {
    clients.close()
    await io.close()
  }
}

export async function selfTest(store, redis) {
  await checks()
  await sockets()
  await assert.rejects(benchmark(null, null, false, null, [], 300001), /timeout/)
  // PostgreSQL nextval is not rolled back. Even if there is no row to delete,
  // external-style fixture reset must restore the next spin number.
  const advance = "SELECT nextval(pg_get_serial_sequence('public.roulette_rounds','spin_number')) AS seq"
  await assert.rejects(store.db.$transaction(async tx => {
    await tx.$queryRawUnsafe(advance)
    throw Error('intentional rollback')
  }), /intentional rollback/)
  await store.apply([], true)
  assert.equal((await store.db.$queryRawUnsafe(advance))[0].seq, 1n)
  execFileSync(process.execPath, ['reference/test-clock.cjs'], { stdio: 'inherit' })
  const users = await prepare(store, 'journey')
  await redis.flushdb()
  const close = await serve()
  class Faults extends Clients {
    async play(req) {
      const reply = await super.play(req)
      if (req.url === '/api/v1/player' && !this.playerId) {
        this.playerId = reply.json.player.id
        reply.json.player.username = 'WrongAnswer'
      }
      if (req.url === '/api/v1/combat/start' && reply.status === 200)
        await store.db.player.update({ where: { id: this.playerId }, data: { currentHp: { increment: 1 } } })
      return reply
    }
  }
  try {
    const errors = await replay('journey', store, users, original, new Faults(original, users))
    assert.equal(errors.length, 2)
    assert.equal(errors[0].path, '/profile/responses/0/json/player/username')
    assert.match(errors[1].path, /^\/fight\/rows\/\d+\/after\/current_hp$/)
    assert.equal(errors[1].actual, errors[1].expected + 1)
    console.error('PASS: wrong HTTP answer and independent PostgreSQL write both detected')
  } finally {
    await close()
  }
}
