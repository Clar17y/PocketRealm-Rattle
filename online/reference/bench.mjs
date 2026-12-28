import { randomUUID } from 'node:crypto'
import { performance } from 'node:perf_hooks'
import { availableParallelism, cpus, release, totalmem } from 'node:os'
import { mkdirSync, writeFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { gzipSync } from 'node:zlib'
import { setTimeout as wait } from 'node:timers/promises'
import { crowd, schedule } from './people.mjs'
import { request, token } from './session.mjs'
import { load } from './storage.mjs'
import { ask, Breakdown, busy, byRoute, connectedPlayers, greet, spent, stats } from './traffic.mjs'

const trials = 3
const levels = [1, 10, 100, 1000]

// The private lab starts a fresh server for every trial. It reads the name of the server
// from this process's output and answers on its input, so nothing else is printed there.
// Before that it is asked for its part of the plan: the servers and what surrounds them.
// If the server has gone, `broken` in the answer to a start or stop says why, and there are no counters.
function launcher() {
  const input = createInterface({ input: process.stdin })
  const replies = input[Symbol.asyncIterator]()
  async function ask(line) {
    console.log(line)
    const { value, done } = await replies.next()
    if (done) throw Error('the launcher has gone')
    return JSON.parse(value)
  }
  return { plan: () => ask('plan'), start: ask, use: () => ask('use'), stop: () => ask('stop'), close: () => input.close() }
}
// Somebody else runs an external server. Nothing is known about its program and storage.
const outside = {
  async plan() { return { servers: { external: {} } } },
  async start() { return {} }, async use() {}, async stop() { return {} }, close() {},
}

// Redis works for the server that connects to it. Another one runs without, so nothing counts there.
const connections = async redis => Number(/^total_connections_received:(\d+)/m.exec(await redis.info('stats'))[1])

function clonePlayer(source, user, number) {
  const rows = structuredClone(source)
  const ids = new Map()
  for (const { after } of rows) {
    if (after.id) ids.set(after.id, `49b2bb4e-beef-4000-8000-${(number * 100 + ids.size).toString().padStart(12, '0')}`)
  }
  const username = 'Bench' + number
  for (const { table, after } of rows) {
    for (const [column, value] of Object.entries(after))
      if (ids.has(value)) after[column] = ids.get(value)
    if (table === 'accounts') after.email = username + '@example.invalid'
    if (table === 'players') after.username = username
  }
  return {
    rows, actor: { username, accountId: ids.get(user.accountId), id: ids.get(user.id) },
  }
}

async function workload(store, size, early, place) {
  const world = load('world.json.gz')
  const { users: { a }, setup } = load('players.json.gz')
  await store.reset(world)
  const template = setup.filter(({ after: row }) =>
    [row.id, row.player_id, row.owner_id].includes(a.id) || row.id === a.accountId)
  const mouse = Object.values(world.mob_templates).find(m => m.zone_id === a.currentZoneId && m.name === 'Field Mouse')
  const zoneId = a.currentZoneId
  const journey = [
    ['GET /player'], ['GET /turns'], ['GET /player/skills'], ['GET /hp'],
    ['GET /resources'], ['GET /zones'], ['PATCH /player/settings', { combatLogSpeedMs: 500 }],
    ['POST /zones/travel', { zoneId: a.homeTownId }], ['POST /zones/travel', { zoneId }],
    ['POST /exploration/start', { zoneId, turns: 100 }],
    ['POST /combat/start', { zoneId, mobTemplateId: mouse.id, attackSkill: 'melee' }],
    ['GET /player'],
  ]
  const actors = []
  let batch = []
  const last = size + early - 1
  for (let i = 0; i <= last; ++i) {
    const { actor, rows } = clonePlayer(template, a, i + 1)
    actors.push(actor)
    batch.push(...rows)
    if ((i + 1) % 100 === 0 || i === last) {
      await store.apply(batch)
      batch = []
    }
  }
  return trial => actors.map((actor, i) => {
    const ip = '10.' + (trial * 10 + place) + '.' + Math.floor(i / 250) + '.' + (i % 250 + 1)
    const build = ([route, body], index) => request('load/' + trial + '/' + i + '/' + index, null, route, body, ip)
    return { jwt: token(actor), id: actor.id, ip, warm: build(['GET /player'], -1), trace: journey.map(build) }
  })
}

async function play(base, actor, index, timeoutMs) {
  const samples = []
  for (const [position, req] of actor.trace.entries())
    samples.push({ actor: index, position, ...await ask(base, req, actor, timeoutMs) })
  return samples
}

async function warmUp(base, [first, ...others], timeoutMs) {
  // The original starts its worker threads with the first travel, and it refuses everybody who then
  // waits for them longer than two seconds. With half a processor that even happens to ten players.
  async function goThrough(actor) {
    for (const req of actor.trace) {
      for (let tries = 1; ; ++tries) {
        const { route, code } = await ask(base, req, actor, timeoutMs)
        if (code === '200') break
        if (!code.startsWith('5') || tries === 60)
          throw new Breakdown('a player before the measurement failed at ' + route + ' with ' + code)
        await wait(500)
      }
    }
  }
  await goThrough(first)
  for (let i = 0; i < others.length; i += 10) await Promise.all(others.slice(i, i + 10).map(goThrough))
}

async function measure(base, actors, timeoutMs, live, lab) {
  await greet(base, actors)
  await wait(500)
  const before = await lab.use()
  live?.begin()
  const share = busy()
  const begin = performance.now()
  const groups = await Promise.all(actors.map((actor, index) => play(base, actor, index, timeoutMs)))
  const elapsed = performance.now() - begin
  const client = { busiestThread: share(), ...(live && { sockets: live.end() }) }
  const use = spent(before, await lab.use())
  const samples = groups.flat()
  return { summary: { ...stats(samples, elapsed), byRoute: byRoute(samples), ...client, ...(use && { use }) }, samples }
}

// Columns take half the space of rows.
const columns = rows => Object.fromEntries(Object.keys(rows[0] ?? {}).map(key => [key, rows.map(row => row[key])]))

// First it writes down in run.json what it is going to do. Every result carries the number of its run, so
// anybody can tell whether one is missing or comes from another run.
// `early` players go through the whole sequence before the timer starts. Every trial has a fresh
// process, and Node still compiles its code during the first thousand requests.
export async function benchmark({
  store, base, redis, external = false, selected, timeout, live: withSockets = false, people, pause, seconds, reverse = false,
  lab, open, early = 100,
  folder = new URL('./measurements/' + (people ? 'people/' : withSockets ? 'live/' : ''), import.meta.url),
}) {
  const pausing = people !== undefined
  // Nobody looks at a page for three minutes without an answer.
  const timeoutMs = Number(timeout ?? (pausing ? 10000 : 180000))
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 300000)
    throw Error('benchmark timeout must be 1–300000 milliseconds')
  if (pausing && (selected.length || withSockets))
    throw Error('--people has its own numbers, and everybody has a live connection')
  const { steps: sizes, settings } = pausing ? schedule({ people, pause, seconds, timeoutMs }) :
    { steps: selected.length ? selected.map(Number) : levels, settings: { timeoutMs } }
  if (!pausing && !sizes.every((n, i) => levels.includes(n) && n > (sizes[i - 1] ?? 0)))
    throw Error('expected 1, 10, 100 or 1000 in rising order')
  const kind = pausing ? 'people' : 'players'
  const rounds = pausing ? 1 : trials
  lab ??= external ? outside : launcher()
  const about = await lab.plan()
  const names = Object.keys(about.servers)
  const plan = {
    run: randomUUID(),
    // Another server goes first in every step, so neither of them always finds the machine as the other left it.
    steps: sizes.map((size, place) => ({ size, order: (place % 2 === 1) === reverse ? names : names.toReversed() })),
    [kind]: { ...settings, live: pausing || withSockets, trials: rounds, warmUpPlayers: early },
    client: {
      cpu: cpus()[0].model, logicalCpus: availableParallelism(), memoryGiB: Math.round(totalmem() / 2 ** 30),
      os: release(), node: process.version,
    },
    ...about,
  }

  // One trial of one server. If the server breaks down, `broken` says why, and the result holds what is known.
  async function attempt(name, players, size) {
    const actors = players.slice(0, size)
    if (redis) await redis.flushdb()
    const connectedBefore = !external && await connections(redis)
    const { broken: absent } = await lab.start(name)
    let live, measured, seen, stopped
    try {
      if (!absent) {
        if (withSockets) live = await connectedPlayers(base, actors)
        await warmUp(base, players.slice(size), timeoutMs)
        measured = pausing ? await crowd(base, actors, settings, lab, open) : await measure(base, actors, timeoutMs, live, lab)
        const { requests, successes, use } = measured.summary
        if (use && await connections(redis) === connectedBefore) use.redis = null
        if (requests && !successes) throw new Breakdown('it answered none of ' + requests + ' requests with 200')
      }
    } catch (err) {
      if (err.name !== 'Breakdown') throw err
      seen = err.message
    } finally {
      live?.close()
      stopped = await lab.stop()
    }
    // The end of a server explains what its players saw.
    return { broken: absent ?? stopped.broken ?? seen, ...measured }
  }

  function write(path, value) {
    const file = new URL(path, folder)
    mkdirSync(new URL('.', file), { recursive: true })
    writeFileSync(file, value)
  }
  const json = value => JSON.stringify(value, null, 2) + '\n'

  function report(name, size, broken, results, raw) {
    write(`${name}/${size}.json`, json({
      run: plan.run, server: name, [kind]: size, ...(broken && { broken }), trials: results,
      ...(!pausing && raw.length && { combined: stats(raw.flat(), results.reduce((sum, t) => sum + t.elapsedMs, 0)) }),
    }))
    write(`${name}/${size}.samples.json.gz`, gzipSync(JSON.stringify(raw.map(columns))))
  }

  // A server that broke down isn't tried with more people.
  const standing = new Set(names)
  try {
    // The launcher saves this folder before every trial, so the plan is safe before the first.
    write('run.json', json(plan))
    for (const [place, { size, order }] of plan.steps.entries()) {
      const results = new Map(names.map(name => [name, { trials: [], raw: [] }]))
      let requests
      for (let trial = 1; trial <= rounds && standing.size; trial++) {
        if (trial === 1 || external) requests = await workload(store, size, early, place)
        if (trial === 1 && !external) {
          // The launcher copies this database for each server. PostgreSQL copies only an unused one.
          await store.db.$executeRawUnsafe('VACUUM ANALYZE')
          await store.db.$disconnect()
        }
        const players = requests(trial)
        for (const [i, name] of order.entries()) {
          if (!standing.has(name)) continue
          const { broken, summary, samples } = await attempt(name, players, size)
          const { trials, raw } = results.get(name)
          if (summary) {
            trials.push({ turn: (trial - 1) * order.length + i + 1, ...summary })
            raw.push(samples)
          }
          if (broken) standing.delete(name)
          if (broken || trial === rounds) report(name, size, broken, trials, raw)
          console.error(size, trial, name, broken ? 'broke down: ' + broken :
            `${summary.requestsPerSec} req/s, p95 ${summary.p95Ms} ms, ${JSON.stringify(summary.statuses)}`)
        }
      }
    }
  } finally {
    lab.close()
  }
}
