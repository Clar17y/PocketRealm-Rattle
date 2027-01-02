import assert from 'node:assert/strict'
import bcrypt from 'bcrypt'
import jwt from 'jsonwebtoken'
import { createHash, randomUUID } from 'node:crypto'
import { Clients, http, original, password, request, selectedHeaders, serve, token } from './session.mjs'
import { proveTarget } from './target.mjs'
import { prepare, pristine } from './fixtures.mjs'
import { Server } from 'socket.io'
import { readFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { setTimeout as wait } from 'node:timers/promises'
import { benchmark } from './bench.mjs'
import { Comparator, differences } from './compare.mjs'
import { database, parse, delta, load } from './storage.mjs'
import { execFileSync, spawnSync } from 'node:child_process'
import { replay, replaySteps } from './replay.mjs'
import { recordCases } from './record.mjs'
import { deliverTo, enabled, prepareReplies, subscription } from './services.mjs'

export async function boundaryChecks() {
  let state = {}, count = 0, reads = 0
  const store = {
    db: { $extends: () => ({}) },
    tables: [{ name: 'players', keys: ['id'] }],
    async snapshot() {
      // Start the timer at the second quiet snapshot. A busy event loop can
      // otherwise deliver the intended late write during the response check.
      if (count && ++reads === 2) {
        const gold = count
        setTimeout(() => {
          state = { players: { '[1]': { id: 1, gold } } }
          clients.messages.a = [['extra', gold]]
        }, 50)
      }
      return state
    },
    apply: async () => {
      const before = state
      state = {}
      return { before, after: state }
    },
  }
  const clients = {
    messages: {}, close() {},
    async play() {
      count++
      reads = 0
      return { status: 200, headers: {} }
    },
  }
  const steps = ['first', 'last'].map(name => ({
    name, requests: [{ url: '/player' }], responses: [{ status: 200, headers: {} }], rows: [], messages: {},
  }))
  steps[1].setup = [{ table: 'players', before: { id: 1, gold: 1 }, after: null }]
  const errors = await replaySteps({ suite: 'delayed', steps, opening: {} }, store, {}, clients)
  assert.deepEqual(errors.map(d => d.path), [
    '/first/late/rows/0', '/first/late/messages/a/0', '/last/late/rows/0', '/last/late/messages/a/0',
  ])
  assert.deepEqual(errors[2].primaryKey, { id: 1 })
  await assert.rejects(recordCases('delayed', store, {}, null, clients, async ({ call }) => {
    await call('original', null, 'GET /player')
    assert.fail('case code resumed after drift')
  }), /delayed\/original: late change in players key {"id":1}/)
}

export async function refusedConnection() {
  const store = { tables: [], snapshot: async () => ({}) }
  let count = 0
  const clients = {
    messages: {}, lenient: true, close() {},
    async play() {
      if (++count === 1) throw Error('connection refused')
      return { status: 500, headers: {} }
    },
  }
  const steps = ['first', 'last'].map(name => ({
    name, requests: [{ url: '/player' }], responses: [{ status: 200, headers: {} }], rows: [], messages: {},
  }))
  const errors = await replaySteps({ suite: 'refused', steps, opening: {} }, store, {}, clients)
  assert.ok(errors.some(d => d.path === '/first/responses/0/transportError' && d.actual === 'connection refused'))
  assert.deepEqual(errors.filter(d => d.case === 'last').map(d => d.path), ['/last/responses/0/status'])
  clients.lenient = false
  count = 0
  await assert.rejects(replaySteps({ suite: 'refused', steps, opening: {} }, store, {}, clients), /connection refused/)
}

export async function headerChecks() {
  const wire = new Headers([['Access-Control-Allow-Origin', '*'], ['X-RateLimit-Remaining', '1'],
    ['Date', 'ignored'], ['Set-Cookie', 'a=1'], ['Set-Cookie', 'b=2']])
  const headers = selectedHeaders(wire)
  assert.deepEqual(headers, { 'access-control-allow-origin': '*', 'x-ratelimit-remaining': '1',
    'set-cookie': ['a=1', 'b=2'], etag: 'absent' })
  const security = new Headers({ 'X-Frame-Options': 'SAMEORIGIN', ETag: 'W/"123"' })
  assert.deepEqual(selectedHeaders(security), { 'x-frame-options': 'SAMEORIGIN', etag: 'weak' })
  security.set('etag', '"456"')
  assert.equal(selectedHeaders(security).etag, 'strong')
  const step = { name: 'cors', requests: [{}], responses: [{ status: 200, headers }], rows: [], messages: {} }
  wire.delete('access-control-allow-origin')
  const actual = { responses: [{ status: 200, headers: selectedHeaders(wire) }], rows: [], messages: {} }
  const compare = new Comparator({}, [])
  assert.deepEqual((await compare.compare(step, actual)).map(d => d.path),
    ['/cors/responses/0/headers/access-control-allow-origin'])
}

async function credentialChecks() {
  const actor = { id: randomUUID(), accountId: randomUUID(), username: 'Test' }
  const sha = value => createHash('sha256').update(value).digest('hex')
  const make = async () => {
    const refreshToken = token(actor, { jti: randomUUID() })
    return {
      responses: [{ status: 200, json: { accessToken: token(actor), refreshToken } }], messages: {},
      rows: [
        { table: 'accounts', before: null, after: { id: actor.accountId, password_hash: await bcrypt.hash(password, 4) } },
        { table: 'refresh_tokens', before: null, after: { id: 1, token_hash: sha(refreshToken) } },
      ],
    }
  }
  const step = { name: 'login', requests: [{ body: { password } }], ...await make() }
  const paths = async actual => (await new Comparator({}, step.rows.map(r => ({ name: r.table, keys: ['id'] })))
    .compare(step, actual)).map(d => d.path)
  const actual = await make()
  assert.deepEqual(await paths(actual), [])
  const badSignature = structuredClone(actual)
  badSignature.responses[0].json.accessToken = jwt.sign(jwt.decode(token(actor)), 'another-test-key')
  assert.deepEqual(await paths(badSignature), ['/login/responses/0/json/accessToken'])
  const badPassword = structuredClone(actual)
  badPassword.rows[0].after.password_hash = await bcrypt.hash('different', 4)
  assert.deepEqual(await paths(badPassword), ['/login/rows/0/after/password_hash'])
  actual.rows[1].after.token_hash = sha('different')
  assert.deepEqual(await paths(actual), ['/login/rows/1/after/token_hash'])
}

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

  // The changed items of a reply have no order. Everything else about them counts, and so does the order of other lists.
  const reply = (json, rows = []) => ({ responses: [{ status: 200, json }], messages: {}, rows })
  const replies = (comparator, a, b) => comparator.compare({ name: 'items', requests: [{}], ...a }, b)
  const paths = async (a, b) => (await replies(new Comparator({ known: [id, other] }, []), reply(a), reply(b)))
    .map(d => d.path.replace('/items/responses/0/json/', ''))
  const [sword, plank] = [{ id, quantity: 1 }, { id: other, quantity: 2 }]
  for (const list of ['inventoryAdded', 'inventoryUpdated']) {
    const seen = (before, after) => paths({ stateUpdates: { [list]: before } }, { stateUpdates: { [list]: after } })
    const at = 'stateUpdates/' + list
    assert.deepEqual(await seen([sword, plank], [plank, sword]), [])
    assert.deepEqual(await seen([sword, { ...sword, id: other }], [{ ...sword, id: other }, sword]), [])
    assert.deepEqual(await seen([sword, plank], [{ ...plank, quantity: 3 }, sword]), [at + '/1/quantity'])
    assert.deepEqual(await seen([sword, plank], [sword]), [at + '/1'])
    assert.deepEqual(await seen([sword, plank], [plank, sword, plank]), [at + '/2'])
    assert.deepEqual(await seen([sword, plank], [{ ...sword, quantity: 2 }, { ...plank, quantity: 1 }]),
      [at + '/0/id', at + '/1/id'])
  }
  assert.equal((await paths({ inventory: [sword, plank] }, { inventory: [plank, sword] })).length, 4)
  // A log in the database repeats such a list, and its order counts as little there.
  const log = (...inventoryAdded) => reply({}, [{ table: 'logs', before: null, after: { id: third, result: { inventoryAdded } } }])
  const logs = (a, b) => replies(new Comparator({ known: [id, other, third] }, [{ name: 'logs', keys: ['id'] }]), a, b)
  assert.deepEqual(await logs(log(sword, plank), log(plank, sword)), [])
  assert.equal((await logs(log(sword, plank), log({ ...plank, quantity: 3 }, sword))).length, 1)
  // A name that the candidate gave to an item in an earlier step counts as known, too.
  const renamed = new Comparator({}, [{ name: 'items', keys: ['id'] }])
  const fourth = '00000000-0000-4000-8000-000000000004'
  const pair = (...ids) => ({ inventoryUpdated: ids.map(id => ({ id, quantity: 1 })) })
  const made = (...ids) => ids.map((id, slot) => ({ table: 'items', before: null, after: { id, slot } }))
  assert.deepEqual(await replies(renamed, reply(pair(id, other), made(id, other)), reply(pair(fourth, third), made(fourth, third))), [])
  assert.deepEqual(await replies(renamed, reply(pair(id, other)), reply(pair(third, fourth))), [])
}

// A request takes the same way as one of a server: through the names and the certificate of this run.
async function standIns() {
  const clients = { messages: {} }
  deliverTo(clients)
  const session = 'https://api.stripe.com/v1/checkout/sessions/cs_1'
  prepareReplies([
    { to: 'stripe', route: 'GET /v1/checkout/sessions/cs_1', status: 200, body: { id: 'cs_1' } },
    { to: 'stripe', route: 'GET /v1/checkout/sessions/cs_1' },
  ])
  assert.deepEqual(await (await fetch(session)).json(), { id: 'cs_1' })
  await assert.rejects(fetch(session), /fetch failed/)
  assert.equal((await fetch(session)).status, 404)
  assert.equal((await fetch(subscription('phone', 410).endpoint, { method: 'POST', body: 'x' })).status, 410)
  assert.equal(clients.messages['outside:stripe'].length, 3)
  assert.equal(clients.messages['outside:push'].length, 1)
  // Discord gets JSON. A message that the stand-in cannot read breaks the connection and does not pass unnoticed.
  await assert.rejects(fetch('https://discord.example.invalid/api/webhooks/1/x', { method: 'POST', body: 'x' }), /fetch failed/)
  assert.equal(clients.messages['outside:error'].length, 1)

  const reply = code => ({ responses: [{ status: 201, json: { code, expiresAt: '2026-06-17T12:15:00.000Z' } }], messages: {}, rows: [] })
  const code = { name: 'code', requests: [{}], ...reply('ABCD1234') }
  const compare = new Comparator({}, [])
  assert.deepEqual(await compare.compare(code, reply('WXYZ9876')), [])
  assert.deepEqual(compare.materialize({ code: 'ABCD1234' }), { code: 'WXYZ9876' })
  assert.equal((await new Comparator({}, []).compare(code, reply('short'))).length, 1)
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
    await assert.rejects(clients.connect('invalid'), /denied/)
    clients.lenient = true
    clients.messages = {}
    await clients.connect('invalid')
    assert.deepEqual(clients.messages, { invalid: [['connect_error', 'denied']] })
  } finally {
    clients.close()
    await io.close()
  }
}

// A server under test may keep tables of its own. A reset empties them, in an external database
// only those in the schema rattle. An external replay refuses to start while these hold rows.
async function ownTables(store, initial) {
  const { db } = store
  const schemas = ['rattle', 'elsewhere']
  for (const name of schemas) await db.$executeRawUnsafe(`CREATE SCHEMA ${name} CREATE TABLE kept (n int)`)
  const fill = () => db.$executeRawUnsafe(
    'WITH own AS (INSERT INTO rattle.kept VALUES (1)) INSERT INTO elsewhere.kept VALUES (1)')
  const rows = async () => (await db.$queryRawUnsafe(`SELECT (SELECT count(*)::int FROM rattle.kept) AS rattle,
    (SELECT count(*)::int FROM elsewhere.kept) AS elsewhere`))[0]
  const external = await database(process.env.DATABASE_URL, true)
  try {
    await fill()
    await store.reset(initial)
    assert.deepEqual(await rows(), { rattle: 0, elsewhere: 0 })
    await fill()
    const refused = spawnSync(process.execPath, ['reference/run.mjs', 'replay', 'journey', '--url', original,
      '--database', process.env.DATABASE_URL, '--redis', process.env.REDIS_URL], { encoding: 'utf8' })
    assert.equal(refused.status, 2)
    assert.match(refused.stderr, /refusing to delete those in "rattle"\."kept"/)
    await external.reset(initial)
    assert.deepEqual(await rows(), { rattle: 0, elsewhere: 1 })
  } finally {
    await external.db.$disconnect()
    for (const name of schemas) await db.$executeRawUnsafe(`DROP SCHEMA ${name} CASCADE`)
  }
}

// A thread that computes its waiting time from the fixed clock never sleeps. Redis must be
// idle after it has given memory back, or it takes a processor from the server under test.
async function quietRedis(redis) {
  const used = async () => (await redis.info('cpu')).match(/(?<=^used_cpu_(user|sys):).+/gm)
    .reduce((sum, seconds) => sum + Number(seconds), 0)
  // Smaller than the blocks that the allocator returns at once, and together enough to wake its thread.
  for (let i = 0; i < 100; i++) await redis.set('filler' + i, Buffer.alloc(100_000))
  await redis.flushdb()
  const before = await used()
  await wait(1000)
  const seconds = await used() - before
  assert.ok(seconds < 0.5, 'Redis worked for ' + seconds + ' of 1 s without a request')
}

// The offline tests keep everybody in one thread, because a thread doesn't get their stubs.
async function threads(store, redis) {
  const folder = new URL('file:///tmp/people/')
  const stop = await serve()
  try {
    await benchmark({
      store, redis, base: original, external: true, selected: [], people: '3', pause: '0.2', seconds: '2', folder,
    })
  } finally {
    await stop()
  }
  const { trials: [trial] } = JSON.parse(readFileSync(new URL('external/3.json', folder)))
  assert.deepEqual([trial.threads, trial.sockets.connected, trial.sockets.disconnected], [1, 3, 0])
  // A slow answer near the end leaves clicks that nobody sends any more.
  assert.equal(trial.successes + (trial.statuses.unsent ?? 0), trial.requests)
  assert.ok(trial.successes > 15, 'only ' + trial.successes + ' answers')
  assert.ok(trial.busiestThread > 0 && trial.busiestThread < 1.1, 'a thread worked for ' + trial.busiestThread + ' of the time')
}

export async function selfTest(store, redis) {
  // Everything else is the same without the stand-ins and has its own run.
  if (enabled) return standIns()
  await checks()
  await boundaryChecks()
  await refusedConnection()
  await headerChecks()
  await credentialChecks()
  await sockets()
  await assert.rejects(benchmark({ selected: [], timeout: 300001 }), /timeout/)
  // PostgreSQL nextval is not rolled back. Even if there is no row to delete,
  // external-style fixture reset must restore the next spin number.
  const advance = "SELECT nextval(pg_get_serial_sequence('public.roulette_rounds','spin_number')) AS seq"
  await assert.rejects(store.db.$transaction(async tx => {
    await tx.$queryRawUnsafe(advance)
    throw Error('intentional rollback')
  }), /intentional rollback/)
  await store.apply([], { resetSpin: true })
  assert.equal((await store.db.$queryRawUnsafe(advance))[0].seq, 1n)
  const initial = await store.snapshot()
  const stop = await serve()
  try {
    await redis.flushdb()
    await proveTarget(store, redis, initial, (body, ip) =>
      http(original, request('database-proof', null, 'POST /auth/login', body, ip)), bcrypt.hash)
    assert.equal(await redis.dbsize(), 0)
    assert.deepEqual(await store.snapshot(), initial)
    assert.equal((await store.db.$queryRawUnsafe(advance))[0].seq, 2n)
  } finally {
    await stop()
  }
  await ownTables(store, initial)
  await quietRedis(redis)
  execFileSync(process.execPath, ['reference/test-clock.cjs'], { stdio: 'inherit' })
  const users = await prepare(store, 'journey')
  // A different primary key with a duplicate email hits a real secondary UNIQUE
  // constraint through the same raw statement as a rejected replay setup.
  const account = Object.values((await store.snapshot()).accounts)[0]
  const setup = [{ table: 'accounts', before: null, after: { ...account, id: randomUUID(), active_player_id: null } }]
  const collision = { name: 'duplicate', setup, requests: [{}], responses: [{}], rows: [], messages: {} }
  await assert.rejects(replaySteps({ suite: 'collision', steps: [collision], opening: {} },
    store, {}, { messages: {}, close() {} }), error => {
    assert.equal(error.cause.code, 'P2010')
    assert.equal(error.cause.meta.code, '23505')
    assert.match(error.cause.meta.message, /Key \(email\)=.*already exists/)
    assert.match(error.message, /collision\/duplicate: fixture rejected \(accounts\), 1 step not compared: P2010 23505 Key/)
    console.error('PASS:', error.message)
    return true
  })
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
  await threads(store, redis)
}
