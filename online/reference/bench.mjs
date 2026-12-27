import { performance } from 'node:perf_hooks'
import { availableParallelism, cpus, release } from 'node:os'
import { mkdirSync, writeFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { gzipSync } from 'node:zlib'
import { setTimeout as wait } from 'node:timers/promises'
import { crowd, schedule } from './people.mjs'
import { request, token } from './session.mjs'
import { load } from './storage.mjs'
import { ask, connectedPlayers, greet, spent, stats } from './traffic.mjs'

const trials = 3
const levels = [1, 10, 100, 1000]
// These players go through the whole sequence before the timer starts. Every trial has a fresh
// process, and Node compiles its code only during the first requests of each kind.
const early = 10

// The private lab starts a fresh server for every trial. It reads the name of the server
// from this process's output and answers on its input, so nothing else is printed there.
function launcher() {
  const input = createInterface({ input: process.stdin })
  const replies = input[Symbol.asyncIterator]()
  async function ask(line) {
    console.log(line)
    const { value, done } = await replies.next()
    if (done) throw Error('the launcher has gone')
    return JSON.parse(value)
  }
  return { start: ask, use: () => ask('use'), stop: () => ask('stop'), close: () => input.close() }
}
// Somebody else runs an external server. Nothing is known about its program and storage.
const external = { async start() {}, async use() {}, async stop() {}, close() {} }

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

async function workload(store, size, place) {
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
  // waits for them longer than two seconds. With half a processor that even happens to these few.
  async function goThrough(actor) {
    for (const req of actor.trace) {
      for (let tries = 1; ; ++tries) {
        const { route, code } = await ask(base, req, actor, timeoutMs)
        if (code === '200') break
        if (!code.startsWith('503') || tries === 60) throw Error('failed before the measurement: ' + route + ' ' + code)
        await wait(500)
      }
    }
  }
  await goThrough(first)
  await Promise.all(others.map(goThrough))
}

async function measure(base, actors, timeoutMs, live, lab) {
  await greet(base, actors)
  await wait(500)
  const before = await lab.use()
  live?.begin()
  const begin = performance.now()
  const groups = await Promise.all(actors.map((actor, index) => play(base, actor, index, timeoutMs)))
  const elapsed = performance.now() - begin
  const sockets = live?.end()
  const use = before && spent(before, await lab.use())
  const samples = groups.flat()
  const byRoute = Object.fromEntries(Object.entries(Object.groupBy(samples, r => r.route))
    .map(([route, rows]) => [route, stats(rows)]))
  return { summary: { ...stats(samples, elapsed), byRoute, ...(sockets && { sockets }), ...(use && { use }) }, samples }
}

export async function benchmark({
  store, base, redis, servers = [], selected, timeout, live: withSockets, people, pause, seconds, lab, open,
  folder = new URL('./measurements/' + (people ? 'people/' : withSockets ? 'live/' : ''), import.meta.url),
}) {
  const pausing = people !== undefined
  // Nobody looks at a page for three minutes without an answer.
  const timeoutMs = Number(timeout ?? (pausing ? 10000 : 180000))
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 300000)
    throw Error('benchmark timeout must be 1–300000 milliseconds')
  if (pausing && (selected.length || withSockets))
    throw Error('--people has its own numbers, and everybody has a live connection')
  const { steps, settings } = pausing ? schedule({ people, pause, seconds, timeoutMs }) : {}
  const sizes = steps ?? (selected.length ? selected.map(Number) : levels)
  if (!pausing && !sizes.every(n => levels.includes(n))) throw Error('expected 1, 10, 100 or 1000')
  const copies = servers.length > 0
  lab ??= copies ? launcher() : external
  try {
    for (const [place, size] of sizes.entries()) {
      const results = (copies ? servers : ['external']).map(name => ({ name, trials: [], raw: [] }))
      let requests
      let turn = 0
      for (let trial = 1; trial <= (pausing ? 1 : trials); trial++) {
        if (trial === 1 || !copies) requests = await workload(store, size, place)
        if (trial === 1 && copies) {
          // The launcher copies this database for each server. PostgreSQL copies only an unused one.
          await store.db.$executeRawUnsafe('VACUUM ANALYZE')
          await store.db.$disconnect()
        }
        const players = requests(trial)
        const actors = players.slice(0, size)
        for (const result of results) {
          if (redis) await redis.flushdb()
          const known = copies && await connections(redis)
          result.about = await lab.start(result.name)
          let live
          try {
            if (withSockets) live = await connectedPlayers(base, actors)
            await warmUp(base, players.slice(size), timeoutMs)
            const { summary, samples } = pausing ? await crowd(base, actors, settings, lab, open)
              : await measure(base, actors, timeoutMs, live, lab)
            if (copies && await connections(redis) === known) summary.use.redis = null
            result.trials.push({ turn: ++turn, ...summary })
            result.raw.push(samples)
            console.error(size, trial, result.name, summary.requestsPerSec, 'req/s', summary.p95Ms, 'ms p95', summary.statuses)
          } finally {
            live?.close()
            await lab.stop()
          }
        }
      }
      for (const { name, about, trials, raw } of results) {
        const report = {
          ...about, ...(pausing ? { people: size, ...settings } : { players: size, timeoutMs }), warmUpPlayers: early,
          cpu: cpus()[0].model, logicalCpus: availableParallelism(), os: release(), node: process.version, trials,
          ...(!pausing && { combined: stats(raw.flat(), trials.reduce((sum, t) => sum + t.elapsedMs, 0)) }),
        }
        const dest = results.length > 1 ? new URL(name + '/', folder) : folder
        mkdirSync(dest, { recursive: true })
        writeFileSync(new URL(size + '.json', dest), JSON.stringify(report, null, 2) + '\n')
        writeFileSync(new URL(size + '.samples.json.gz', dest), gzipSync(JSON.stringify(raw)))
      }
    }
  } finally {
    lab.close()
  }
}
