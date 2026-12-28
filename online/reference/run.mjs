import { parseArgs } from 'node:util'
import { appendFileSync, readdirSync, writeFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { enabled, needsServices, startServices } from './services.mjs'
import { checkDatabase, isLocalLab, proveTarget } from './target.mjs'

async function main() {
  const { values, positionals, tokens } = parseArgs({
    allowPositionals: true, tokens: true, options: {
      'timeout-ms': { type: 'string' }, live: { type: 'boolean' },
      people: { type: 'string' }, pause: { type: 'string' }, seconds: { type: 'string' }, reverse: { type: 'boolean' },
      url: { type: 'string' }, database: { type: 'string' }, redis: { type: 'string' }, fresh: { type: 'boolean' },
    },
  })
  const [action, ...selection] = positionals
  const fixturesOnly = action === 'record' && selection.length === 2 &&
    selection[0] === 'world' && selection[1] === 'players'
  const external = ['url', 'database', 'redis'].some(key => Object.hasOwn(values, key))
  const candidate = external || process.env.REFERENCE_NATIVE === '1'
  if (!['record', 'replay', 'bench', 'test'].includes(action)) throw Error('expected record, replay, test or bench')
  if (values.fresh && (action !== 'record' || selection.length))
    throw Error('regenerate every suite together with record --fresh')
  const dbUrl = values.database ?? process.env.DATABASE_URL
  if (external) {
    for (const token of tokens)
      if (token.kind === 'option' && token.name === 'database') checkDatabase(token.value)
    if (!values.url || !values.database || !values.redis || !['replay', 'bench'].includes(action))
      throw Error('specify --url, --database and disposable --redis for replay or bench')
    const url = new URL(values.url)
    if (!/^https?:$/.test(url.protocol) || url.pathname !== '/' || url.search || url.hash || url.username || url.password)
      throw Error('expected an HTTP(S) origin and PostgreSQL URL')
    if (!/^rediss?:$/.test(new URL(values.redis).protocol))
      throw Error('expected a Redis URL')
    for (const url of [values.url, dbUrl, values.redis]) {
      if (/(^|\.)(pocketrealm\.gg|onrender\.com|render\.com|neon\.tech|upstash\.io|upstash\.com|vercel\.app|vercel\.com)$/i
        .test(new URL(url).hostname.replace(/\.$/, ''))) throw Error('not a disposable parity endpoint')
    }
  } else if (!isLocalLab(dbUrl) || process.env.REDIS_URL !== 'redis://127.0.0.1:6379/0') {
    throw Error('local actions require the disposable lab')
  }
  const { live, people, pause, seconds, reverse, 'timeout-ms': timeout } = values
  if (action !== 'bench' && (timeout || live || reverse || people !== undefined)) throw Error('benchmark options require bench')
  if ((pause || seconds) && people === undefined) throw Error('--pause and --seconds require --people')
  const names = readdirSync(new URL('./cases/', import.meta.url))
    .filter(n => n.endsWith('.mjs')).map(n => n.slice(0, -4)).filter(n => needsServices(n) === enabled)
  const suites = fixturesOnly ? [] :
    selection.length ? selection : [...names.filter(s => s === 'journey'), ...names.filter(s => s !== 'journey').sort()]
  if (action === 'record' || action === 'replay') {
    for (const suite of suites)
      if (!/^[a-z][a-z0-9-]*$/.test(suite) || !names.includes(suite)) throw Error('unknown suite ' + suite)
  }
  const { default: Redis } = await import('ioredis')
  const { database } = await import('./storage.mjs')
  const { http, request, original, serve } = await import('./session.mjs')
  const base = values.url?.replace(/\/$/, '') ?? original
  const store = await database(dbUrl, external)
  const redis = new Redis(values.redis ?? process.env.REDIS_URL, { maxRetriesPerRequest: 2 })
  const stopServices = enabled ? await startServices() : null
  try {
    if (fixturesOnly || values.fresh) {
      const { seedWorld, registerFixtures } = await import('./fixtures.mjs')
      await seedWorld(store)
      await registerFixtures(store)
    }
    if (action === 'record') execFileSync(process.execPath, ['reference/inventory.cjs'], { stdio: 'inherit' })
    if (external) {
      const { default: bcrypt } = await import('bcrypt')
      const { pristine } = await import('./fixtures.mjs')
      const initial = await store.snapshot()
      if (!pristine(initial))
        throw Error('expected an empty disposable migrated database, refusing to replace existing data')
      if (await redis.dbsize() !== 0)
        throw Error('expected empty disposable Redis database, refusing to replace existing keys')
      const kept = await store.occupied()
      if (kept) throw Error('expected no rows of the server itself, refusing to delete those in ' + kept)
      await proveTarget(store, redis, initial, (body, ip) =>
        http(base, request('database-proof', null, 'POST /auth/login', body, ip)), bcrypt.hash)
    }
    if (action === 'bench') {
      const { benchmark } = await import('./bench.mjs')
      await benchmark({ store, base, redis, external, selected: selection, timeout, live, people, pause, seconds, reverse })
    } else if (action === 'test') {
      const { selfTest } = await import('./test.mjs')
      await selfTest(store, redis)
    } else {
      const { prepare } = await import('./fixtures.mjs')
      const { record, recordWithRetries } = await import('./record.mjs')
      const { replay, replayOpeningFailure } = await import('./replay.mjs')
      const failed = new Set()
      const manifest = action === 'record' && process.env.REFERENCE_LAUNCHER === '1'
      if (manifest) writeFileSync('/tmp/recorded-suites', '')
      for (const suite of suites) {
        async function attempt() {
          let users, close
          let phase = 'suite setup'
          try {
            users = await prepare(store, suite)
            await redis.flushdb()
            phase = 'server startup'
            if (!candidate) close = await serve(suite)
          } catch (cause) {
            if (action !== 'replay') throw cause
            throw replayOpeningFailure(suite, phase, cause)
          }
          try {
            if (action === 'record') await record(suite, store, users, redis, failed)
            else if ((await replay(suite, store, users, base, undefined, redis)).length) process.exitCode ||= 1
          } finally {
            if (close) await close()
          }
        }
        try {
          if (action === 'record') {
            await recordWithRetries(suite, attempt)
            if (manifest) appendFileSync('/tmp/recorded-suites', suite + '\n')
          } else await attempt()
        } catch (err) {
          // Independent suites still count. Never derive a probe from a stale recording.
          failed.add(suite)
          console.error('FAILED', suite, err)
          process.exitCode = 2
        }
      }
    }
  } finally {
    stopServices?.()
    redis.disconnect()
    await store.db.$disconnect()
  }
  // A failed docker exec can also return 1. Confirm a completed comparison
  // to the launcher only after every selected suite and disconnect succeeded.
  if (process.exitCode === 1 && process.env.REFERENCE_LAUNCHER === '1')
    writeFileSync('/tmp/replay-differences', '')
}

main().catch(err => {
  console.error(err)
  process.exitCode = 2
})
