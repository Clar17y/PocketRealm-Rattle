import { setTimeout as wait } from 'node:timers/promises'
import { delta, save } from './storage.mjs'
import { Clients, missing, now, original, request } from './session.mjs'
import { applyCache, boundary, observe, takeMessages } from './observe.mjs'

export function rejectDrift(suite, name, tables, rows, messages) {
  if (rows.length) {
    const { table, before, after } = rows[0]
    const { keys } = tables.find(t => t.name === table)
    const key = Object.fromEntries(keys.map(k => [k, (before ?? after)[k]]))
    throw Error(`${suite}/${name}: late change in ${table} key ${JSON.stringify(key)}`)
  }
  const [recipient] = Object.keys(messages)
  if (recipient) throw Error(`${suite}/${name}: late message to ${recipient}`)
}

export async function record(suite, store, users, redis) {
  if (['world', 'players', 'migrated'].includes(suite)) throw Error('reserved fixture name')
  const run = (await import('./cases/' + suite + '.mjs')).default
  const recording = await recordCases(suite, store, users, redis, new Clients(original, users), run)
  save(suite + '.json.gz', recording)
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
  let pending = []
  function cache(key, value, type = 'string') {
    pending.push({ key, value, ...(type === 'string' ? {} : { type }) })
  }
  async function step(name, requests) {
    if (steps.some(s => s.name === name)) throw Error('duplicate case ' + name)
    const cacheSetup = pending
    pending = []
    await applyCache(redis, cacheSetup)
    const before = await store.snapshot()
    guard(before)
    const setup = delta(prev, before)
    const { result, after } = await observe(clients, store, requests, before)
    steps.push({ name, ...(setup.length ? { setup } : {}), ...(cacheSetup.length ? { cacheSetup } : {}), requests, ...result })
    prev = expected = after
    // Check before returning control to case code, even on the last call.
    const gap = await boundary(store, clients, after)
    check(gap.rows, gap.messages)
    console.log(suite, name, ...result.responses.map(r => r ? r.status + ':' + (r.json?.error?.code ?? r.json?.code ?? '') : 'socket'),
      result.rows.length, Object.keys(result.messages).length)
    return result.responses.map(r => r?.json)
  }
  const call = async (name, who, route, body, options = {}) => {
    const req = request(suite + '/' + name, who, route, body, options.ip)
    if (options.interleave) req.interleave = options.interleave
    if (options.bind) req.bind = options.bind
    if (options.contend) req.bankWriters = { playerId: users[who].id, clients: 4 }
    if (options.headers) Object.assign(req.headers, options.headers)
    if (options.raw !== undefined) req.raw = options.raw
    return (await step(name, [req]))[0]
  }
  const race = (name, requests) => step(name, requests.map(([who, route, body, delayMs], i) => ({
    ...request(suite + '/' + name + '/' + i, who, route, body), ...(delayMs ? { delayMs } : {}),
  })))
  const handshake = who => step('socket-' + who, [{ who, handshake: true }])
  const emit = (name, who, event, ...args) => step(name, [{ who, event, args }])
  try {
    for (const key of Object.keys(users)) await clients.connect(key)
    if (Object.keys(users).length) await wait(1250)
    prev = expected = await store.snapshot()
    const opening = takeMessages(clients)
    await run({ db, users, call, race, now, missing, emit, handshake, cache, store: caseStore })
    if (!steps.length) throw Error('empty suite ' + suite)
    const final = await boundary(store, clients, expected)
    check(final.rows, final.messages)
    return { suite, opening, steps }
  } finally {
    clients.close()
  }
}
