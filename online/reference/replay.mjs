import { setTimeout as wait } from 'node:timers/promises'
import { Clients } from './session.mjs'
import { delta, load } from './storage.mjs'
import { Comparator, differences, pointer } from './compare.mjs'
import { applyCache, boundary, observe, takeMessages } from './observe.mjs'

export async function replay(suite, store, users, base, clients = new Clients(base, users, true), redis = null) {
  return replaySteps(load(suite + '.json.gz'), store, users, clients, redis)
}

export async function replaySteps({ suite, steps, opening }, store, users, clients, redis) {
  if (!steps.length || steps.some(s => !s.requests.length || s.requests.length !== s.responses.length))
    throw Error('incomplete suite ' + suite)
  const compare = new Comparator(await store.snapshot(), store.tables)
  const mismatches = []
  let current, lastBatch, after
  function report(diff, lateRow) {
    const entry = { suite, case: current?.name ?? 'opening', ...diff }
    if (current?.requests[0].interleave) entry.interleave = current.requests[0].interleave
    if (current?.requests[0].bankWriters) entry.bankWriters = current.requests[0].bankWriters
    if (current?.requests.length > 1) entry.simultaneous = current.requests.length
    else if (lastBatch) entry.previousBatch = lastBatch
    const index = diff.path.match(/^\/[^/]+\/rows\/(\d+)/)?.[1]
    const row = lateRow ?? current?.rows[index]
    if (row) {
      const { keys } = store.tables.find(t => t.name === row.table)
      entry.table = row.table
      entry.primaryKey = Object.fromEntries(keys.map(k => [k, (row.before ?? row.after)[k]]))
    }
    console.log(JSON.stringify(entry))
    mismatches.push(entry)
  }
  function late(rows, messages) {
    const path = '/' + pointer(current?.name ?? 'opening') + '/late'
    for (const [i, row] of rows.entries())
      report({ path: path + '/rows/' + i, expected: row.before, actual: row.after }, row)
    for (const [who, events] of Object.entries(messages))
      for (const [i, event] of events.entries())
        report({ path: path + '/messages/' + pointer(who) + '/' + i, expected: { $absent: true }, actual: event })
  }
  try {
    for (const key of Object.keys(users)) await clients.connect(key)
    if (Object.keys(users).length) await wait(1250)
    for (const diff of differences(opening, takeMessages(clients), '/connect')) report(diff)
    for (const step of steps) {
      const gap = await boundary(store, clients, after)
      late(gap.rows, gap.messages)
      let before = gap.after
      if (step.cacheSetup) await applyCache(redis, compare.materialize(step.cacheSetup))
      if (step.setup) {
        const setup = await store.apply(compare.materialize(step.setup), { capture: true })
        late(delta(before, setup.before), {})
        before = setup.after
      }
      if (step.setup || step.cacheSetup) {
        const ready = await store.snapshot()
        late(delta(before, ready), takeMessages(clients))
        before = ready
      }
      current = step
      if (step.requests.length > 1) lastBatch = step.name
      const requests = compare.materialize(step.requests)
      const observed = await observe(clients, store, requests, before)
      after = observed.after
      const { result } = observed
      for (const diff of await compare.compare(step, result)) report(diff)
    }
    const final = await boundary(store, clients, after)
    late(final.rows, final.messages)
    const differing = new Set(mismatches.map(diff => diff.case)).size
    console.error(suite, steps.length, 'steps,', mismatches.length, 'differences in', differing, 'cases')
    return mismatches
  } finally {
    clients.close()
  }
}
