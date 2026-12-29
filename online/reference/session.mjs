import { fork } from 'node:child_process'
import { once } from 'node:events'
import { createHash } from 'node:crypto'
import { setTimeout as wait } from 'node:timers/promises'
import { io } from 'socket.io-client'
import jwt from 'jsonwebtoken'
import { enabled } from './services.mjs'
import { load, parse } from './storage.mjs'

export const original = 'http://127.0.0.1:4000'
export const now = new Date('2026-06-17T12:00:00.000Z')
export const missing = 'ffffffff-ffff-4fff-8fff-ffffffffffff'
export const secret = 'reference-fixture-only-do-not-use-outside-lab'
export const password = 'Sample-Only-4567'

export async function serve(suite = '') {
  const conditions = {}
  if (suite === 'degraded')
    conditions.DATABASE_URL = 'postgresql://postgres@127.0.0.1:1/pocketrealm_parity?connect_timeout=1'
  if (suite === 'draining') conditions.REFERENCE_DRAINING = '1'
  const probe = Object.keys(conditions).length ? '/health/live' : '/health/ready'
  const proc = fork(new URL('./server.cjs', import.meta.url), [], {
    env: { ...process.env, ...conditions, LD_PRELOAD: '/tmp/time.so' },
    stdio: ['ignore', process.stderr, process.stderr, 'ipc'],
  })
  async function close() {
    if (proc.exitCode !== null || proc.signalCode !== null) return
    const done = once(proc, 'exit')
    proc.kill('SIGKILL')
    await done
  }
  try {
    for (let i = 0; i < 200; i++) {
      if (proc.exitCode !== null) throw Error('original API exited at startup')
      const ready = await fetch(original + probe, { signal: AbortSignal.timeout(2500) })
        .catch(() => null)
      if (ready?.ok) {
        await ready.text()
        return close
      }
      await wait(100)
    }
    throw Error('original API did not become ready')
  } catch (err) {
    await close()
    throw err
  }
}

export function token(player, options = {}) {
  return jwt.sign({
    accountId: player.accountId, playerId: player.id, username: player.username,
    seasonId: player.seasonId ?? null, role: player.role ?? 'player',
    iat: now.getTime() / 1000, ...options,
  }, secret, { expiresIn: 900 })
}

export function request(name, who, route, body, ip) {
  const [method, path] = route.split(' ')
  if (!path?.startsWith('/') || route !== method + ' ' + path || path.startsWith('//'))
    throw Error('expected METHOD /path, got ' + route)
  const url = path.startsWith('/health') ? path : '/api/v1' + path
  const hex = createHash('sha256').update(name).digest('hex')
  const headers = {
    'x-request-id': '49b2bb4e-0000-4000-8000-' + hex.slice(0, 12),
    'x-forwarded-for': ip ?? '10.' + [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16)).join('.'),
  }
  if (body !== undefined) headers['content-type'] = 'application/json'
  return { who, method, url, headers, ...(body === undefined ? {} : { body }) }
}

let permitted
export function checkRoute(req) {
  if (!permitted) {
    const { included, excluded } = load('routes.json')
    permitted = [...included, ...(enabled ? Object.keys(excluded) : [])].map(template => new RegExp('^' +
      template.split('/').map(part => part.startsWith(':') ? '[^/]+' : part).join('/') + '$'))
  }
  const url = new URL(req.url, original)
  if (url.origin !== original || !permitted.some(re => re.test(req.method + ' ' + url.pathname)))
    throw Error('request outside the reference inventory: ' + req.method + ' ' + url.pathname)
}

const replyHeaders = [
  'access-control-allow-origin', 'access-control-allow-credentials', 'access-control-allow-methods',
  'access-control-allow-headers', 'access-control-expose-headers', 'access-control-max-age',
  'vary', 'content-type', 'content-disposition', 'cache-control', 'retry-after',
  ...['ratelimit', 'ratelimit-limit', 'ratelimit-remaining', 'ratelimit-reset', 'ratelimit-policy']
    .flatMap(name => [name, 'x-' + name]),
  'set-cookie', 'location', 'x-request-id',
  'content-security-policy', 'cross-origin-opener-policy', 'cross-origin-resource-policy',
  'origin-agent-cluster', 'referrer-policy', 'strict-transport-security', 'x-content-type-options',
  'x-dns-prefetch-control', 'x-download-options', 'x-frame-options', 'x-permitted-cross-domain-policies',
  'x-xss-protection', 'x-powered-by',
]

export function selectedHeaders(headers) {
  const selected = Object.fromEntries(replyHeaders.filter(name => headers.has(name))
    .map(name => [name, name === 'set-cookie' ? headers.getSetCookie() : headers.get(name)]))
  const tag = headers.get('etag')
  selected.etag = tag === null ? 'absent' : tag.startsWith('W/') ? 'weak' : 'strong'
  return selected
}

export async function http(base, req, bearer, timeoutMs = 20000) {
  const headers = { ...req.headers }
  if (bearer) headers.authorization = 'Bearer ' + bearer
  const res = await fetch(base + req.url, {
    method: req.method, headers, body: req.raw ?? JSON.stringify(req.body),
    redirect: 'manual', signal: AbortSignal.timeout(timeoutMs),
  })
  const text = await res.text()
  const reply = { status: res.status, headers: selectedHeaders(res.headers) }
  try {
    return { ...reply, json: parse(text) }
  } catch {
    return { ...reply, text }
  }
}

export async function connectAll(clients, users) {
  const keys = Object.keys(users)
  for (const key of keys) await clients.connect(key)
  if (keys.length) await wait(1250)
}

export class Clients {
  // A replay sets `lenient`: a server under test may refuse a connection. That is
  // a difference like any other, and everything else is still compared.
  constructor(base, users, lenient = false) {
    this.base = base
    this.lenient = lenient
    this.tokens = { invalid: 'not-a-session' }
    this.sockets = {}
    this.messages = {}
    for (const [key, user] of Object.entries(users)) this.tokens[key] = token(user)
    if (users.a) {
      this.tokens.unavailable = token(users.a, { seasonId: missing })
      this.tokens.expired = token(users.a, { iat: now.getTime() / 1000 - 3600 })
      this.tokens.gone = token({ ...users.a, id: missing, accountId: missing })
      if (users.d) this.tokens.retired = token({ ...users.d, id: missing })
    }
  }
  async connect(key, handshake = false, lenient = this.lenient) {
    this.sockets[key]?.disconnect()
    const offset = this.messages[key]?.length ?? 0
    const socket = io(this.base, {
      transports: ['websocket'], reconnection: false, forceNew: true,
      timeout: 5000, auth: { token: this.tokens[key] },
    })
    this.sockets[key] = socket
    const capture = (name, ...args) => (this.messages[key] ??= []).push([name, ...args])
    socket.onAny(capture)
    socket.on('disconnect', reason => capture('disconnect', reason))
    try {
      await new Promise((resolve, reject) => {
        socket.once('connect', resolve)
        socket.once('connect_error', reject)
      })
      // Buffered events can arrive before the connect promise resumes.
      if (handshake) (this.messages[key] ??= []).splice(offset, 0, ['connect'])
    } catch (err) {
      socket.disconnect()
      if (this.sockets[key] === socket) delete this.sockets[key]
      if (!lenient) throw err
      capture('connect_error', err.message)
    }
  }
  async play(req) {
    if (req.handshake) {
      await this.connect(req.who, true, true)
      return null
    }
    if (req.event) {
      const socket = this.sockets[req.who]
      if (!socket?.connected) throw Error('no live socket for ' + req.who)
      socket.emit(req.event, ...req.args)
      return null
    }
    if (req.who && !this.tokens[req.who]) throw Error('unknown actor ' + req.who)
    checkRoute(req)
    const res = await http(this.base, req, this.tokens[req.who])
    if (req.bind && res.json?.accessToken) {
      this.tokens[req.bind] = res.json.accessToken
      if (!this.sockets[req.bind]?.connected) await this.connect(req.bind)
    }
    return res
  }
  close() {
    for (const socket of Object.values(this.sockets)) socket.disconnect()
    this.sockets = {}
  }
}
