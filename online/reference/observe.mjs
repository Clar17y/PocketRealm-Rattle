import { setTimeout as wait } from 'node:timers/promises'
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

// Advance only the original fractional progress field, one committed change
// at a time. No triggers or mocks. Both writers finish before the after-image.
async function changeProgress(db, playerId, count) {
  for (let i = 0; i < count; ++i) {
    const changed = await db.$executeRawUnsafe(
      'UPDATE public.turn_banks SET regen_progress = (regen_progress + 1) % 100 WHERE player_id = $1',
      playerId)
    if (changed !== 1) throw Error('missing turn bank in contention fixture')
  }
}

// Make the second read see a real committed change. Wait for a conflict on
// this transaction's own row lock, never for a particular SQL string.
async function interleave(db, clients, req) {
  const change = req.interleave
  let pending, finished = false
  try {
    await db.$transaction(async tx => {
      const sql = {
        bracket: 'SELECT player_id FROM public.turn_banks WHERE player_id=$1 FOR UPDATE',
        expedition: 'SELECT id FROM public.guild_expeditions WHERE id=$1 FOR UPDATE',
      }[change.kind]
      if (typeof sql !== 'string' || (await tx.$queryRawUnsafe(sql, change.lock)).length !== 1)
        throw Error('missing concurrency fixture')
      pending = clients.play(req).finally(() => { finished = true })
      pending.catch(() => {}) // awaited below, after releasing the lock
      const deadline = performance.now() + 2500
      while (!finished && performance.now() < deadline) {
        const [row] = await tx.$queryRawUnsafe(`SELECT EXISTS (
          SELECT 1 FROM pg_locks WHERE NOT granted
          AND pg_backend_pid() = ANY(pg_blocking_pids(pid))) AS blocked`)
        if (row.blocked) {
          if (change.kind === 'bracket') {
            await tx.pvpRating.update({ where: { playerId: change.defender }, data: { rating: 1500 } })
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

// A response can precede a commit, broadcast or fire-and-forget update. Require
// two quiet samples; report an unsettled case instead of charging it to the next.
export async function observe(clients, store, requests, before, replay = false) {
  clients.messages = {}
  const bank = requests[0].bankWriters
  if (bank && (requests.length !== 1 || bank.clients !== 2 || bank.increments !== 425))
    throw Error('invalid bank contention fixture')
  const running = requests.map(async req => {
    try {
      if (req.delayMs) await wait(req.delayMs)
      if (req.interleave) return await interleave(store.db, clients, req)
      return await clients.play(req)
    } catch (err) {
      if (!replay) throw err
      return { transportError: err.message }
    }
  })
  if (bank) {
    for (let i = 0; i < bank.clients; i++)
      running.push(changeProgress(store.db, bank.playerId, bank.increments))
  }
  const settled = await Promise.allSettled(running)
  const failed = settled.find(r => r.status === 'rejected')
  if (failed) throw failed.reason
  const responses = settled.slice(0, requests.length).map(r => r.value)
  const presence = requests.some(r => r.bind || ['chat:refresh-rooms', 'chat:switch-zone'].includes(r.event) ||
    /\/auth\/(logout|switch-player|join-season|change-password|reset-password)$/.test(r.url))
  const scheduler = requests.some(r => r.url?.endsWith('/auth/login') || r.url?.endsWith('/auth/register') || r.url?.endsWith('/auth/forgot-password') || r.url?.endsWith('/auth/change-email'))
  await wait(presence ? 1250 : scheduler ? 650 : requests.some(r => r.event) ? 180 : 65)
  let current = await store.snapshot()
  for (let i = 0; i < 20; ++i) {
    const count = JSON.stringify(clients.messages)
    await wait(30)
    const after = await store.snapshot()
    if (!delta(current, after).length && count === JSON.stringify(clients.messages)) {
      const result = { responses, messages: clients.messages, rows: delta(before, after) }
      clients.messages = {}
      return { result, after }
    }
    current = after
  }
  throw Error('ongoing changes after response to ' + (requests[0].url ?? requests[0].event))
}
