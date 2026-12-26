import { Clients, connectAll } from './session.mjs'
import { applyRows, delta, load, rowKey } from './storage.mjs'
import { Comparator, differences, pointer } from './compare.mjs'
import { applyCache, boundary, observe, takeMessages } from './observe.mjs'

export async function replay(suite, store, users, base, clients = new Clients(base, users, true), redis = null) {
  return replaySteps(load(suite + '.json.gz'), store, users, clients, redis)
}

export async function replaySteps({ suite, steps, opening }, store, users, clients, redis) {
  if (!steps.length || steps.some(s => !s.requests.length || s.requests.length !== s.responses.length))
    throw Error('incomplete suite ' + suite)
  const initial = await store.snapshot()
  const compare = new Comparator(initial, store.tables)
  // Each bank probe starts from an independent source case. A successful
  // competing write can leave a row absent from the recorded setup delta.
  const independent = ['versions', 'versions-missing'].includes(suite) ? structuredClone(initial) : null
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
      entry.table = row.table
      entry.primaryKey = rowKey(store.tables, row)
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
    await connectAll(clients, users)
    for (const diff of differences(opening, takeMessages(clients), '/connect')) report(diff)
    for (const [index, step] of steps.entries()) {
      const gap = await boundary(store, clients, after)
      late(gap.rows, gap.messages)
      let before = gap.after
      if (step.cacheSetup) await applyCache(redis, compare.materialize(step.cacheSetup))
      let changes = compare.materialize(step.setup)
      if (independent) {
        applyRows(independent, store.tables, changes)
        changes = delta(before, independent)
      }
      if (changes?.length) {
        let setup
        try {
          setup = await store.apply(changes, { capture: true })
        } catch (cause) {
          const detail = cause.meta?.message ?? cause.message
          throw Error(`${suite}/${step.name}: fixture rejected, ${steps.length - index} steps not compared: ${detail}`, { cause })
        }
        late(delta(before, setup.before), {})
        before = setup.after
      }
      if (changes?.length || step.cacheSetup) {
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
      if (independent) applyRows(independent, store.tables, compare.materialize(step.rows))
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
