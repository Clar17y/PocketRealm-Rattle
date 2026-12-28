import { setTimeout as wait } from 'node:timers/promises'
import { Clients, connectAll } from './session.mjs'
import { applyRows, delta, load, rowKey } from './storage.mjs'
import { Comparator, differences, pointer } from './compare.mjs'
import { applyCache, boundary, observe, takeMessages } from './observe.mjs'
import { deliverTo, prepareReplies } from './services.mjs'

function replayFailure(suite, step, remaining, phase, cause) {
  const detail = [cause.code, cause.meta?.code, cause.meta?.message ?? cause.message].filter(Boolean).join(' ')
  const count = remaining + (remaining === 1 ? ' step' : ' steps')
  return Error(suite + '/' + step + ': ' + phase + ', ' + count + ' not compared: ' + detail, { cause })
}

export function replayOpeningFailure(suite, phase, cause) {
  let remaining = 'unknown'
  try {
    const { steps } = load(suite + '.json.gz')
    if (Array.isArray(steps)) remaining = steps.length
  } catch {
    // Counting is best effort. Keep the original setup or startup failure.
  }
  return replayFailure(suite, 'opening', remaining, phase, cause)
}

export async function replay(suite, store, users, base, clients = new Clients(base, users, true), redis = null) {
  let recording
  try {
    recording = load(suite + '.json.gz')
    if (recording?.suite !== suite || !Array.isArray(recording.steps)) throw Error('invalid recording')
  } catch (cause) {
    throw replayFailure(suite, 'opening', 'unknown', 'recording load', cause)
  }
  return replaySteps(recording, store, users, clients, redis)
}

export async function replaySteps({ suite, steps, opening }, store, users, clients, redis) {
  if (!steps.length || steps.some(s => !s?.requests?.length || s.requests.length !== s.responses?.length))
    throw replayFailure(suite, 'opening', steps.length, 'recording load', Error('incomplete suite ' + suite))
  let compared = 0, phase = 'opening', stepName = 'opening'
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
    const initial = await store.snapshot()
    const compare = new Comparator(initial, store.tables)
    deliverTo(clients)
    // Rows written while the first sockets connect are differences too.
    after = initial
    // Each bank probe starts from an independent source case. A successful
    // competing write can leave a row absent from the recorded setup delta.
    const independent = ['versions', 'versions-missing'].includes(suite) ? structuredClone(initial) : null
    await connectAll(clients, users)
    // On a busy machine the first messages may need longer than in the recording.
    for (let i = 0; i < 20 && differences(opening, clients.messages, '/connect').length; ++i) await wait(100)
    for (const diff of differences(opening, takeMessages(clients), '/connect')) report(diff)
    for (const step of steps) {
      stepName = step.name
      phase = 'boundary'
      const gap = await boundary(store, clients, after)
      late(gap.rows, gap.messages)
      let before = gap.after
      if (step.cacheSetup) {
        phase = 'cache setup'
        await applyCache(redis, compare.materialize(step.cacheSetup))
      }
      phase = 'fixture setup'
      let changes = compare.materialize(step.setup)
      if (independent) {
        applyRows(independent, store.tables, changes)
        changes = delta(before, independent)
      }
      if (changes?.length) {
        phase = 'fixture rejected (' + [...new Set(changes.map(row => row.table))].join(', ') + ')'
        const setup = await store.apply(changes, { capture: true })
        phase = 'fixture observation'
        late(delta(before, setup.before), {})
        before = setup.after
      }
      if (changes?.length || step.cacheSetup) {
        phase = 'fixture observation'
        const ready = await store.snapshot()
        late(delta(before, ready), takeMessages(clients))
        before = ready
      }
      current = step
      if (step.requests.length > 1) lastBatch = step.name
      const requests = compare.materialize(step.requests)
      prepareReplies(compare.materialize(step.replies))
      phase = requests[0].bankWriters ? 'observation (turn_banks)' : 'observation'
      const observed = await observe(clients, store, requests, before)
      after = observed.after
      const { result } = observed
      for (const diff of await compare.compare(step, result)) report(diff)
      compared++
      if (independent) applyRows(independent, store.tables, compare.materialize(step.rows))
    }
    phase = 'final boundary'
    const final = await boundary(store, clients, after)
    late(final.rows, final.messages)
    const differing = new Set(mismatches.map(diff => diff.case)).size
    console.error(suite, steps.length, 'steps,', mismatches.length, 'differences in', differing, 'cases')
    return mismatches
  } catch (cause) {
    throw replayFailure(suite, stepName, steps.length - compared, phase, cause)
  } finally {
    clients.close()
  }
}
