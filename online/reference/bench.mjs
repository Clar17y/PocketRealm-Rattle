import { performance } from 'node:perf_hooks'
import { io } from 'socket.io-client'
import { availableParallelism, cpus, release } from 'node:os'
import { mkdirSync, writeFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
import { gzipSync } from 'node:zlib'
import { setTimeout as wait } from 'node:timers/promises'
import { http, request, token } from './session.mjs'
import { load } from './storage.mjs'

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

// CPU time during the measurement and memory right after it.
function spent(before, after) {
  return Object.fromEntries(Object.entries(after).map(([name, { cpuUs, memoryBytes }]) =>
    [name, { cpuMs: (cpuUs - before[name].cpuUs) / 1000, memoryMiB: +(memoryBytes / 2 ** 20).toFixed(1) }]))
}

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

async function workload(store, size) {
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
    const ip = '10.' + (trial * 10 + levels.indexOf(size)) + '.' + Math.floor(i / 250) + '.' + (i % 250 + 1)
    const build = ([route, body], index) => request('load/' + trial + '/' + i + '/' + index, null, route, body, ip)
    return { jwt: token(actor), id: actor.id, ip, warm: build(['GET /player'], -1), trace: journey.map(build) }
  })
}

function stats(samples, elapsed) {
  const times = samples.map(x => x.us).sort((a, b) => a - b)
  const statuses = {}
  for (const { code } of samples) statuses[code] = (statuses[code] ?? 0) + 1
  const ok = samples.filter(x => x.code === '200').length
  const ms = n => +(n / 1000).toFixed(3)
  const pct = q => ms(times[Math.ceil(q * times.length) - 1])
  return {
    requests: times.length, successes: ok, statuses,
    ...(elapsed ? { elapsedMs: +elapsed.toFixed(3), requestsPerSec: +(times.length * 1000 / elapsed).toFixed(2),
      successesPerSec: +(ok * 1000 / elapsed).toFixed(2) } : {}),
    meanMs: ms(times.reduce((a, b) => a + b, 0) / times.length),
    p50Ms: pct(0.50), p90Ms: pct(0.90), p95Ms: pct(0.95), p99Ms: pct(0.99), maxMs: ms(times.at(-1)),
  }
}

async function connectedPlayers(base, actors) {
  const sockets = []
  const events = {}
  let active = false
  function close() {
    active = false
    for (const socket of sockets) socket.disconnect()
  }
  try {
    for (let offset = 0; offset < actors.length; offset += 25) {
      await Promise.all(actors.slice(offset, offset + 25).map(actor => new Promise((resolve, reject) => {
        const socket = io(base, {
          forceNew: true, reconnection: false, transports: ['websocket'],
          auth: { token: actor.jwt }, timeout: 20000,
          // Like the requests. A server may limit the connections of one address.
          extraHeaders: { 'x-forwarded-for': actor.ip },
        })
        sockets.push(socket)
        socket.onAny(event => {
          if (active) events[event] = (events[event] ?? 0) + 1
        })
        socket.once('connect', resolve)
        socket.once('connect_error', reject)
      })))
    }
    await wait(1250)
    return {
      begin() {
        if (sockets.some(s => !s.connected)) throw Error('a socket disconnected before measurement')
        active = true
      },
      end() {
        active = false
        return { connected: sockets.length, disconnected: sockets.filter(s => !s.connected).length, events }
      },
      close,
    }
  } catch (err) {
    close()
    throw err
  }
}

async function play(base, actor, index, timeoutMs) {
  const samples = []
  for (const [position, req] of actor.trace.entries()) {
    const start = performance.now()
    let code
    try {
      const reply = await http(base, req, actor.jwt, timeoutMs)
      code = String(reply.status)
      if (!reply.json) code += ':non-json'
      else if (reply.status !== 200) code += ':' + (reply.json.error?.code ?? reply.json.code ?? 'error')
      else if (req.url.endsWith('/player') && reply.json.player?.id !== actor.id) code = 'wrong-player'
    } catch (err) {
      code = err.cause?.code ? err.name + ':' + err.cause.code : err.name
    }
    const us = Math.round((performance.now() - start) * 1000)
    samples.push({ actor: index, position, route: req.method + ' ' + req.url, code, us })
  }
  return samples
}

async function measure(base, actors, warmers, timeoutMs, live, lab) {
  // One of them goes first. The original starts its worker threads with the first travel, and
  // it refuses everybody who then waits for them longer than two seconds.
  for (const group of [warmers.slice(0, 1), warmers.slice(1)]) {
    const failed = (await Promise.all(group.map((actor, i) => play(base, actor, i, timeoutMs)))).flat()
      .find(sample => sample.code !== '200')
    if (failed) throw Error('failed before the measurement: ' + failed.route + ' ' + failed.code)
  }
  // Warm up authenticated routing and activity touches, one outstanding GET per actor.
  for (let offset = 0; offset < actors.length; offset += 25) {
    await Promise.all(actors.slice(offset, offset + 25).map(async actor => {
      const res = await http(base, actor.warm, actor.jwt)
      if (res.status !== 200 || res.json?.player?.id !== actor.id)
        throw Error('invalid authenticated warm-up response: ' + res.status)
    }))
  }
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
  store, base, redis, servers = [], selected, timeout, live: withSockets, lab,
  folder = new URL(withSockets ? './measurements/live/' : './measurements/', import.meta.url),
}) {
  const timeoutMs = Number(timeout ?? 180000)
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 300000)
    throw Error('benchmark timeout must be 1–300000 milliseconds')
  const sizes = selected.length ? selected.map(Number) : levels
  if (!sizes.every(n => levels.includes(n))) throw Error('expected 1, 10, 100 or 1000')
  const copies = servers.length > 0
  lab ??= copies ? launcher() : external
  try {
    for (const size of sizes) {
      const results = (copies ? servers : ['external']).map(name => ({ name, trials: [], raw: [] }))
      let requests
      let turn = 0
      for (let trial = 1; trial <= trials; trial++) {
        if (trial === 1 || !copies) requests = await workload(store, size)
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
            const { summary, samples } = await measure(base, actors, players.slice(size), timeoutMs, live, lab)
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
          ...about, players: size, warmUpPlayers: early, timeoutMs, cpu: cpus()[0].model,
          logicalCpus: availableParallelism(), os: release(), node: process.version, trials,
          combined: stats(raw.flat(), trials.reduce((sum, t) => sum + t.elapsedMs, 0)),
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
