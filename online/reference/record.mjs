import { setTimeout as wait } from 'node:timers/promises'
import { delta, save } from './storage.mjs'
import { Clients, missing, now, original, request } from './session.mjs'
import { applyCache, observe } from './observe.mjs'

export async function record(suite, store, users, redis) {
  if (['world', 'players', 'migrated'].includes(suite)) throw Error('reserved fixture name')
  const clients = new Clients(original, users)
  const steps = []
  let prev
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
    const setup = delta(prev, before)
    const { result, after } = await observe(clients, store, requests, before)
    steps.push({ name, ...(setup.length ? { setup } : {}), ...(cacheSetup.length ? { cacheSetup } : {}), requests, ...result })
    prev = after
    console.log(suite, name, ...result.responses.map(r => r ? r.status + ':' + (r.json?.error?.code ?? r.json?.code ?? '') : 'socket'),
      result.rows.length, Object.keys(result.messages).length)
    return result.responses.map(r => r?.json)
  }
  const call = async (name, who, route, body, options = {}) => {
    const req = request(suite + '/' + name, who, route, body, options.ip)
    if (options.interleave) req.interleave = options.interleave
    if (options.bind) req.bind = options.bind
    if (options.contend) req.bankWriters = { playerId: users[who].id, clients: 2, increments: 425 }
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
    prev = await store.snapshot()
    for (const key of Object.keys(users)) await clients.connect(key)
    if (Object.keys(users).length) await wait(1250)
    const opening = clients.messages
    const run = (await import('./cases/' + suite + '.mjs')).default
    await run({ db: store.db, users, call, race, now, missing, emit, handshake, cache, store })
    save(suite + '.json.gz', { suite, opening, steps })
  } finally {
    clients.close()
  }
}
