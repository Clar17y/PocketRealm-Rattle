import { parseArgs } from 'node:util'
import { readdirSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import Redis from 'ioredis'
import { database, root } from './storage.mjs'
import { original, serve } from './session.mjs'
import { seedWorld, registerFixtures, prepare, pristine } from './fixtures.mjs'
import { record } from './record.mjs'
import { replay } from './replay.mjs'

const { values, positionals } = parseArgs({
  allowPositionals: true, options: {
    'timeout-ms': { type: 'string' }, live: { type: 'boolean' },
    url: { type: 'string' }, database: { type: 'string' }, redis: { type: 'string' }, fresh: { type: 'boolean' },
  },
})
const [action, ...selection] = positionals
const external = Boolean(values.url || values.database || values.redis)
if (!['record', 'replay', 'bench', 'test'].includes(action)) throw Error('expected record, replay, test or bench')
if (values.fresh && (action !== 'record' || selection.length))
  throw Error('regenerate every suite together with record --fresh')
const base = values.url?.replace(/\/$/, '') ?? original
const dbUrl = values.database ?? process.env.DATABASE_URL
if (external) {
  if (!values.url || !values.database || !['replay', 'bench'].includes(action))
    throw Error('specify both --url and --database for replay or bench')
  if (!/^https?:$/.test(new URL(base).protocol) || !/^postgres(ql)?:$/.test(new URL(dbUrl).protocol))
    throw Error('expected an HTTP(S) origin and PostgreSQL URL')
  if (values.redis && !/^rediss?:$/.test(new URL(values.redis).protocol))
    throw Error('expected a Redis URL')
  for (const url of [base, dbUrl, values.redis].filter(Boolean)) {
    if (/(^|\.)(pocketrealm\.gg|onrender\.com|render\.com|neon\.tech|upstash\.io|upstash\.com|vercel\.app|vercel\.com)$/i
      .test(new URL(url).hostname.replace(/\.$/, ''))) throw Error('not a disposable parity endpoint')
  }
} else if (dbUrl !== 'postgresql://postgres@127.0.0.1:5432/pocketrealm_parity' ||
           process.env.REDIS_URL !== 'redis://127.0.0.1:6379/0' || !process.env.CLOCK_BASE64) {
  throw Error('local actions require the disposable lab')
}
if (action !== 'bench' && (values['timeout-ms'] || values.live)) throw Error('benchmark options require bench')
for (const name of selection) if (action !== 'bench' && !/^[a-z][a-z0-9-]*$/.test(name)) throw Error('invalid suite')
const store = await database(dbUrl)
const redis = external && !values.redis ? null :
  new Redis(values.redis ?? process.env.REDIS_URL, { maxRetriesPerRequest: 2 })
try {
  if (external && !pristine(await store.snapshot()))
    throw Error('expected an empty disposable migrated database, refusing to replace existing data')
  if (external && redis && await redis.dbsize() !== 0)
    throw Error('expected empty disposable Redis database, refusing to replace existing keys')
  if (action === 'record' && values.fresh) {
    await seedWorld(store)
    await registerFixtures(store)
  }
  if (action === 'record') execFileSync(process.execPath, ['reference/inventory.cjs'], { stdio: 'inherit' })
  const names = action === 'record' ? readdirSync(new URL('./cases/', import.meta.url))
    .filter(n => n.endsWith('.mjs')).map(n => n.slice(0, -4)) :
    readdirSync(root).filter(n => n.endsWith('.json.gz') && !['world.json.gz', 'players.json.gz', 'migrated.json.gz'].includes(n))
      .map(n => n.slice(0, -8))
  const suites = selection.length ? selection : ['journey', ...names.filter(s => s !== 'journey').sort()]
  if (action === 'bench') {
    const { benchmark } = await import('./bench.mjs')
    await benchmark(store, base, external, redis, selection, values['timeout-ms'], values.live)
  } else if (action === 'test') {
    const { selfTest } = await import('./test.mjs')
    await selfTest(store, redis)
  } else {
    for (const suite of suites)
      if (!names.includes(suite)) throw Error('unknown suite ' + suite)
    for (const suite of suites) {
      let close
      try {
        const users = await prepare(store, suite)
        if (redis) await redis.flushdb()
        if (!external) close = await serve(false, suite)
        if (action === 'record') await record(suite, store, users, redis)
        else if ((await replay(suite, store, users, base, undefined, redis)).length) process.exitCode ||= 1
      } catch (err) {
        console.error('FAILED', suite, err.stack)
        process.exitCode = 2
      } finally {
        if (close) await close()
      }
    }
  }
} finally {
  await store.db.$disconnect()
  redis?.disconnect()
}
