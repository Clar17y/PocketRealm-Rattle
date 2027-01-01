import { createHash, createHmac } from 'node:crypto'
import { isDeepStrictEqual } from 'node:util'
import jwt from 'jsonwebtoken'
import bcrypt from 'bcrypt'
import { enabled } from './services.mjs'
import { secret, now } from './session.mjs'

const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/i
const cuid = /^c[a-z0-9]{24}$/
const ticket = /^SUP-[A-F0-9]{8}$/
const embedded = /[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}|SUP-[A-F0-9]{8}|\bc[a-z0-9]{24}\b/ig
const sha = text => createHash('sha256').update(text).digest('hex')
const linkCode = /^[A-Z0-9]{8}$/
const keyed = code => createHmac('sha256', process.env.DISCORD_LINK_CODE_SECRET).update(code).digest('hex')
export const pointer = key => String(key).replaceAll('~', '~0').replaceAll('/', '~1')
const object = x => x !== null && typeof x === 'object'
const absent = { $absent: true }

export function differences(expected, actual, path = '', output = []) {
  if (Object.is(expected, actual)) return output
  if (object(expected) && object(actual) && Array.isArray(expected) === Array.isArray(actual)) {
    for (const k of new Set([...Object.keys(expected), ...Object.keys(actual)]))
      differences(Object.hasOwn(expected, k) ? expected[k] : undefined,
        Object.hasOwn(actual, k) ? actual[k] : undefined, path + '/' + pointer(k), output)
  } else {
    output.push({ path, expected: expected === undefined ? absent : expected,
      actual: actual === undefined ? absent : actual })
  }
  return output
}

function translate(value, map) {
  if (typeof value === 'string') return map.get(value) ?? value.replace(embedded, id => map.get(id) ?? id)
  if (Array.isArray(value)) return value.map(v => translate(v, map))
  if (object(value) && !JSON.isRawJSON(value))
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [translate(k, map), translate(v, map)]))
  return value
}

// The original asks for these items without an order, so PostgreSQL may return them in any.
const unordered = new Set(['inventoryAdded', 'inventoryUpdated'])

// Items sort by all but their IDs. Of two that are otherwise equal, the IDs decide that both servers
// know: `known` writes such an ID as the candidate does and leaves a new one out.
function arranged(value, known) {
  if (Array.isArray(value)) return value.map(v => arranged(v, known))
  if (!object(value) || JSON.isRawJSON(value)) return value
  const place = item => ['', known].map(id => JSON.stringify(item).replace(embedded, id)).join('\n')
  return Object.fromEntries(Object.entries(value).map(([key, inner]) => [key,
    unordered.has(key) && Array.isArray(inner)
      ? inner.toSorted((a, b) => place(a) < place(b) ? -1 : place(a) > place(b) ? 1 : 0) : arranged(inner, known)]))
}

function walkPair(a, b, fn) {
  if (object(a) && object(b)) {
    for (const k of Object.keys(a)) walkPair(a[k], b[k], fn)
  } else if (typeof a === 'string' && typeof b === 'string') fn(a, b)
}

// Keep a one-to-one mapping across responses, live deliveries, foreign keys,
// future URLs and fixture changes. Never generalise numbers or timestamps.
export class Comparator {
  constructor(base, tables) {
    this.fixed = new Set(JSON.stringify(base).match(embedded) ?? [])
    this.tables = tables
    this.forward = new Map()
    this.inverse = new Map()
  }

  materialize(value) { return translate(value, this.forward) }

  bind(a, b) {
    if (typeof a !== 'string' || typeof b !== 'string' || this.forward.has(a) || this.inverse.has(b)) return
    if (this.fixed.has(a) || this.fixed.has(b)) return
    this.forward.set(a, b)
    this.inverse.set(b, a)
  }

  async compare(step, result) {
    const newIds = new Set()
    for (const row of step.rows) {
      if (!row.before && (uuid.test(row.after?.id) || cuid.test(row.after?.id))) newIds.add(row.after.id)
      if (!row.before && ticket.test(row.after?.public_id)) newIds.add(row.after.public_id)
    }
    // A later fixture can introduce previously unseen IDs. Neither a recorded
    // fixture ID nor its already-materialized counterpart can be a new alias.
    for (const input of [step.setup, step.cacheSetup, step.replies, step.requests]) {
      if (!input) continue
      for (const id of JSON.stringify(input).match(embedded) ?? []) {
        this.fixed.add(id)
        this.fixed.add(this.forward.get(id) ?? id)
      }
    }
    const sorted = (side, known) => ({ ...side, responses: arranged(side.responses, known), rows: arranged(side.rows, known) })
    step = sorted(step, id => this.forward.get(id) ?? (this.fixed.has(id) ? id : ''))
    result = sorted(result, id => this.inverse.has(id) || this.fixed.has(id) ? id : '')
    for (const res of step.responses) {
      if (res?.json?.pendingLootSessionId) newIds.add(res.json.pendingLootSessionId)
    }
    const pair = (a, b) => {
      if (newIds.has(a) && [uuid, cuid, ticket].some(re => re.test(a) && re.test(b))) this.bind(a, b)
    }
    for (const events of Object.values(step.messages)) {
      for (const [event, payload] of events)
        if (event === 'chat:pinned' && uuid.test(payload.id)) newIds.add(payload.id)
    }
    walkPair(step.responses, result.responses, pair)
    walkPair(step.messages, result.messages, pair)
    for (let i = 0; i < step.responses.length; ++i) {
      // Both servers draw a link code at random and keep only this HMAC of it.
      const [a, b] = [step, result].map(({ responses }) => responses[i]?.json?.expiresAt && responses[i].json.code)
      if (enabled && linkCode.test(a) && linkCode.test(b)) {
        this.bind(a, b)
        this.bind(keyed(a), keyed(b))
      }
      for (const key of ['accessToken', 'refreshToken']) {
        const a = step.responses[i]?.json?.[key], b = result.responses[i]?.json?.[key]
        if (!a || !b) continue
        try {
          const verify = token => jwt.verify(token, secret, {
            algorithms: ['HS256'], clockTimestamp: now.getTime() / 1000,
          })
          const left = verify(a), right = verify(b)
          walkPair(left, right, pair)
          if (uuid.test(left.jti) && uuid.test(right.jti)) this.bind(left.jti, right.jti)
          if (isDeepStrictEqual(this.materialize(left), right)) {
            this.bind(a, b)
            this.bind(sha(a), sha(b))
          }
        } catch { /* Invalid or differently signed tokens remain a concrete mismatch. */ }
      }
    }

    // PostgreSQL result sets are unordered. First pair by identical primary key,
    // then by the other columns of new rows (e.g. skill_type or equipment slot).
    const remaining = [...result.rows]
    const pairs = new Array(step.rows.length)
    // Match named parent records before linking their dependent recipes, drops
    // and join rows. Two recipes can otherwise look identical until their
    // generated result_template_id has been resolved to a particular item.
    const order = step.rows.map((row, index) => {
      const refs = (JSON.stringify(row.after).match(embedded) ?? [])
        .filter(id => newIds.has(id) && id !== row.after?.id).length
      return { row, index, refs }
    }).sort((a, b) => a.refs - b.refs)
    for (const { row, index } of order) {
      const expected = this.materialize(row)
      const keys = this.tables.find(t => t.name === row.table).keys
      const a = expected.before ?? expected.after
      let best = -1, score = -1
      for (let i = 0; i < remaining.length; ++i) {
        const candidate = remaining[i]
        if (candidate.table !== row.table) continue
        const b = candidate.before ?? candidate.after
        if (keys.every(k => a[k] === b[k])) { best = i; break }
        if (row.before || candidate.before) continue
        const s = Object.keys(a).reduce((n, k) => n + Number(isDeepStrictEqual(a[k], b[k])), 0)
        if (s > score) { best = i; score = s }
      }
      if (best === -1) { pairs[index] = undefined; continue }
      const [actual] = remaining.splice(best, 1)
      pairs[index] = actual
      if (row.after && actual.after) {
        pair(row.after.id, actual.after.id)
        pair(row.after.public_id, actual.after.public_id)
      }
      const recorded = row.after, observed = actual.after
      if (!recorded || !observed) continue
      if (row.table === 'accounts' && recorded.password_hash !== row.before?.password_hash) {
        const pass = step.requests[0].body?.newPassword ?? step.requests[0].body?.password
        if (pass && typeof observed.password_hash === 'string' &&
            recorded.password_hash.slice(0, 7) === observed.password_hash.slice(0, 7) &&
            await bcrypt.compare(pass, observed.password_hash))
          this.bind(recorded.password_hash, observed.password_hash)
      }
      if (['email_verification_tokens', 'password_reset_tokens'].includes(row.table) &&
          !row.before && /^[0-9a-f]{64}$/.test(observed.token_hash))
        this.bind(recorded.token_hash, observed.token_hash)
    }
    const expected = { responses: step.responses, messages: step.messages, rows: step.rows }
    const actual = translate({ ...result, rows: [...pairs, ...remaining] }, this.inverse)
    return differences(expected, actual, '/' + pointer(step.name))
  }
}
