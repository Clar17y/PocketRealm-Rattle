import { randomUUID } from 'node:crypto'
import { isDeepStrictEqual } from 'node:util'
import { setTimeout as wait } from 'node:timers/promises'

// A benchmark prepares its data in a second database. Each server gets a copy under the usual name.
export function isLocalLab(url) {
  return /^postgresql:\/\/postgres@127\.0\.0\.1:5432\/pocketrealm_parity(_fixture)?$/.test(url) &&
    !!process.env.CLOCK_BASE64
}

export function checkDatabase(url) {
  const parsed = new URL(url)
  if (!/^postgres(ql)?:$/.test(parsed.protocol) || !parsed.hostname ||
      parsed.pathname !== '/pocketrealm_parity' ||
      !/^postgres(?:ql)?:\/\/[^/?#]+\/pocketrealm_parity(?:\?|$)/.test(url) ||
      parsed.searchParams.getAll('schema').some(s => s !== 'public'))
    throw Error('expected a PostgreSQL URL for pocketrealm_parity')
}

// The global limiter lives in the server process. Reserve a source address
// outside both the recorded request ranges and the load generator's range.
export async function proveTarget(store, redis, initial, login, hash) {
  const { db } = store
  const [spin] = await db.$queryRawUnsafe(
    'SELECT last_value, is_called FROM public.roulette_rounds_spin_number_seq')
  const id = randomUUID()
  const username = 'Probe' + id.slice(0, 8)
  const email = id + '@example.invalid'
  const password = randomUUID()
  const passwordHash = await hash(password, 10)
  try {
    await db.account.create({ data: {
      id: randomUUID(), email, passwordHash, emailVerified: true,
      players: { create: { id, username } },
    } })
    const reply = await login({ email, password }, '198.51.100.254')
    if (reply.status !== 200 || reply.json?.player?.id !== id || reply.json.player.username !== username)
      throw Error('login did not return the random player from --database, refusing this --url')
  } finally {
    // Login can enqueue world events even if the HTTP client lost the reply.
    await wait(650)
    try {
      try {
        await store.reset(initial)
      } finally {
        await db.$queryRawUnsafe(
          "SELECT setval('public.roulette_rounds_spin_number_seq', $1, $2)", spin.last_value, spin.is_called)
      }
      if (!isDeepStrictEqual(initial, await store.snapshot())) throw Error('login probe cleanup failed')
    } finally {
      await redis.flushdb()
    }
  }
}
