// No database, network or package installation. Refuse actual client construction.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { createServer } from 'node:http'
import { registerHooks } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { test } from 'node:test'
import { checkDatabase, proveTarget } from './target.mjs'

const packages = new Set(['bcrypt', 'jsonwebtoken', 'socket.io', 'socket.io-client', '@prisma/client'])
const hooks = registerHooks({
  resolve(name, context, next) {
    if (!packages.has(name)) return next(name, context)
    const stub = 'export class PrismaClient {constructor(){throw Error("offline")}};' +
      'export const io=null,Server=null;export default {sign(claims){return claims.playerId}}'
    return { shortCircuit: true, url: 'data:text/javascript,' + encodeURIComponent(stub) }
  },
})
const { boundaryChecks, headerChecks, refusedConnection } = await import('./test.mjs')
const { probeBank } = await import('./cases/versions.mjs')
const { record, recordCases, recordWithRetries, missedRace } = await import('./record.mjs')
const { replay, replayOpeningFailure, replaySteps } = await import('./replay.mjs')
const { applyRows } = await import('./storage.mjs')
const { benchmark } = await import('./bench.mjs')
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

test('a benchmark loads its data once and then measures the servers in turns', async t => {
  let calls = [], sent = 0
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
    async start(name) { calls.push(name); visits += name === 'original'; return { server: { name } } },
    async use() {
      calls.push('use')
      cpuUs += 1500
      return Object.fromEntries(['server', 'redis'].map(name => [name, { cpuUs, memoryBytes: 3 * 2 ** 20 }]))
    },
    async stop() { calls.push('stop') },
    close() { calls.push('close') },
  }
  const server = createServer((req, res) => {
    sent++
    res.end(JSON.stringify({ player: { id: req.headers.authorization.slice(7) } }))
  })
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  const dir = mkdtempSync(join(tmpdir(), 'bench-'))
  t.after(() => {
    server.close()
    server.closeAllConnections()
    rmSync(dir, { recursive: true })
  })
  const run = servers => benchmark({
    store, redis, servers, lab, selected: ['1'], base: 'http://127.0.0.1:' + server.address().port,
    folder: pathToFileURL(dir + '/'),
  })
  const report = name => JSON.parse(readFileSync(join(dir, name)))
  await run(['original', 'candidate'])
  const round = ['original', 'candidate'].flatMap(name => ['flush', name, 'use', 'use', 'stop'])
  assert.deepEqual(calls, ['load', 'VACUUM ANALYZE', 'leave', ...round, ...round, ...round, 'close'])
  for (const [name, turns] of [['original', [1, 3, 5]], ['candidate', [2, 4, 6]]]) {
    const { server, trials, combined } = report(name + '/1.json')
    assert.equal(server.name, name)
    assert.deepEqual(trials.map(t => t.turn), turns)
    assert.deepEqual([combined.requests, combined.successes], [36, 36])
    // Redis counts for the server that connects to it, and only what the timed part used.
    const part = { cpuMs: 1.5, memoryMiB: 3 }
    for (const trial of trials) assert.deepEqual(trial.use, { server: part, redis: name === 'original' ? part : null })
  }
  // Ten more players come before the timer, and the measured one reads its profile once.
  assert.equal(sent, 6 * (10 * 12 + 1 + 12))
  // An external server works on the loaded rows themselves, so every trial loads them again.
  calls = []
  lab.use = async () => {}
  await run([])
  assert.deepEqual(calls.filter(call => call !== 'external'), [...Array(3).fill(['load', 'flush', 'stop']).flat(), 'close'])
  assert.deepEqual(report('1.json').trials.map(t => t.turn), [1, 2, 3])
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
