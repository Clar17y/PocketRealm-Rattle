// People who look at the page before they click again. The benchmark without pauses shows how much
// work a server gets done, and this one for how many people it stays quick.
import { createHash } from 'node:crypto'
import { once } from 'node:events'
import { setTimeout as wait } from 'node:timers/promises'
import { isMainThread, parentPort, Worker, workerData } from 'node:worker_threads'
import { request } from './session.mjs'
import { ask, busy, byRoute, connectedPlayers, greet, percentile, spent, stats } from './traffic.mjs'

const minute = 60000
// What an open page of the original asks by itself (apps/web/src/app/game: useGameController.ts,
// hooks/useGamePolling.ts, hooks/useAchievements.ts). It asks for HP and resources only while they
// aren't full. Everybody here fights, so everybody asks.
const page = [
  [minute, '/turns'], [minute, '/hp'], [minute, '/resources'], [minute, '/achievements/unclaimed-count'],
  [5 * minute, '/pvp/notifications/count'], [5 * minute, '/friends/requests/incoming'],
  [5 * minute, '/friends/mail/unread-count'],
]
// Both servers refuse more requests from one address within a minute. In the lab the clock of
// this limit stands still, so it counts the whole run.
const most = 120

// All threads read the same clock.
const now = () => Number(process.hrtime.bigint()) / 1e6
async function until(moment) {
  const ms = moment - now()
  if (ms > 0) await wait(Math.ceil(ms))
}

// The clicks of one person and the requests of their page, in milliseconds after the start.
export function plan(number, { pauseMs, warmMs, measuredMs }) {
  const endMs = warmMs + measuredMs
  let drawn = 0
  // The same numbers in every run, so all servers get the same people.
  const draw = () => createHash('sha256').update(number + '/' + drawn++).digest().readUInt32BE() / 2 ** 32
  const clicks = []
  for (let at = draw() * pauseMs; at < endMs; at += (0.4 + 1.2 * draw()) * pauseMs) clicks.push(at)
  // The page was opened at some time in the last five minutes, so not all pages ask at once.
  const opened = draw() * 5 * minute
  const asks = page.flatMap(([every, path]) => {
    const moments = []
    for (let at = every - opened % every; at < endMs; at += every) moments.push([at, path])
    return moments
  })
  return { place: draw(), clicks, asks }
}

// Reads the options, and refuses a run that the servers' limit for one address would spoil.
export function schedule({ people, pause = '5', seconds = '60', timeoutMs }) {
  const steps = people.split(',').map(Number)
  if (!steps.every((n, i) => Number.isInteger(n) && n > (steps[i - 1] ?? 0) && n <= 10000))
    throw Error('--people expects rising numbers from 1 to 10000, for instance 100,250,500')
  const [pauseMs, measuredMs] = [pause, seconds].map(value => Number(value) * 1000)
  if (!(pauseMs >= 100 && pauseMs <= minute) || !(measuredMs >= 1000 && measuredMs <= 60 * minute))
    throw Error('--pause expects 0.1 to 60 seconds and --seconds 1 to 3600')
  const settings = { pauseMs, warmMs: 2 * pauseMs, measuredMs, timeoutMs }
  for (let i = 0; i < steps.at(-1); i++) {
    const { clicks, asks } = plan(i, settings)
    const requests = 1 + clicks.length + asks.length
    if (requests > most) throw Error(`one person would send ${requests} requests, and both servers refuse more ` +
      `than ${most} from one address: choose fewer --seconds or a longer --pause`)
  }
  return { steps, settings }
}

// The part of one thread. `ready` tells the others that everybody is signed in and returns the common start.
export async function visit({ base, people, from, settings }, ready) {
  const live = await connectedPlayers(base, people, from)
  try {
    live.begin()
    await greet(base, people)
    const begin = await ready()
    const end = begin + settings.warmMs + settings.measuredMs
    const samples = []
    const ms = time => +time.toFixed(1)

    async function person(actor, i) {
      const number = from + i
      const { place, clicks, asks } = plan(number, settings)
      let sent = 0
      // The measured time begins at 0, so what was wanted in the warm-up has a negative moment.
      function note(at, delay, late, reply) {
        samples.push({ actor: number, wanted: ms(at - settings.warmMs), delay, late, ...reply })
      }
      async function send(route, body, at, late) {
        const req = request(actor.ip + '/' + sent++, null, route, body, actor.ip)
        // A timer can fire a moment too early. Then the click was early, and nobody waited less for the answer.
        const delay = Math.max(0, ms(now() - begin - at))
        const reply = await ask(base, req, actor, settings.timeoutMs)
        note(at, delay, late, reply)
        return reply.code
      }
      async function click() {
        const { trace } = actor
        let step = Math.floor(place * trace.length)
        // Everybody starts in the forest, so nobody can begin with the way back to it.
        if (step === trace.findLastIndex(req => req.url.endsWith('/travel'))) step++
        let answered = begin
        for (const at of clicks) {
          const { method, url, body } = trace[step % trace.length]
          await until(begin + at)
          const late = answered > begin + at
          if (answered >= end) {
            note(at, null, late, { route: method + ' ' + url, code: 'unsent', us: null })
            continue
          }
          const code = await send(method + ' ' + url.slice('/api/v1'.length), body, at, late)
          answered = now()
          // Whoever gets no answer or hears that the server is busy clicks the same again.
          if (/^[234](?!29)/.test(code)) step++
        }
      }
      await Promise.all([click(), ...asks.map(async ([at, path]) => {
        await until(begin + at)
        await send('GET ' + path, undefined, at, false)
      })])
    }
    async function work() {
      await until(begin + settings.warmMs)
      const share = busy()
      await until(end)
      return share()
    }
    const [share] = await Promise.all([work(), ...people.map(person)])
    return { samples, sockets: live.end(), busy: share }
  } finally {
    live.close()
  }
}

async function thread(data) {
  const worker = new Worker(new URL(import.meta.url), { workerData: data })
  await once(worker, 'message')
  return {
    async visit(begin) {
      worker.postMessage(begin)
      return (await once(worker, 'message'))[0]
    },
    close: () => worker.terminate(),
  }
}

function summarize(samples, measuredMs) {
  const seconds = measuredMs / 1000
  // Somebody waits from the moment of the click, also while the answer to the one before is still open.
  const wanted = samples.filter(s => s.wanted >= 0).map(s => ({ ...s, us: s.us && Math.round(s.delay * 1000) + s.us }))
  // An answer counts when it arrives, so also the one to the last click of the warm-up.
  const arrived = samples.map(s => s.code === '200' ? s.wanted + s.delay + s.us / 1000 : -1).filter(at => at >= 0 && at < measuredMs)
  const delays = wanted.filter(s => s.us && !s.late).map(s => s.delay).sort((a, b) => a - b)
  return {
    ...stats(wanted), late: wanted.filter(s => s.late).length,
    requestsPerSec: +(wanted.length / seconds).toFixed(2), successesPerSec: +(arrived.length / seconds).toFixed(2),
    // How long after the planned moment the client itself sent.
    clientDelayP99Ms: percentile(delays, 0.99),
    byRoute: byRoute(wanted),
  }
}

// Lets everybody click for a fixed time and tells what all of them saw together.
export async function crowd(base, actors, settings, lab, open = thread, share = 500) {
  const threads = []
  try {
    // A single thread could become the limit itself, so each has its `share` of the people. They
    // sign in one after another, because a server may limit how many do that at once.
    for (let from = 0; from < actors.length; from += share)
      threads.push(await open({ base, people: actors.slice(from, from + share), from, settings }))
    const begin = now() + 100
    async function use() {
      await until(begin + settings.warmMs)
      const before = await lab.use()
      const start = now()
      await until(begin + settings.warmMs + settings.measuredMs)
      const use = spent(before, await lab.use())
      return use && { use, useMs: +(now() - start).toFixed(3) }
    }
    const [used, ...parts] = await Promise.all([use(), ...threads.map(t => t.visit(begin))])
    // The file with the samples of each person together is smaller.
    const samples = parts.flatMap(part => part.samples).sort((a, b) => a.actor - b.actor || a.wanted - b.wanted)
    const sockets = { connected: 0, disconnected: 0, events: {} }
    for (const part of parts) {
      sockets.connected += part.sockets.connected
      sockets.disconnected += part.sockets.disconnected
      for (const [event, count] of Object.entries(part.sockets.events))
        sockets.events[event] = (sockets.events[event] ?? 0) + count
    }
    // One thread can be the limit while the others still have time.
    const busiestThread = Math.max(...parts.map(part => part.busy))
    const summary = { threads: threads.length, busiestThread, ...summarize(samples, settings.measuredMs), sockets, ...used }
    return { summary, samples }
  } finally {
    await Promise.all(threads.map(t => t.close()))
  }
}

if (!isMainThread) {
  parentPort.postMessage(await visit(workerData, async () => {
    parentPort.postMessage('ready')
    return (await once(parentPort, 'message'))[0]
  }))
}
