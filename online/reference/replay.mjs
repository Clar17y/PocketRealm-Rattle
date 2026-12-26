import { setTimeout as wait } from 'node:timers/promises'
import { Clients } from './session.mjs'
import { load } from './storage.mjs'
import { Comparator, differences } from './compare.mjs'
import { applyCache, observe } from './observe.mjs'

export async function replay(suite, store, users, base, clients = new Clients(base, users), redis = null) {
  const { steps, opening } = load(suite + '.json.gz')
  const compare = new Comparator(await store.snapshot(), store.tables)
  const mismatches = []
  let current, lastBatch
  function report(diff) {
    const entry = { suite, case: current?.name ?? 'opening', ...diff }
    if (current?.requests[0].interleave) entry.interleave = current.requests[0].interleave
    if (current?.requests[0].bankWriters) entry.bankWriters = current.requests[0].bankWriters
    if (current?.requests.length > 1) entry.simultaneous = current.requests.length
    else if (lastBatch) entry.previousBatch = lastBatch
    const index = diff.path.match(/^\/[^/]+\/rows\/(\d+)/)?.[1]
    const row = current?.rows[index]
    if (row) {
      const { keys } = store.tables.find(t => t.name === row.table)
      entry.table = row.table
      entry.primaryKey = Object.fromEntries(keys.map(k => [k, (row.before ?? row.after)[k]]))
    }
    console.log(JSON.stringify(entry))
    mismatches.push(entry)
  }
  try {
    for (const key of Object.keys(users)) {
      try {
        await clients.connect(key)
      } catch (err) {
        report({ path: '/connect/' + key, expected: 'connected', actual: err.message })
      }
    }
    if (Object.keys(users).length) await wait(1250)
    for (const diff of differences(opening, clients.messages, '/connect')) report(diff)
    for (const step of steps) {
      current = step
      if (step.requests.length > 1) lastBatch = step.name
      if (step.cacheSetup) {
        try {
          await applyCache(redis, compare.materialize(step.cacheSetup))
        } catch (err) {
          report({ path: '/' + step.name + '/cacheSetup', actual: err.message })
        }
      }
      if (step.setup) {
        try {
          await store.apply(compare.materialize(step.setup))
        } catch (err) {
          report({ path: '/' + step.name + '/setup', actual: err.meta?.message ?? err.message })
        }
      }
      const before = await store.snapshot()
      const requests = compare.materialize(step.requests)
      const { result } = await observe(clients, store, requests, before, true)
      for (const diff of await compare.compare(step, result)) report(diff)
    }
    const differing = new Set(mismatches.map(diff => diff.case)).size
    console.error(suite, steps.length, 'steps,', mismatches.length, 'differences in', differing, 'cases')
    return mismatches
  } finally {
    clients.close()
  }
}
