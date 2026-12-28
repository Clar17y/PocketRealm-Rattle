// No database, network or package installation. Refuse actual client construction.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { createECDH } from 'node:crypto'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { createServer } from 'node:http'
import { registerHooks } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { test } from 'node:test'
import { gunzipSync } from 'node:zlib'
import {
  arrange, decrypt, deliverTo, prepareReplies, receive, sender, signed, subscription, unusedReplies,
} from './services.mjs'
import { checkDatabase, proveTarget } from './target.mjs'

const packages = new Set(['bcrypt', 'jsonwebtoken', 'socket.io', 'socket.io-client', '@prisma/client'])
const hooks = registerHooks({
  resolve(name, context, next) {
    if (!packages.has(name)) return next(name, context)
    const stub = 'export class PrismaClient {constructor(){throw Error("offline")}};' +
      'export const Server=null,io=(base,{auth})=>globalThis.connect(auth.token);' +
      'export default {sign(claims){return claims.playerId}}'
    return { shortCircuit: true, url: 'data:text/javascript,' + encodeURIComponent(stub) }
  },
})
const { boundaryChecks, headerChecks, refusedConnection } = await import('./test.mjs')
const { probeBank } = await import('./cases/versions.mjs')
const { record, recordCases, recordWithRetries, missedRace } = await import('./record.mjs')
const { replay, replayOpeningFailure, replaySteps } = await import('./replay.mjs')
const { applyRows } = await import('./storage.mjs')
const { observe } = await import('./observe.mjs')
const { benchmark } = await import('./bench.mjs')
const { crowd, plan, schedule, visit } = await import('./people.mjs')
const { connectedPlayers } = await import('./traffic.mjs')
hooks.deregister()

test('late rows and events before setup and at suite end', boundaryChecks)
test('a refused connection is a difference, and the next step is still compared', refusedConnection)
test('CORS, security headers and ETag kinds', headerChecks)

test('startup counts the whole suite and a broken recording cannot mask an earlier error', async () => {
  const cause = Error('original API exited at startup')
  const failure = replayOpeningFailure('recovery', 'server startup', cause)
  assert.match(failure.message, /recovery\/opening: server startup, 7 steps not compared: original API exited/)
  assert.equal(failure.cause, cause)
  const setup = Error('database reset failed')
  const missing = replayOpeningFailure('absent', 'suite setup', setup)
  assert.match(missing.message, /absent\/opening: suite setup, unknown steps not compared: database reset failed/)
  assert.equal(missing.cause, setup)
  await assert.rejects(replay('absent', {}, {}, '', {}), /absent\/opening: recording load, unknown steps not compared: ENOENT/)
})

test('a rejected fixture identifies the SQLSTATE and setup tables and counts all uncompared steps', async () => {
  let sent = 0
  const clients = { messages: {}, close() {}, async play() { sent++; return { status: 200 } } }
  const store = {
    tables: [], snapshot: async () => ({}),
    async apply() {
      throw Object.assign(Error('Raw query failed'), {
        code: 'P2010', meta: { code: '23505', message: 'Key (name)=(Shared) already exists.' },
      })
    },
  }
  const steps = ['first', 'collision', 'last'].map(name => ({
    name, requests: [{}], responses: [{ status: 200 }], messages: {}, rows: [],
  }))
  steps[1].setup = [{ table: 'guilds' }, { table: 'guild_members' }, { table: 'guild_members' }]
  await assert.rejects(replaySteps({ suite: 'craft', steps, opening: {} }, store, {}, clients),
    /craft\/collision: fixture rejected \(guilds, guild_members\), 2 steps not compared: P2010 23505 Key .*already exists/)
  assert.equal(sent, 1)
})

test('concurrency fixture failures escape lenient replay', async () => {
  const clients = { messages: {}, lenient: true, close() {} }
  const db = { async $transaction() { throw Error('observer unavailable') } }
  const store = { tables: [], snapshot: async () => ({}), db }
  for (const request of [{ bankWriters: { clients: 4, playerId: 'a'.repeat(36) } }, { interleave: {} }]) {
    const step = { name: 'probe', requests: [request], responses: [{}], messages: {}, rows: [] }
    await assert.rejects(replaySteps({ suite: 'race', steps: [step], opening: {} }, store, {}, clients),
      /race\/probe: observation.*1 step not compared: observer unavailable/)
  }
})

test('snapshot failures count the opening and final boundary correctly', async () => {
  const step = { name: 'fight', requests: [{}], responses: [{ status: 200 }], rows: [], messages: {} }
  const clients = { messages: {}, close() {}, async play() { return { status: 200 } } }
  const run = snapshot => replaySteps({ suite: 'solo', steps: [step], opening: {} }, { tables: [], snapshot }, {}, clients)
  const unavailable = () => { throw Error('snapshot failed') }
  await assert.rejects(run(unavailable), /solo\/opening: opening, 1 step not compared: snapshot failed/)
  let reads = 0
  // Initial, pre-request, then two snapshots for a quiet response.
  await assert.rejects(run(() => ++reads > 4 ? unavailable() : {}),
    /solo\/fight: final boundary, 0 steps not compared: snapshot failed/)
})

test('a cache failure stops before the current request', async () => {
  const clients = { messages: {}, lenient: true, close() {}, play: assert.fail }
  const store = { tables: [], snapshot: async () => ({}) }
  const steps = ['bet', 'next'].map(name => ({ name, requests: [{}], responses: [{}], rows: [], messages: {} }))
  steps[0].cacheSetup = [{ key: 'roulette:current_round', value: {} }]
  const redis = { async set() { throw Error('cache unavailable') } }
  await assert.rejects(replaySteps({ suite: 'closed', steps, opening: {} }, store, {}, clients, redis),
    /closed\/bet: cache setup, 2 steps not compared: cache unavailable/)
})

test('rows written while the first sockets connect are differences and stop a recording', async () => {
  function connecting() {
    let state = {}
    const store = { db: { $extends: () => ({}) }, tables: [{ name: 'players', keys: ['id'] }], snapshot: async () => state }
    const clients = {
      messages: {}, close() {}, play: async () => ({ status: 200, headers: {} }),
      connect() { state = { players: { '[1]': { id: 1, gold: 5 } } } },
    }
    return [store, clients]
  }
  const users = { a: { id: 'a'.repeat(36) } }
  const step = { name: 'first', requests: [{ url: '/player' }], responses: [{ status: 200, headers: {} }], rows: [], messages: {} }
  const [store, clients] = connecting()
  const errors = await replaySteps({ suite: 'delayed', steps: [step], opening: {} }, store, users, clients)
  assert.deepEqual(errors.map(d => [d.path, d.primaryKey]), [['/opening/late/rows/0', { id: 1 }]])
  const [other, sockets] = connecting()
  await assert.rejects(recordCases('delayed', other, users, null, sockets, () => assert.fail('the cases ran after a write')),
    /delayed\/opening: late change in players key {"id":1}/)
})

test('the first messages may arrive late, but not changed', async () => {
  const users = { a: { id: 'a'.repeat(36) } }
  const step = { name: 'first', requests: [{ url: '/player' }], responses: [{ status: 200, headers: {} }], rows: [], messages: {} }
  const run = online => {
    const clients = {
      messages: {}, close() {}, play: async () => ({ status: 200, headers: {} }),
      connect() { setTimeout(() => { clients.messages.a = [['chat:presence', online]] }, 1500) },
    }
    return replaySteps({ suite: 'slow', steps: [step], opening: { a: [['chat:presence', 4]] } },
      { tables: [], snapshot: async () => ({}) }, users, clients)
  }
  const [equal, changed] = await Promise.all([run(4), run(5)])
  assert.deepEqual(equal, [])
  assert.deepEqual(changed.map(d => [d.case, d.path, d.actual]), [['opening', '/connect/a/0/1', 5]])
})

test('a snapshot after cache-only setup is a fixture observation', async () => {
  const clients = { messages: {}, close() {}, play: assert.fail }
  let ready = false
  const redis = { async set() { ready = true } }
  const store = { tables: [], snapshot() { if (ready) throw Error('snapshot failed'); return {} } }
  const step = { name: 'bet', requests: [{}], responses: [{}], cacheSetup: [{ key: 'roulette:current_round', value: {} }] }
  await assert.rejects(replaySteps({ suite: 'closed', steps: [step], opening: {} }, store, {}, clients, redis),
    /closed\/bet: fixture observation, 1 step not compared: snapshot failed/)
})

test('a missing bank aborts replay but a client failure under writers is a difference', async () => {
  let missing = true, sent = 0
  const db = {
    async $transaction(run) { return run({ async $executeRawUnsafe() {} }) },
    async $queryRawUnsafe() { return [{ n: 4 }] },
    async $executeRawUnsafe() {
      if (missing) throw Object.assign(Error('writer failed'), {
        code: 'P2010', meta: { code: 'P0001', message: 'missing turn bank in contention fixture' },
      })
    },
  }
  const clients = { messages: {}, lenient: true, close() {}, async play() {
    if (++sent === 1) throw Error('disconnected')
    return { status: 200 }
  } }
  const store = { tables: [], db, snapshot: async () => ({}) }
  const steps = ['contended', 'later'].map(name => ({
    name, requests: [{}], responses: [{ status: 200 }], rows: [], messages: {},
  }))
  steps[0].requests[0].bankWriters = { clients: 4, playerId: 'a'.repeat(36) }
  const run = () => replaySteps({ suite: 'versions', steps, opening: {} }, store, {}, clients)
  await assert.rejects(run(), /versions\/contended: observation \(turn_banks\), 2 steps not compared: P2010 P0001 missing turn bank/)
  missing = false
  sent = 0
  const differences = await run()
  assert.equal(sent, 2)
  assert.ok(differences.some(d => d.path === '/contended/responses/0/transportError' && d.actual === 'disconnected'))
})

test('recording retries a missed race from the start, with a bound and no retry for setup errors', async () => {
  let runs = 0
  const attempt = async () => {
    const store = { tables: [], snapshot: async () => ({}), db: {
      $extends() {},
      async $transaction(run) { return run({ async $executeRawUnsafe() {} }) },
      async $queryRawUnsafe() { return [{ n: 4 }] },
      async $executeRawUnsafe() {},
    } }
    const clients = { messages: {}, async connect() {}, close() {}, async play() {
      return ++runs === 1 ? { status: 200 } : { status: 409, json: { error: { code: 'TURN_STATE_CHANGED' } } }
    } }
    return recordCases('spar', store, { a: { id: 'a'.repeat(36) } }, null, clients,
      ({ refuse }) => refuse(409, 'TURN_STATE_CHANGED', 'spar', 'a', 'POST /spar', {}, { contend: true }))
  }
  const result = await recordWithRetries('spar', attempt)
  assert.equal(runs, 2)
  assert.equal(result.steps.length, 1)
  assert.equal(result.steps[0].responses[0].status, 409)
  runs = 0
  await assert.rejects(recordWithRetries('rooms', () => { runs++; missedRace('lost') }), /lost/)
  assert.equal(runs, 12)
  await assert.rejects(recordWithRetries('rooms', () => { runs++; throw Error('setup') }), /setup/)
  assert.equal(runs, 13)
})

test('failed source recordings cannot silently supply either set of bank probes', async () => {
  for (const suite of ['versions', 'versions-missing'])
    await assert.rejects(record(suite, null, {}, null, new Set(['boss'])), /source suite failed: boss/)
})

test('only the Arena challenge can retry a post-debit 500 before reaching its conflict', async () => {
  const calls = []
  const restore = () => calls.push('restore')
  const error = { status: 500, json: { error: { code: 'INTERNAL_ERROR' } } }
  const conflict = { status: 409, json: { error: { code: 'TURN_STATE_CHANGED' } } }
  await probeBank('arena', 'POST /pvp/challenge', restore, name => {
    calls.push(name)
    return name === 'arena' ? error : conflict
  })
  assert.deepEqual(calls, ['restore', 'arena', 'restore', 'arena-retry-2'])
  await assert.rejects(probeBank('other', 'POST /pvp/scout', restore, () => error), /other: 500 INTERNAL_ERROR/)
  await assert.rejects(probeBank('arena', 'POST /pvp/challenge', restore, () => error), /arena-retry-12/)
})

test('bank probes report an unexpected guild before restoring the next fixture', async () => {
  let state = {}
  const tables = [{ name: 'guilds', keys: ['id'] }]
  const guild = id => ({ table: 'guilds', before: null, after: { id, name: 'Shared' } })
  const store = {
    tables, snapshot: async () => state,
    async apply(rows) {
      const before = state
      state = structuredClone(before)
      applyRows(state, tables, rows)
      assert.deepEqual(Object.values(state.guilds), [guild(2).after])
      return { before, after: state }
    },
  }
  const clients = {
    messages: {}, close() {},
    async play(req) {
      if (req.url === '/create') {
        state = { guilds: { '[1]': guild(1).after } }
        return { status: 201 }
      }
      return { status: 409 }
    },
  }
  const steps = ['create', 'contribute'].map(name => ({
    name, requests: [{ url: '/' + name }], responses: [{ status: 409 }], messages: {}, rows: [],
  }))
  steps[1].setup = [guild(2)]
  const errors = await replaySteps({ suite: 'versions', steps, opening: {} }, store, {}, clients)
  assert.deepEqual(errors.map(d => d.path), ['/create/responses/0/status', '/create/rows/0'])
})

test('a refusal must match both status and error code before recording', async () => {
  const store = { tables: [], snapshot: async () => ({}), db: { $extends() {} } }
  const clients = { messages: {}, close() {}, async play() {
    return { status: 403, json: { error: { code: 'INSUFFICIENT_ROLE' } } }
  } }
  const record = (status, code) => recordCases('guild', store, {}, null, clients, ({ refuse }) =>
    refuse(status, code, 'upgrade', 'a', 'POST /guild/1/upgrades/activate'))
  await assert.rejects(record(400, 'INSUFFICIENT_ROLE'), /expected 400 INSUFFICIENT_ROLE, got 403 INSUFFICIENT_ROLE/)
  await assert.rejects(record(403, 'NOT_LEADER'), /expected 403 NOT_LEADER, got 403 INSUFFICIENT_ROLE/)
})

test('a server write between two fixture writes cannot become setup', async () => {
  let state = {}, updates = 0
  const clients = { messages: {}, close() {}, async play() { return { status: 200 } } }
  const store = {
    tables: [{ name: 'players', keys: ['id'] }],
    snapshot: async () => state,
    db: {
      $extends({ query }) {
        return { player: { update: args => query.$allModels.$allOperations({
          model: 'Player', operation: 'update', args,
        }) } }
      },
    },
    async fixture(change, guard) {
      guard(state)
      await change({ player: { update(gold) {
        ++updates
        state = { players: { '[1]': { id: 1, gold } } }
      } } })
      return { after: state }
    },
  }
  await assert.rejects(recordCases('fixtures', store, {}, null, clients, async ({ call, db }) => {
    await call('play', null, 'GET /player')
    await db.player.update(100)
    state = { players: { '[1]': { id: 1, gold: 75 } } }
    await db.player.update(200)
  }), /fixtures\/play: late change in players key {"id":1}/)
  assert.equal(updates, 1)
})

// A benchmark without a lab. `answer` decides about every request, and `calls` lists what happens.
async function bench(t, answer = () => 200) {
  const calls = []
  const store = {
    async reset() { calls.push('load') }, async apply() {},
    db: { async $executeRawUnsafe(sql) { calls.push(sql) }, async $disconnect() { calls.push('leave') } },
  }
  let visits = 1, cpuUs = 0
  const redis = {
    async flushdb() { calls.push('flush') },
    async info() { return 'total_connections_received:' + visits + '\r\n' },
  }
  const lab = {
    servers: { original: { commit: '4b' }, candidate: { sha256: 'c4' } },
    async plan() { calls.push('plan'); return { servers: lab.servers, storage: { kind: 'disk' } } },
    async start(name) { calls.push(name); visits += name === 'original'; return {} },
    async use() {
      calls.push('use')
      cpuUs += 1500
      return Object.fromEntries(['server', 'redis'].map(name => [name, { cpuUs, memoryBytes: 3 * 2 ** 20 }]))
    },
    async stop() { calls.push('stop'); return 'stopped' },
    close() { calls.push('close') },
  }
  const server = createServer((req, res) => {
    res.statusCode = answer(req)
    res.end(JSON.stringify({ player: { id: req.headers.authorization.slice(7) } }))
  })
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  const dir = mkdtempSync(join(tmpdir(), 'bench-'))
  t.after(() => {
    server.close()
    server.closeAllConnections()
    rmSync(dir, { recursive: true })
  })
  const file = name => readFileSync(join(dir, name))
  return {
    calls, lab,
    run: options => benchmark({
      store, redis, lab, early: 10, selected: ['1'], base: 'http://127.0.0.1:' + server.address().port,
      folder: pathToFileURL(dir + '/'), ...options,
    }),
    report: name => JSON.parse(file(name + '.json')),
    samples: name => JSON.parse(gunzipSync(file(name + '.samples.json.gz'))),
  }
}

test('a benchmark loads its data once and then measures the servers in turns', async t => {
  let sent = 0
  const { calls, lab, run, report, samples } = await bench(t, () => ++sent === 5 ? 500 : 200)
  await run()
  const round = ['original', 'candidate'].flatMap(name => ['flush', name, 'use', 'use', 'stop'])
  assert.deepEqual(calls, ['plan', 'load', 'VACUUM ANALYZE', 'leave', ...round, ...round, ...round, 'close'])
  const plan = report('run')
  for (const [name, turns] of [['original', [1, 3, 5]], ['candidate', [2, 4, 6]]]) {
    const { run, server, players, trials, combined, broken } = report(name + '/1')
    assert.deepEqual([run, server, players, broken], [plan.run, name, 1, undefined])
    assert.deepEqual(trials.map(t => t.turn), turns)
    assert.ok(trials.every(t => t.busiestThread >= 0))
    assert.deepEqual([combined.requests, combined.successes], [36, 36])
    // Redis counts for the server that connects to it, and only what the timed part used.
    const part = { cpuMs: 1.5, memoryMiB: 3 }
    for (const trial of trials) assert.deepEqual(trial.use, { server: part, redis: name === 'original' ? part : null })
    assert.deepEqual(samples(name + '/1').map(({ position }) => position), Array(3).fill([...Array(12).keys()]))
  }
  // Ten more players come before the timer, and the measured one reads its profile once. Whoever gets
  // a 500 before the timer asks again.
  assert.equal(sent, 6 * (10 * 12 + 1 + 12) + 1)
  // An external server works on the loaded rows themselves, so every trial loads them again.
  calls.length = 0
  lab.servers = { external: {} }
  lab.use = async () => {}
  await run({ external: true })
  assert.deepEqual(calls, ['plan', ...Array(3).fill(['load', 'flush', 'external', 'stop']).flat(), 'close'])
  assert.deepEqual(report('external/1').trials.map(t => t.turn), [1, 2, 3])
})

test('a benchmark writes down its plan before the first trial', async t => {
  const { lab, run, report } = await bench(t)
  lab.start = async () => { throw Error('Docker has gone') }
  async function planned(options) {
    await assert.rejects(run(options), /Docker has gone/)
    return report('run')
  }
  const { run: number, client, ...plan } = await planned({ selected: ['1', '10', '100'], live: true, timeout: '9' })
  assert.match(number, /^[0-9a-f-]{36}$/)
  assert.deepEqual(Object.keys(client), ['cpu', 'logicalCpus', 'memoryGiB', 'os', 'node'])
  const [first, second] = [['original', 'candidate'], ['candidate', 'original']]
  assert.deepEqual(plan, {
    steps: [{ size: 1, order: first }, { size: 10, order: second }, { size: 100, order: first }],
    players: { timeoutMs: 9, live: true, trials: 3, warmUpPlayers: 10 },
    servers: lab.servers, storage: { kind: 'disk' },
  })
  const people = await planned({ selected: [], people: '20,100', reverse: true })
  assert.notEqual(people.run, number)
  assert.deepEqual(people.steps, [{ size: 20, order: second }, { size: 100, order: first }])
  assert.deepEqual(people.people, {
    pauseMs: 5000, warmMs: 10000, measuredMs: 60000, timeoutMs: 10000, live: true, trials: 1, warmUpPlayers: 10,
  })
  for (const selected of [['2'], ['10', '1'], ['10', '10']])
    await assert.rejects(run({ selected }), /expected 1, 10, 100 or 1000 in rising order/)
})

test('a server that breaks down leaves a record, and the other one goes on in its turn', async t => {
  const { calls, lab, run, report, samples } = await bench(t)
  const { start } = lab
  lab.start = async name => {
    await start(name)
    return name === 'original' && calls.filter(call => call === name).length === 2 ? { broken: 'never ready' } : {}
  }
  await run({ selected: ['1', '10'], reverse: true })
  const names = calls.filter(call => ['load', 'original', 'candidate'].includes(call))
  assert.deepEqual(names, ['load', 'candidate', 'original', 'candidate', 'original', 'candidate', 'load', ...Array(3).fill('candidate')])
  const { broken, trials, combined } = report('original/1')
  assert.deepEqual([broken, trials.map(t => t.turn), combined.requests], ['never ready', [2], 12])
  assert.equal(samples('original/1').length, 1)
  assert.throws(() => report('original/10'), /ENOENT/)
  // In the second step the original would have gone first.
  assert.deepEqual([1, 10].map(n => report('candidate/' + n).trials.map(t => t.turn)), [[1, 3, 5], [2, 4, 6]])
})

test('a record says why a server broke down, and a fault of the lab is no breakdown', async t => {
  let sent = 0, good = 0
  const { calls, lab, run, report, samples } = await bench(t, () => sent++ < good ? 200 : 403)
  lab.servers = { original: {} }
  await run()
  assert.deepEqual([report('original/1').broken, report('original/1').trials, samples('original/1')],
    ['a player before the measurement failed at GET /api/v1/player with 403:error', [], []])
  sent = 0, good = 10 * 12
  await run()
  assert.equal(report('original/1').broken, 'the first GET /api/v1/player of somebody failed with 403:error')
  sent = 0, good = 10 * 12 + 1
  await run()
  assert.equal(report('original/1').broken, 'it answered none of 12 requests with 200')
  // The server ends during the measurement, so nobody can read its counters, but the samples stay.
  sent = 0
  Object.assign(lab, { use: async () => null, stop: async () => ({ broken: 'the server exited' }) })
  await run()
  const { broken, trials: [{ use, statuses }] } = report('original/1')
  assert.deepEqual([broken, use, statuses], ['the server exited', undefined, { '403:error': 12 }])
  assert.equal(samples('original/1')[0].code.length, 12)
  calls.length = 0
  lab.start = async () => { throw Error('Docker has gone') }
  await assert.rejects(run(), /Docker has gone/)
  assert.equal(calls.at(-1), 'close')
})

test('people start apart, click every two to eight seconds and have a page that asks by itself', () => {
  const settings = { pauseMs: 5000, warmMs: 10000, measuredMs: 290000 }
  const plans = Array.from({ length: 1000 }, (_, i) => plan(i, settings))
  assert.deepEqual(plan(7, settings), plans[7])
  for (let tenth = 0; tenth < 10; tenth++) {
    const begin = plans.filter(({ clicks }) => Math.floor(clicks[0] / 500) === tenth).length
    assert.ok(begin > 60 && begin < 140, begin + ' of 1000 people begin in the same half second')
  }
  const pauses = plans.flatMap(({ clicks }) => clicks.slice(1).map((at, i) => at - clicks[i])).sort((a, b) => a - b)
  assert.ok(pauses[0] >= 2000 && pauses.at(-1) <= 8000)
  assert.ok(Math.abs(pauses.reduce((a, b) => a + b) / pauses.length - 5000) < 50)
  // Five minutes hold five of the one interval and one of the other, at another moment for each page.
  const count = {}
  for (const { asks } of plans) for (const [, path] of asks) count[path] = (count[path] ?? 0) + 1
  assert.deepEqual(count, {
    '/turns': 5000, '/hp': 5000, '/resources': 5000, '/achievements/unclaimed-count': 5000,
    '/pvp/notifications/count': 1000, '/friends/requests/incoming': 1000, '/friends/mail/unread-count': 1000,
  })
  const early = plans.filter(({ asks }) => asks.some(([at, path]) => path === '/turns' && at < 30000)).length
  assert.ok(early > 440 && early < 560, early + ' of 1000 pages ask in the first half of a minute')
})

test('people need rising numbers, and nobody may reach the limit for one address', () => {
  assert.deepEqual(schedule({ people: '20,100', timeoutMs: 9 }),
    { steps: [20, 100], settings: { pauseMs: 5000, warmMs: 10000, measuredMs: 60000, timeoutMs: 9 } })
  for (const people of ['', '0', '1.5', '100,20', '20,20', '20,x', '10001'])
    assert.throws(() => schedule({ people }), /rising numbers/)
  for (const options of [{ pause: '0' }, { pause: '61' }, { seconds: '0' }, { seconds: 'x' }])
    assert.throws(() => schedule({ people: '1', ...options }), /--pause expects/)
  assert.throws(() => schedule({ people: '1', seconds: '900' }), /refuse more than 120 from one address/)
})

test('people click on while others wait, repeat what failed and share the threads', async t => {
  const seen = {}, sockets = {}
  globalThis.connect = id => sockets[id] = {
    connected: true, onAny() {}, disconnect() {}, once(event, done) { if (event === 'connect') done() },
  }
  const server = createServer((req, res) => {
    const id = req.headers.authorization.slice(7)
    const route = req.url.slice('/api/v1'.length)
    const clicks = seen[id] ??= []
    clicks.push(route)
    // The first person hears once that the server is busy. The second never gets an answer to a travel.
    const travels = clicks.filter(url => url === '/travel').length
    if (id === '0' && route === '/travel' && travels === 1) {
      res.statusCode = 503
      return res.end('{"code":"BUSY"}')
    }
    if (id !== '1' || route !== '/travel') res.end(JSON.stringify({ player: { id } }))
  })
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  t.after(() => {
    server.close()
    server.closeAllConnections()
    delete globalThis.connect
  })
  const settings = { pauseMs: 100, warmMs: 200, measuredMs: 1500, timeoutMs: 700 }
  const request = (method, path) => ({ method, url: '/api/v1' + path, headers: {} })
  const actors = ['0', '1', '2'].map(id => ({
    id, jwt: id, ip: '10.0.0.' + id, warm: request('GET', '/player'),
    trace: [request('POST', '/travel'), request('GET', '/turns')],
  }))
  const parts = []
  async function open(data) {
    const signedIn = Promise.withResolvers(), started = Promise.withResolvers()
    const result = visit(data, () => {
      signedIn.resolve()
      return started.promise
    })
    await signedIn.promise
    parts.push(data.people.map(person => person.id))
    return { visit(begin) { started.resolve(begin); return result }, close() {} }
  }
  // One thread works for 60% of the measured time, and the other for 80%.
  const worked = [900_000, 1_200_000]
  t.mock.method(process, 'threadCpuUsage', before => before ?? { user: worked.shift(), system: 0 })
  let uses = 0, before
  const lab = { async use() {
    if (!uses++) {
      before = Object.values(seen).flat().length
      sockets[2].connected = false
    }
    return { server: { cpuUs: uses * 1000, memoryBytes: 2 ** 20 } }
  } }
  const { summary, samples } = await crowd('http://127.0.0.1:' + server.address().port, actors, settings, lab, open, 2)
  assert.deepEqual(parts, [['0', '1'], ['2']])
  assert.equal(summary.threads, 2)
  assert.ok(Math.abs(summary.busiestThread - 0.8) < 0.1, 'the busiest thread: ' + summary.busiestThread)
  assert.deepEqual(summary.use, { server: { cpuMs: 1, memoryMiB: 1 } })
  assert.ok(before > actors.length, 'the counters were read before the first click')
  assert.ok(summary.useMs > 1400, 'the counters were read ' + summary.useMs + ' ms apart')
  assert.deepEqual([summary.sockets.connected, summary.sockets.disconnected], [3, 1])
  // Every planned request counts, whether it was sent or not.
  const planned = actors.map((_, i) => plan(i, settings))
    .flatMap(({ clicks, asks }) => [...clicks, ...asks.map(([at]) => at)]).filter(at => at >= settings.warmMs)
  assert.equal(summary.requests, planned.length)
  assert.equal(Object.values(summary.statuses).reduce((a, b) => a + b), planned.length)
  assert.equal(summary.requestsPerSec, +(planned.length / 1.5).toFixed(2))
  assert.ok(samples.every(sample => sample.delay === null || sample.delay >= 0))
  const of = actor => samples.filter(sample => sample.actor === actor).sort((a, b) => a.wanted - b.wanted)
  const { TimeoutError: failed, unsent } = summary.statuses
  assert.ok(failed >= 1 && unsent >= 1 && summary.late > unsent)
  // Whoever clicks while an answer is still open waits for that one too, and an unsent request waits longest.
  assert.ok(of(1).some(sample => sample.late && sample.delay > 100 && sample.us < 700_000 + 100_000))
  assert.equal(summary.maxMs, Infinity)
  assert.deepEqual(new Set(of(1).filter(sample => sample.code !== '200').map(sample => sample.code)), new Set(['TimeoutError', 'unsent']))
  assert.ok(of(1).filter(sample => sample.code === 'unsent').every(sample => sample.late && sample.us === null))
  // Nobody waits for another person, and the same click follows a refusal.
  assert.ok(of(2).every(sample => sample.code === '200'))
  const codes = of(0).map(sample => sample.code), refused = codes.indexOf('503:BUSY')
  assert.equal(codes.filter(code => code !== '200').length, 1)
  assert.equal(of(0)[refused + 1].route, 'POST /api/v1/travel')
  assert.equal(of(0)[refused + 2].route, 'GET /api/v1/turns')
})

test('a server breaks down if it has no live connection for somebody or drops one too early', async t => {
  const sockets = {}
  const answers = {
    refused: ['connect_error', { message: 'websocket error', description: { message: 'Unexpected server response: 503' } }],
    closed: ['disconnect', 'transport close'],
    silent: [],
  }
  globalThis.connect = id => sockets[id] = {
    connected: !answers[id], onAny() {}, disconnect() {},
    once(event, done) {
      const [name, value] = answers[id] ?? ['connect']
      if (event === name) done(value)
    },
  }
  t.after(() => delete globalThis.connect)
  const people = (...ids) => ids.map(jwt => ({ jwt }))
  await assert.rejects(connectedPlayers('', people('1', 'refused', '2'), 500), {
    name: 'Breakdown', message: 'it had 502 live connections when one failed (Unexpected server response: 503)',
  })
  await assert.rejects(connectedPlayers('', people('1', 'closed')), {
    name: 'Breakdown', message: 'it had 1 live connections when one failed (transport close)',
  })
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const waiting = assert.rejects(connectedPlayers('', people('1', 'silent')), {
    name: 'Breakdown', message: 'it had 1 live connections when one failed (timeout)',
  })
  t.mock.timers.tick(20000)
  await waiting
  t.mock.timers.reset()
  const live = await connectedPlayers('', people('1', '2'))
  sockets[2].connected = false
  assert.throws(() => live.begin(), { name: 'Breakdown', message: 'it dropped 1 live connections before the measurement' })
})

test('the stand-in for push reads the examples of RFC 8291 and RFC 8292', () => {
  const bytes = text => Buffer.from(text, 'base64url')
  const pair = createECDH('prime256v1')
  pair.setPrivateKey(bytes('q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94'))
  const body = bytes('DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8w' +
    'EqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN')
  const keys = { pair, auth: bytes('BTBZMqHH6r4Tts7J_aSIgg') }
  assert.equal(decrypt(keys, body), 'When I grow up, I want to be a watermelon')
  body[body.length - 1] ^= 1
  assert.throws(() => decrypt(keys, body), /authenticate/)

  const token = 'eyJ0eXAiOiJKV1QiLCJhbGciOiJFUzI1NiJ9.eyJhdWQiOiJodHRwczovL3B1c2guZXhhbXBsZS5uZXQiLCJleHAiOjE0NTM1MjM3Njgs' +
    'InN1YiI6Im1haWx0bzpwdXNoQGV4YW1wbGUuY29tIn0'
  const signature = 'i3CYb7t4xfxCDquptFOepC9GAu_HLGkMlMuCGSK2rpiUfnK9ojFwDXb1JrErtmysazNjjvW2L9OkSSHzvoD1oA'
  const key = 'BA1Hxzyi1RUM1b5wjxsn7nGxAszw2u61m164i3MrAIxHF6YK5h4SDYic-dRuU_RCPCfA5aq9ojSwk5Y2EmClBPs'
  assert.deepEqual(sender(`vapid t=${token}.${signature}, k=${key}`), {
    key, header: { typ: 'JWT', alg: 'ES256' }, valid: true,
    claims: { aud: 'https://push.example.net', exp: 1453523768, sub: 'mailto:push@example.com' },
  })
  assert.equal(sender(`vapid t=${token}.${signature.replace('i3', 'i4')}, k=${key}`).valid, false)
  assert.deepEqual(sender('Bearer x'), { authorization: 'Bearer x' })
})

test('a stand-in keeps what it gets and answers as prepared, otherwise as usual', () => {
  const clients = { messages: {} }
  deliverTo(clients)
  const ask = (url, host, method = 'GET', body = '') => receive({ method, url, headers: { host } }, Buffer.from(body))
  const reply = { to: 'stripe', route: 'GET /v1/checkout/sessions/x', status: 200, body: { id: 'x' } }
  prepareReplies([reply])
  assert.equal(ask('/v1/checkout/sessions', 'api.stripe.com', 'POST', 'line_items[0][quantity]=1&mode=payment').status, 404)
  assert.deepEqual(unusedReplies(), [reply])
  assert.equal(ask('/v1/checkout/sessions/x', 'api.stripe.com:443'), reply)
  assert.deepEqual(unusedReplies(), [])
  assert.equal(ask('/v1/checkout/sessions/x', 'api.stripe.com').status, 404)
  assert.equal(ask('/api/webhooks/1/x', 'discord.example.invalid', 'POST', '{"content":"x"}').status, 204)
  assert.throws(() => ask('/', 'example.org'), /unknown service/)

  // The next step has a new inbox. Both messages are unreadable, and their order means nothing.
  const { messages } = clients
  clients.messages = {}
  for (const name of ['b', 'a']) {
    const { pathname, host } = new URL(subscription(name, 410).endpoint)
    assert.equal(ask(pathname, host, 'POST', 'no push message, only text').status, 410)
  }
  assert.deepEqual(arrange(clients.messages)['outside:push'].map(([route]) => route), ['POST /410/a', 'POST /410/b'])
  assert.ok(clients.messages['outside:push'].every(([, sent]) => sent.unreadable))
  assert.deepEqual(messages['outside:stripe'][0], ['POST /v1/checkout/sessions',
    { form: [['line_items[0][quantity]', '1'], ['mode', 'payment']] }])
  assert.deepEqual(messages['outside:discord'], [['POST /api/webhooks/1/x', { body: { content: 'x' } }]])
  assert.deepEqual(arrange({ a: [2, 1] }), { a: [2, 1] })

  const { raw, headers } = signed({ id: 'evt_1' }, { secret: 'whsec_x', at: 1781697600 })
  assert.equal(raw, '{"id":"evt_1"}')
  assert.equal(headers['stripe-signature'], 't=1781697600,v1=e939a33561957f962c80633bef552899295f4d60157d0f9ad0b9c5cb616801dd')
})

test('Stripe numbers keys by first use within each step and keeps duplicate fields in order', () => {
  const clients = { messages: {} }
  deliverTo(clients)
  const type = 'application/x-www-form-urlencoded'
  function step(...keys) {
    clients.messages = {}
    prepareReplies()
    for (const key of keys) {
      const headers = { host: 'api.stripe.com', 'content-type': type, 'idempotency-key': key }
      receive({ method: 'POST', url: '/v1/checkout/sessions', headers }, Buffer.from('z=first&a=two+words&z=last'))
    }
    return clients.messages['outside:stripe'].map(([, sent]) => sent)
  }
  const first = { type, idempotencyKey: 1, form: [['z', 'first'], ['a', 'two words'], ['z', 'last']] }
  const second = { ...first, idempotencyKey: 2 }
  assert.deepEqual(step('one', 'one'), [first, first])
  assert.deepEqual(step('one', 'two', 'one'), [first, second, first])
  assert.deepEqual(step('two', 'one'), [first, second])
})

test('only pushes and outside calls in a batch may arrive in either order', async () => {
  for (const count of [1, 2]) {
    const messages = { a: [2, 1], 'outside:stripe': [['z'], ['a']], 'outside:discord': [['z'], ['a']],
      'outside:push': [['z'], ['a']] }
    const clients = { messages, play: async () => ({}) }
    const { result } = await observe(clients, { snapshot: async () => ({}) }, Array(count).fill({}), {})
    const expected = count === 1 ? [['z'], ['a']] : [['a'], ['z']]
    assert.deepEqual(result.messages['outside:stripe'], expected)
    assert.deepEqual(result.messages['outside:discord'], expected)
    assert.deepEqual(result.messages['outside:push'], [['a'], ['z']])
    assert.deepEqual(result.messages.a, [2, 1])
  }
})

test('reject other database names before opening a client', () => {
  const prefix = 'postgresql://user@db:5432/'
  checkDatabase(prefix + 'pocketrealm_parity')
  for (const name of ['', 'staging', 'pocketrealm_parity2', 'other/../pocketrealm_parity',
    'pocketrealm_parity/', 'pocketrealm_parity?schema=other', 'pocketrealm_parity%2fother'])
    assert.throws(() => checkDatabase(prefix + name), /pocketrealm_parity/)
})

test('CLI rejects a foreign database or unknown suite with exit 2 before connecting', () => {
  const args = ['--url', 'http://test', '--redis', 'redis://cache', '--database', 'postgres://db/pocketrealm_parity']
  for (const [invalid, message] of [
    [['journey', '--database', 'postgres://db/foreign'], /pocketrealm_parity/],
    [['unknown'], /unknown suite/],
  ]) {
    const result = spawnSync(process.execPath,
      [fileURLToPath(new URL('./run.mjs', import.meta.url)), 'replay', ...invalid, ...args], { encoding: 'utf8' })
    assert.equal(result.status, 2)
    assert.match(result.stderr, message)
  }
})

for (const outcome of ['success', 'wrong server', 'lost reply', 'failed insert']) {
  test('restore the login probe after ' + outcome, async () => {
    const initial = { item_templates: { pack: {} } }
    let state = initial, sequence = [73n, true], keys = 0
    const store = {
      async snapshot() { return state },
      async reset(rows) { state = rows; sequence = [1n, false] },
      db: {
        async $queryRawUnsafe(sql, ...args) {
          if (sql.includes('setval')) sequence = args
          else return [{ last_value: sequence[0], is_called: sequence[1] }]
        },
        account: {
          async create({ data }) {
            state = { account: data }
            if (outcome === 'failed insert') throw Error(outcome)
          },
        },
      },
    }
    const redis = { async flushdb() { keys = 0 } }
    const hash = password => 'hash-' + password
    async function login(body, ip) {
      assert.equal(ip, '198.51.100.254')
      assert.equal(body.email, state.account.email)
      assert.equal(hash(body.password), state.account.passwordHash)
      state.refresh_tokens = [{}]
      keys++
      if (outcome === 'lost reply') throw Error(outcome)
      const player = state.account.players.create
      return { status: 200, json: { player: outcome === 'success' ? player : { ...player, id: 'other' } } }
    }
    const probe = proveTarget(store, redis, initial, login, hash)
    if (outcome === 'success') await probe
    else await assert.rejects(probe, outcome === 'wrong server' ? /refusing/ : new RegExp(outcome))
    assert.deepEqual(sequence, [73n, true])
    assert.deepEqual(state, initial)
    assert.equal(keys, 0)
  })
}
