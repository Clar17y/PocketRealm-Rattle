// What both benchmarks send and count.
import { performance } from 'node:perf_hooks'
import { setTimeout as wait } from 'node:timers/promises'
import { io } from 'socket.io-client'
import { http } from './session.mjs'

// The server failed so badly that it can't be measured. That is a result, and any other error is a fault of
// the lab. An error that leaves a thread keeps its name but not its class, so check the name.
export class Breakdown extends Error {
  name = 'Breakdown'
}

// Sends one request with the timer. The code is 200, another status with the reason of the server,
// or the kind of failure without an answer.
export async function ask(base, req, actor, timeoutMs) {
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
  return { route: req.method + ' ' + req.url, code, us: Math.round((performance.now() - start) * 1000) }
}

// Warm up authenticated routing and activity touches, one outstanding GET per actor.
export async function greet(base, actors) {
  for (let offset = 0; offset < actors.length; offset += 25) {
    await Promise.all(actors.slice(offset, offset + 25).map(async actor => {
      const { route, code } = await ask(base, actor.warm, actor)
      if (code !== '200') throw new Breakdown('the first ' + route + ' of somebody failed with ' + code)
    }))
  }
}

// `others` counts the live connections that other threads hold already.
export async function connectedPlayers(base, actors, others = 0) {
  const sockets = []
  const events = {}
  let active = false
  function close() {
    active = false
    for (const socket of sockets) socket.disconnect()
  }
  try {
    for (let offset = 0; offset < actors.length; offset += 25) {
      const tries = await Promise.allSettled(actors.slice(offset, offset + 25).map(actor => new Promise((resolve, reject) => {
        const socket = io(base, {
          forceNew: true, reconnection: false, transports: ['websocket'],
          auth: { token: actor.jwt },
          // Like the requests. A server may limit the connections of one address.
          extraHeaders: { 'x-forwarded-for': actor.ip },
        })
        sockets.push(socket)
        socket.onAny(event => {
          if (active) events[event] = (events[event] ?? 0) + 1
        })
        socket.once('connect', resolve)
        socket.once('connect_error', reject)
        // A full server can also take the connection and then close it at once or never say a word.
        socket.once('disconnect', reason => reject(Error(reason)))
        setTimeout(reject, 20000, Error('timeout')).unref()
      })))
      const { reason } = tries.find(({ status }) => status === 'rejected') ?? {}
      if (reason) {
        const open = others + sockets.filter(s => s.connected).length
        throw new Breakdown(`it had ${open} live connections when one failed (${reason.description?.message ?? reason.message})`)
      }
    }
    await wait(1250)
    return {
      begin() {
        const lost = sockets.filter(s => !s.connected).length
        if (lost) throw new Breakdown(`it dropped ${lost} live connections before the measurement`)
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

// CPU time during the measurement and memory right after it. A server that has gone has no counters.
export function spent(before, after) {
  return before && after && Object.fromEntries(Object.entries(after).map(([name, { cpuUs, memoryBytes }]) =>
    [name, { cpuMs: (cpuUs - before[name].cpuUs) / 1000, memoryMiB: +(memoryBytes / 2 ** 20).toFixed(1) }]))
}

// The share of the time from this call to that of the result in which the calling thread was busy.
export function busy() {
  const begin = performance.now(), before = process.threadCpuUsage()
  return () => {
    const { user, system } = process.threadCpuUsage(before)
    return +((user + system) / 1000 / (performance.now() - begin)).toFixed(3)
  }
}

export const percentile = (sorted, share) => sorted[Math.ceil(share * sorted.length) - 1]

export const byRoute = samples => Object.fromEntries(Object.entries(Object.groupBy(samples, s => s.route))
  .map(([route, rows]) => [route, stats(rows)]))

// A request that was never sent has no time and waits longer than all others. JSON writes that as null.
export function stats(samples, elapsed) {
  const times = samples.map(x => x.us ?? Infinity).sort((a, b) => a - b)
  const statuses = {}
  for (const { code } of samples) statuses[code] = (statuses[code] ?? 0) + 1
  const ok = statuses['200'] ?? 0
  const ms = n => +(n / 1000).toFixed(3)
  const pct = share => ms(percentile(times, share))
  return {
    requests: times.length, successes: ok, statuses,
    ...(elapsed ? { elapsedMs: +elapsed.toFixed(3), requestsPerSec: +(times.length * 1000 / elapsed).toFixed(2),
      successesPerSec: +(ok * 1000 / elapsed).toFixed(2) } : {}),
    meanMs: ms(times.reduce((a, b) => a + b, 0) / times.length),
    p50Ms: pct(0.50), p90Ms: pct(0.90), p95Ms: pct(0.95), p99Ms: pct(0.99), maxMs: ms(times.at(-1)),
  }
}
