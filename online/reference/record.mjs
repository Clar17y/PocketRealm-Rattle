import { delta, save, rowKey } from './storage.mjs'
import { Clients, connectAll, missing, now, original, request } from './session.mjs'
import { applyCache, boundary, observe, takeMessages } from './observe.mjs'
import { deliverTo, prepareReplies, unusedReplies } from './services.mjs'

function formatReply({ status, json }) {
  const code = json?.error?.code
  return code == null ? String(status) : status + ' ' + code
}

class MissedRace extends Error {}

export function missedRace(message) {
  throw new MissedRace(message)
}

// Repeat the whole scenario, including its database, cache and server reset.
// Never retry a setup error or a normal assertion, or any part of replay.
export async function recordWithRetries(suite, attempt) {
  for (let n = 1; ; n++) {
    try {
      return await attempt()
    } catch (error) {
      if (!(error instanceof MissedRace) || n === 12) throw error
      console.error(suite, 'missed race on attempt', n, error.message)
    }
  }
}

export function rejectDrift(suite, name, tables, rows, messages) {
  if (rows.length) {
    const [row] = rows
    const key = rowKey(tables, row)
    throw Error(`${suite}/${name}: late change in ${row.table} key ${JSON.stringify(key)}`)
  }
  const [recipient] = Object.keys(messages)
  if (recipient) throw Error(`${suite}/${name}: late message to ${recipient}`)
}

export async function record(suite, store, users, redis, failed) {
  if (['world', 'players', 'migrated'].includes(suite)) throw Error('reserved fixture name')
  const { default: run, dependencies = [] } = await import('./cases/' + suite + '.mjs')
  const unavailable = dependencies.find(name => failed.has(name))
  if (unavailable) throw Error('source suite failed: ' + unavailable)
  const recording = await recordCases(suite, store, users, redis, new Clients(original, users), run)
  save(suite + '.json.gz', recording)
  // Only the saved attempt belongs in the recording log.
  for (const { name, responses, rows, messages } of recording.steps)
    console.log(suite, name, ...responses.map(r => r ? r.status + ':' + (r.json?.error?.code ?? r.json?.code ?? '') : 'socket'),
      rows.length, Object.keys(messages).length)
}

export async function recordCases(suite, store, users, redis, clients, run) {
  const steps = []
  let prev, expected
  const check = (rows, messages) =>
    rejectDrift(suite, steps.at(-1)?.name ?? 'opening', store.tables, rows, messages)
  const guard = state => check(delta(expected, state), takeMessages(clients))

  // Case modules also write through Prisma directly. Serialize fixture writers
  // (some cases use Promise.all) so each sees the preceding fixture's result.
  let writes = Promise.resolve()
  function fixture(run) {
    writes = writes.then(async () => {
      const { after, value } = await run()
      expected = after
      return value
    })
    return writes
  }
  const db = store.db.$extends({ query: { $allModels: {
    $allOperations({ model, operation, args, query }) {
      if (!/^(create|delete|update|upsert)/.test(operation)) return query(args)
      const delegate = model[0].toLowerCase() + model.slice(1)
      return fixture(() => store.fixture(tx => tx[delegate][operation](args), guard))
    },
  } } })
  const caseStore = { ...store, db, apply: changes => fixture(() => store.apply(changes, { guard })) }
  let pending = [], outside = []
  function cache(key, value, type = 'string') {
    pending.push({ key, value, ...(type === 'string' ? {} : { type }) })
  }
  // How a stand-in answers the next step, for example ('stripe', 'GET /v1/checkout/sessions/x', { status: 200, body }).
  const answer = (to, route, reply) => outside.push({ to, route, ...reply })
  deliverTo(clients)
  async function step(name, requests, expectedReply) {
    if (steps.some(s => s.name === name)) throw Error('duplicate case ' + name)
    const cacheSetup = pending, replies = outside
    pending = []
    outside = []
    await applyCache(redis, cacheSetup)
    prepareReplies(replies)
    const before = await store.snapshot()
    guard(before)
    const setup = delta(prev, before)
    const { result, after } = await observe(clients, store, requests, before)
    if (unusedReplies().length) throw Error(suite + '/' + name + ': nobody asked for ' + unusedReplies()[0].route)
    steps.push({ name, ...(setup.length ? { setup } : {}), ...(cacheSetup.length ? { cacheSetup } : {}),
      ...(replies.length ? { replies } : {}), requests, ...result })
    prev = expected = after
    // Check before returning control to case code, even on the last call.
    const gap = await boundary(store, clients, after)
    check(gap.rows, gap.messages)
    if (expectedReply) {
      const [reply] = result.responses
      const actual = formatReply(reply)
      if (actual !== expectedReply) {
        const message = suite + '/' + name + ': expected ' + expectedReply + ', got ' + actual
        if (requests[0].bankWriters || requests[0].interleave) missedRace(message)
        throw Error(message)
      }
    }
    return result.responses
  }
  const dress = (req, { headers, raw } = {}) => {
    if (headers) Object.assign(req.headers, headers)
    if (raw !== undefined) req.raw = raw
    return req
  }
  const call = async (name, who, route, body, options = {}) => {
    const req = request(suite + '/' + name, who, route, body, options.ip)
    if (options.interleave) req.interleave = options.interleave
    if (options.bind) req.bind = options.bind
    if (options.contend) req.bankWriters = { playerId: users[who].id, clients: 4 }
    const [reply] = await step(name, [dress(req, options)], options.expected)
    return options.fullReply ? reply : reply.json
  }
  const refuse = (status, code, name, who, route, body, options) =>
    call(name, who, route, body, { ...options, expected: status + ' ' + code })
  async function race(name, requests, expectedConflict) {
    const replies = await step(name, requests.map(([who, route, body, delayMs, options], i) => dress({
      ...request(suite + '/' + name + '/' + i, who, route, body), ...(delayMs ? { delayMs } : {}),
    }, options)))
    if (expectedConflict) {
      const outcomes = replies.map(formatReply)
      if (!outcomes.includes('200') || !outcomes.includes(expectedConflict))
        missedRace(suite + '/' + name + ': expected 200 and ' + expectedConflict + ', got ' + outcomes.join(', '))
    }
    return replies.map(r => r.json)
  }
  const handshake = who => step('socket-' + who, [{ who, handshake: true }])
  const emit = (name, who, event, ...args) => step(name, [{ who, event, args }])
  try {
    const quiet = await store.snapshot()
    await connectAll(clients, users)
    prev = expected = await store.snapshot()
    const opening = takeMessages(clients)
    // The original changes no row while the first sockets connect.
    check(delta(quiet, expected), {})
    await run({ db, users, call, refuse, race, missedRace, now, missing, emit, handshake, cache, answer, store: caseStore })
    if (!steps.length) throw Error('empty suite ' + suite)
    const final = await boundary(store, clients, expected)
    check(final.rows, final.messages)
    return { suite, opening, steps }
  } finally {
    clients.close()
  }
}
