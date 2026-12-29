import { setTimeout as wait } from 'node:timers/promises'
import { arrange, enabled } from './services.mjs'
import { delta } from './storage.mjs'

export async function applyCache(redis, changes) {
  if (!changes?.length) return
  if (!redis) throw Error('this fixture needs --redis for a disposable Redis 7 database')
  for (const { key, value, type } of changes) {
    if (!/^(roulette:(current_round|resolved_round|lock:[a-f0-9-]+)|(pending_loot|encounter-combat):[a-f0-9-]+:[a-f0-9-]+)$/.test(key))
      throw Error('unknown cache fixture key')
    if (value === null) await redis.del(key)
    else if (type === 'list') {
      // A wrong Redis type causes a real GET failure without taking another
      // process offline or changing the server's configuration.
      await redis.del(key)
      await redis.lpush(key, JSON.stringify(value))
      await redis.expire(key, 600)
    } else await redis.set(key, JSON.stringify(value), 'EX', 600)
  }
}

// Four sessions advance only the original fractional progress field, one
// committed change at a time, until the request is answered. No triggers or
// mocks. The loop runs in PostgreSQL, so that a busy client leaves no gap, and
// the request waits until all four run. The advisory lock is free again after
// the answer. A writer stops after a full hundred, so the field ends where it
// began.
async function contend(db, { playerId, clients }, send) {
  if (clients !== 4 || !/^[0-9a-f-]{36}$/.test(playerId)) throw Error('invalid bank contention fixture')
  const writer = `DO $$ BEGIN
    LOOP
      FOR i IN 1..100 LOOP
        UPDATE public.turn_banks SET regen_progress = (regen_progress + 1) % 100 WHERE player_id = '${playerId}';
        IF NOT FOUND THEN RAISE EXCEPTION 'missing turn bank in contention fixture'; END IF;
        COMMIT;
      END LOOP;
      EXIT WHEN pg_try_advisory_xact_lock(49224);
      COMMIT;
    END LOOP;
  END $$`
  let writers
  try {
    return await db.$transaction(async tx => {
      await tx.$executeRawUnsafe('SELECT pg_advisory_xact_lock(49224)')
      writers = Promise.allSettled(Array.from({ length: clients }, () => db.$executeRawUnsafe(writer)))
      const deadline = performance.now() + 10000
      for (let running = 0; running < clients; await wait(5)) {
        if (performance.now() > deadline) throw Error('the bank writers did not start')
        running = (await db.$queryRawUnsafe(
          `SELECT count(*)::int AS n FROM pg_stat_activity WHERE state = 'active' AND query LIKE 'DO $$%'`))[0].n
      }
      return send()
    }, { timeout: 30000 })
  } finally {
    const failed = (await writers)?.find(r => r.status === 'rejected')
    if (failed) throw failed.reason
  }
}

// Make the second read see a real committed change. Wait for a conflict on
// this transaction's own row lock, never for a particular SQL string.
async function interleave(db, change, send) {
  let pending, finished = false
  try {
    await db.$transaction(async tx => {
      const sql = {
        bracket: 'SELECT player_id FROM public.turn_banks WHERE player_id=$1 FOR UPDATE',
        expedition: 'SELECT id FROM public.guild_expeditions WHERE id=$1 FOR UPDATE',
      }[change.kind]
      if (typeof sql !== 'string' || (await tx.$queryRawUnsafe(sql, change.lock)).length !== 1)
        throw Error('missing concurrency fixture')
      pending = send().finally(() => { finished = true })
      pending.catch(() => {}) // awaited below, after releasing the lock
      const deadline = performance.now() + 2500
      while (!finished && performance.now() < deadline) {
        const [row] = await tx.$queryRawUnsafe(`SELECT EXISTS (
          SELECT 1 FROM pg_locks WHERE NOT granted
          AND pg_backend_pid() = ANY(pg_blocking_pids(pid))) AS blocked`)
        if (row.blocked) {
          if (change.kind === 'bracket') {
            // Without a date Prisma's engine sets one, and on glibc that comes from the real clock.
            const data = { rating: 1500, bestRating: 1500, updatedAt: new Date() }
            await tx.pvpRating.update({ where: { playerId: change.defender }, data })
          } else {
            await tx.guildExpedition.update({ where: { id: change.lock }, data: { roundNumber: 1 } })
          }
          break
        }
        await wait(5)
      }
    }, { timeout: 5000 })
  } finally {
    if (pending) await pending.catch(() => {})
  }
  return pending
}

// Socket callbacks always append to the current inbox. Hand off each inbox
// exactly once, including messages received while the caller compares results.
export function takeMessages(clients, concurrent = false) {
  const delivered = clients.messages
  clients.messages = {}
  return arrange(delivered, concurrent)
}

export async function boundary(store, clients, previous) {
  // A 150 ms timer can outlive the ordinary 65 + 30 ms quiet check.
  if (previous) await wait(100)
  const after = await store.snapshot()
  return { after, rows: delta(previous ?? after, after), messages: takeMessages(clients) }
}

export async function observe(clients, store, requests, before) {
  if (requests.length > 1 && requests.some(r => r.bankWriters)) throw Error('invalid bank contention fixture')
  const running = requests.map(async req => {
    if (req.delayMs) await wait(req.delayMs)
    // Only a failed client request can stand in for a candidate answer.
    async function send() {
      try {
        return await clients.play(req)
      } catch (err) {
        if (!clients.lenient) throw err
        return { transportError: err.message }
      }
    }
    if (req.interleave) return interleave(store.db, req.interleave, send)
    if (req.bankWriters) return contend(store.db, req.bankWriters, send)
    return send()
  })
  const settled = await Promise.allSettled(running)
  const failed = settled.find(r => r.status === 'rejected')
  if (failed) throw failed.reason
  const responses = settled.map(r => r.value)
  const presence = requests.some(r => r.bind || ['chat:refresh-rooms', 'chat:switch-zone'].includes(r.event) ||
    /\/auth\/(logout|switch-player|join-season|change-password|reset-password)$/.test(r.url))
  const scheduler = requests.some(r =>
    /\/auth\/(login|register|forgot-password|change-email|refresh|resend-verification)$/.test(r.url))
  // A push leaves only after the answer and needs a new connection.
  await wait(presence ? 1250 : scheduler ? 650 : enabled ? 300 : requests.some(r => r.event) ? 180 : 65)
  let current = await store.snapshot()
  for (let i = 0; i < 20; ++i) {
    const count = JSON.stringify(clients.messages)
    await wait(30)
    const after = await store.snapshot()
    if (!delta(current, after).length && count === JSON.stringify(clients.messages)) {
      const result = { responses, messages: takeMessages(clients, requests.length > 1), rows: delta(before, after) }
      return { result, after }
    }
    current = after
  }
  throw Error('ongoing changes after response to ' + (requests[0].url ?? requests[0].event))
}
