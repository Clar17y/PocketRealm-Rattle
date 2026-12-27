import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { gzipSync, gunzipSync } from 'node:zlib'
import { PrismaClient } from '@prisma/client'

export const root = new URL('./recordings/', import.meta.url)
export const save = (name, data) => {
  mkdirSync(root, { recursive: true })
  const encoded = JSON.stringify(data, null, 2) + '\n'
  writeFileSync(new URL(name, root), name.endsWith('.gz') ? gzipSync(encoded, { level: 9 }) : encoded)
}
export const load = name => {
  const buffer = readFileSync(new URL(name, root))
  return parse((name.endsWith('.gz') ? gunzipSync(buffer) : buffer).toString('utf8'))
}
// JSON number handling must not silently round bigint columns.
export function parse(text) {
  if (!/\d{16}/.test(text)) return JSON.parse(text)
  return JSON.parse(text, (key, value, context) =>
    typeof value === 'number' && !Number.isSafeInteger(value) && /^-?\d+$/.test(context.source)
      ? JSON.rawJSON(context.source) : value)
}

const quoted = name => '"' + name.replaceAll('"', '""') + '"'
const catalog = `
SELECT c.relname AS name,
  array_agg(a.attname::text ORDER BY a.attnum) AS columns,
  array_agg(a.attname::text ORDER BY a.attnum) FILTER (WHERE a.attnum = ANY(i.indkey)) AS keys
FROM pg_class c
JOIN pg_namespace n ON n.oid=c.relnamespace
JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
LEFT JOIN pg_index i ON i.indrelid=c.oid AND i.indisprimary
WHERE n.nspname='public' AND c.relkind='r' AND c.relname <> '_prisma_migrations'
GROUP BY c.relname ORDER BY c.relname`

export async function database(url, external = false) {
  // Allow for the lock holder, four bank writers and a separate activity query.
  const observer = new URL(url)
  observer.searchParams.set('connection_limit', '10')
  const db = new PrismaClient({ datasourceUrl: observer.href })
  if (external) {
    const [row] = await db.$queryRawUnsafe('SELECT current_database()::text AS name')
    assert.equal(row.name, 'pocketrealm_parity', 'refusing a different database')
  }
  const tables = await db.$queryRawUnsafe(catalog)
  assert.equal(tables.length, 87, 'expected the original 87 tables')
  for (const table of tables) assert.ok(table.keys?.length, 'missing primary key on ' + table.name)
  // A server under test may keep in tables of its own what the original keeps in Redis.
  // An external database can hold other schemas too, so there only this name counts.
  const own = external ? "schemaname = 'rattle'" :
    "schemaname NOT LIKE 'pg\\_%' AND schemaname NOT IN ('public', 'information_schema')"
  async function ownTables() {
    const rows = await db.$queryRawUnsafe(`SELECT schemaname, tablename FROM pg_tables WHERE ${own} ORDER BY 1, 2`)
    return rows.map(t => quoted(t.schemaname) + '.' + quoted(t.tablename))
  }
  async function occupied() {
    for (const table of await ownTables())
      if ((await db.$queryRawUnsafe('SELECT 1 FROM ' + table + ' LIMIT 1')).length) return table
  }
  // One MVCC statement, including deletes, composite keys and tables unknown to the caller.
  const versions = {}
  let cache = {}
  const scan = tables.map(({ name }, index) => {
    const table = 'public.' + quoted(name)
    return `SELECT ${index} AS n, v, CASE WHEN v IS DISTINCT FROM $${index + 1}::text
        THEN (SELECT json_agg(t)::text FROM ${table} t) END AS data
      FROM (SELECT string_agg(ctid::text||':'||xmin::text, ',') AS v FROM ${table}) AS summary`
  }).join(' UNION ALL ')
  async function snapshot(client = db) {
    const records = await client.$queryRawUnsafe(scan, ...tables.map(t => versions[t.name] ?? null))
    const result = { ...cache }
    // The full ordered list of tuple locations and transaction IDs is a cache key,
    // never a substitute for the row values. A reorder only causes a cache miss.
    for (const { n, v, data } of records) {
      const { name, keys } = tables[n]
      if (v === null) delete result[name]
      else if (data !== null) result[name] = Object.fromEntries(parse(data).map(row =>
        [JSON.stringify(keys.map(k => row[k])), row]))
      versions[name] = v
    }
    cache = result
    return result
  }

  // Per phase, one statement lets PostgreSQL check even cyclic foreign keys at
  // statement end. Values go through a bound parameter, names come from the catalog.
  function write(client, changes) {
    const args = [], parts = []
    for (const { name, keys, columns } of tables) {
      const rows = changes.filter(row => row.table === name)
      if (!rows.length) continue
      const table = 'public.' + quoted(name)
      function source(rows) {
        args.push(JSON.stringify(rows))
        return `json_populate_recordset(NULL::${table}, $${args.length}::json)`
      }
      const removed = rows.filter(r => !r.after).map(r => r.before)
      const changed = rows.filter(r => r.after).map(r => r.after)
      if (removed.length) {
        const where = keys.map(k => `t.${quoted(k)}=v.${quoted(k)}`).join(' AND ')
        parts.push(`q${parts.length} AS (DELETE FROM ${table} t USING ${source(removed)} v WHERE ${where})`)
      }
      if (changed.length) {
        const sets = columns.filter(c => !keys.includes(c)).map(c => quoted(c) + '=EXCLUDED.' + quoted(c))
        const update = sets.length ? 'UPDATE SET ' + sets.join(',') : 'NOTHING'
        parts.push(`q${parts.length} AS (INSERT INTO ${table} SELECT * FROM ${source(changed)}
          ON CONFLICT (${keys.map(quoted).join(',')}) DO ${update})`)
      }
    }
    assert.ok(parts.length)
    return client.$queryRawUnsafe('WITH ' + parts.join(',') + ' SELECT 1', ...args)
  }
  // Both snapshots see the same committed state plus only this fixture's
  // writes. A concurrent server commit stays visible at the next boundary.
  async function fixture(change, guard) {
    return db.$transaction(async tx => {
      const before = await snapshot(tx)
      guard?.(before)
      const value = await change(tx)
      return { before, after: await snapshot(tx), value }
    }, { isolationLevel: 'RepeatableRead', timeout: 30000 })
  }
  async function apply(changes, { resetSpin = false, capture = false, guard } = {}) {
    if (!changes.length && !resetSpin && !capture && !guard) return
    for (const row of changes) assert.ok(tables.some(t => t.name === row.table), 'unknown fixture table')
    // Writable sibling CTEs have unspecified execution order. A fixture may
    // replace a token or friendship with a fresh PK but the same UNIQUE key.
    const removed = changes.filter(r => !r.after)
    const upserts = changes.filter(r => r.after)
    function commit(phases) {
      function statements(client) {
        const batch = phases.filter(phase => phase.length).map(phase => write(client, phase))
        // The only SERIAL in this schema. Explicit fixture inserts don't call nextval.
        if (resetSpin || changes.some(r => r.table === 'roulette_rounds'))
          batch.push(client.$queryRawUnsafe(`SELECT setval(pg_get_serial_sequence('public.roulette_rounds',
            'spin_number'), COALESCE(MAX(spin_number), 0) + 1, false) FROM public.roulette_rounds`))
        return batch
      }
      if (!capture && !guard) return db.$transaction(statements(db))
      return fixture(async tx => {
        for (const statement of statements(tx)) await statement
      }, guard)
    }
    try {
      return await commit([removed, upserts])
    } catch (err) {
      // A key rename with referencing rows needs the replacement parent in
      // place before removing the old one. The failed transaction rolled back.
      if (err.meta?.code !== '23503' || !removed.length || !upserts.length) throw err
      return commit([upserts, removed])
    }
  }
  async function reset(world) {
    // Like Redis, the tables of the server under test start every suite empty.
    for (const table of await ownTables()) await db.$executeRawUnsafe('DELETE FROM ' + table)
    if (!external) {
      // Private lab only. Recreate the same physical scan order per suite so
      // unrelated earlier scenarios or autovacuum cannot reorder tied rows.
      const names = tables.map(t => 'public.' + quoted(t.name)).join(',')
      await db.$executeRawUnsafe('TRUNCATE TABLE ' + names + ' RESTART IDENTITY')
      cache = {}
      for (const k of Object.keys(versions)) delete versions[k]
      await apply(delta({}, world))
    } else {
      // Even a rolled-back insert consumes a sequence value, leaving no row
      // from which a delta-only reset could detect the need to rewind.
      await apply(delta(await snapshot(), world), { resetSpin: true })
    }
  }
  return { db, snapshot, apply, reset, occupied, tables, fixture }
}

export function rowKey(tables, { table, before, after }) {
  const { keys } = tables.find(t => t.name === table)
  return Object.fromEntries(keys.map(k => [k, (before ?? after)[k]]))
}

export function applyRows(state, tables, rows = []) {
  for (const { table, before, after } of rows) {
    const { keys } = tables.find(t => t.name === table)
    const key = JSON.stringify(keys.map(k => (after ?? before)[k]))
    state[table] ??= {}
    if (after) state[table][key] = after
    else delete state[table][key]
  }
}

export function delta(old, current) {
  const changes = []
  for (const table of [...new Set([...Object.keys(old), ...Object.keys(current)])].sort()) {
    if (old[table] === current[table]) continue
    const from = old[table] ?? {}, to = current[table] ?? {}
    for (const key of new Set([...Object.keys(from), ...Object.keys(to)])) {
      const before = from[key], after = to[key]
      if (!isDeepStrictEqual(before, after)) changes.push({ table, before: before ?? null, after: after ?? null })
    }
  }
  return changes
}
