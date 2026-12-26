// No database, network or package installation. Refuse actual client construction.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { registerHooks } from 'node:module'
import { test } from 'node:test'
import { checkDatabase, proveTarget } from './target.mjs'

const packages = new Set(['bcrypt', 'jsonwebtoken', 'socket.io', 'socket.io-client', '@prisma/client'])
const hooks = registerHooks({
  resolve(name, context, next) {
    if (!packages.has(name)) return next(name, context)
    const stub = 'export class PrismaClient {constructor(){throw Error("offline")}};' +
      'export const io=null,Server=null;export default {}'
    return { shortCircuit: true, url: 'data:text/javascript,' + encodeURIComponent(stub) }
  },
})
const { boundaryChecks, headerChecks, refusedConnection } = await import('./test.mjs')
const { recordCases } = await import('./record.mjs')
const { replaySteps } = await import('./replay.mjs')
const { applyRows } = await import('./storage.mjs')
hooks.deregister()

test('late rows and events before setup and at suite end', boundaryChecks)
test('a refused connection is a difference, and the next step is still compared', refusedConnection)
test('CORS, security headers and ETag kinds', headerChecks)

test('a rejected fixture identifies the constraint and counts all uncompared steps', async () => {
  let sent = 0
  const clients = { messages: {}, close() {}, async play() { sent++; return { status: 200 } } }
  const store = {
    tables: [], snapshot: async () => ({}),
    async apply() { throw Error('23505 duplicate key violates unique constraint "recipe_key"') },
  }
  const steps = ['first', 'collision', 'last'].map(name => ({
    name, requests: [{}], responses: [{ status: 200 }], messages: {}, rows: [],
  }))
  steps[1].setup = [{ table: 'recipes' }]
  await assert.rejects(replaySteps({ suite: 'craft', steps, opening: {} }, store, {}, clients),
    /craft\/collision: fixture rejected, 2 steps not compared: 23505 .*recipe_key/)
  assert.equal(sent, 1)
})

test('concurrency fixture failures escape lenient replay', async () => {
  const clients = { messages: {}, lenient: true, close() {} }
  const db = { async $transaction() { throw Error('observer unavailable') } }
  const store = { tables: [], snapshot: async () => ({}), db }
  for (const request of [{ bankWriters: { clients: 4, playerId: 'a'.repeat(36) } }, { interleave: {} }]) {
    const step = { name: 'probe', requests: [request], responses: [{}], messages: {}, rows: [] }
    await assert.rejects(replaySteps({ suite: 'race', steps: [step], opening: {} }, store, {}, clients),
      /observer unavailable/)
  }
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
