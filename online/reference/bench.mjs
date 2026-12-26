import { performance } from 'node:perf_hooks'
import { io } from 'socket.io-client'
import { availableParallelism, cpus, release } from 'node:os'
import { mkdirSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { setTimeout as wait } from 'node:timers/promises'
import { http, request, serve, token } from './session.mjs'
import { load } from './storage.mjs'

const trials = 3
const levels = [1, 10, 100, 1000]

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

async function workload(store, size, trial) {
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
  for (let i = 0; i < size; ++i) {
    const { actor, rows } = clonePlayer(template, a, i + 1)
    batch.push(...rows)
    if ((i + 1) % 100 === 0 || i === size - 1) {
      await store.apply(batch)
      batch = []
    }
    const ip = '10.' + (trial * 10 + levels.indexOf(size)) + '.' + Math.floor(i / 250) + '.' + (i % 250 + 1)
    const build = ([route, body], index) => request('load/' + trial + '/' + i + '/' + index, null, route, body, ip)
    actors.push({ jwt: token(actor), id: actor.id, warm: build(['GET /player'], -1), trace: journey.map(build) })
  }
  return actors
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

async function measure(base, actors, timeoutMs, live) {
  // Warm up authenticated routing and activity touches, one outstanding GET per actor.
  for (let offset = 0; offset < actors.length; offset += 25) {
    await Promise.all(actors.slice(offset, offset + 25).map(async actor => {
      const res = await http(base, actor.warm, actor.jwt)
      if (res.status !== 200 || res.json?.player?.id !== actor.id)
        throw Error('invalid authenticated warm-up response: ' + res.status)
    }))
  }
  await wait(500)
  live?.begin()
  const begin = performance.now()
  const groups = await Promise.all(actors.map(async (actor, index) => {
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
  }))
  const elapsed = performance.now() - begin
  const sockets = live?.end()
  const samples = groups.flat()
  const byRoute = Object.fromEntries(Object.entries(Object.groupBy(samples, r => r.route))
    .map(([route, rows]) => [route, stats(rows)]))
  return { summary: { ...stats(samples, elapsed), byRoute, ...(sockets && { sockets }) }, samples }
}

export async function benchmark(store, base, external, redis, selected, deadline, withSockets) {
  const folder = new URL(withSockets ? './measurements/live/' : './measurements/', import.meta.url)
  const timeoutMs = Number(deadline ?? 180000)
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 300000)
    throw Error('benchmark timeout must be 1–300000 milliseconds')
  const sizes = selected.length ? selected.map(Number) : levels
  if (!sizes.every(n => levels.includes(n))) throw Error('expected 1, 10, 100 or 1000')
  mkdirSync(folder, { recursive: true })
  for (const size of sizes) {
    const report = {
      players: size, timeoutMs, cpu: cpus()[0].model, logicalCpus: availableParallelism(),
      os: release(), node: process.version, trials: [],
    }
    const raw = []
    for (let trial = 1; trial <= trials; trial++) {
      const actors = await workload(store, size, trial)
      if (redis) await redis.flushdb()
      const stop = external ? null : await serve(true)
      let live
      try {
        if (withSockets) live = await connectedPlayers(base, actors)
        const { summary, samples } = await measure(base, actors, timeoutMs, live)
        report.trials.push(summary)
        raw.push(samples)
        console.error(size, trial, summary.requestsPerSec, 'req/s', summary.p95Ms, 'ms p95', summary.statuses)
      } finally {
        live?.close()
        if (stop) await stop()
      }
    }
    report.combined = stats(raw.flat(), report.trials.reduce((sum, t) => sum + t.elapsedMs, 0))
    const file = suffix => new URL(String(size) + suffix, folder)
    writeFileSync(file('.json'), JSON.stringify(report, null, 2) + '\n')
    writeFileSync(file('.samples.json.gz'), gzipSync(JSON.stringify(raw)))
  }
}
