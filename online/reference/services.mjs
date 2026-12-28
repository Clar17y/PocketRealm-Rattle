// Stand-ins for the payment service, browser push and Discord. In the lab the names of these services lead to this
// process, see SERVICE_HOSTS in lab.py. Whatever a server sends to one of them becomes a message of the current step,
// to `outside:push` for example, so that recording, comparison and the search for late messages cover it.
import { createServer } from 'node:https'
import { once } from 'node:events'
import { createDecipheriv, createECDH, createHash, createHmac, createPublicKey, hkdfSync, verify } from 'node:crypto'
import { readFileSync } from 'node:fs'

export const enabled = process.env.REFERENCE_SERVICES === '1'
export const needsServices = suite => /^(pay|push|discord)-/.test(suite)

// The headers of the Discord bot, for the options of a call.
export const bot = { 'x-pocketrealm-bot-key': process.env.DISCORD_INTERNAL_API_KEY }

const fixed = text => createHash('sha256').update('pocketrealm reference ' + text + ', not a secret').digest()
const base64 = bytes => bytes.toString('base64url')
const read = part => JSON.parse(Buffer.from(part, 'base64url'))

function browser(name) {
  const pair = createECDH('prime256v1')
  pair.setPrivateKey(fixed('browser ' + name))
  return { pair, auth: fixed('auth ' + name).subarray(0, 16) }
}

// What a browser of this name would give to the website. The push service answers it with this status.
export function subscription(name, status = 201) {
  const { pair, auth } = browser(name)
  return {
    endpoint: `https://push.example.invalid/${status}/${name}`,
    keys: { p256dh: base64(pair.getPublicKey()), auth: base64(auth) },
  }
}

// RFC 8291, with a single record of RFC 8188.
export function decrypt({ pair, auth }, body) {
  const salt = body.subarray(0, 16), length = body[20]
  const sender = body.subarray(21, 21 + length), sealed = body.subarray(21 + length)
  const expand = (secret, salt, info, size) => Buffer.from(hkdfSync('sha256', secret, salt, info, size))
  const key = expand(pair.computeSecret(sender), auth,
    Buffer.concat([Buffer.from('WebPush: info\0'), pair.getPublicKey(), sender]), 32)
  const part = (label, size) => expand(key, salt, `Content-Encoding: ${label}\0`, size)
  const cipher = createDecipheriv('aes-128-gcm', part('aes128gcm', 16), part('nonce', 12))
  cipher.setAuthTag(sealed.subarray(-16))
  const text = Buffer.concat([cipher.update(sealed.subarray(0, -16)), cipher.final()])
  const end = text.findLastIndex(byte => byte !== 0)
  if (text[end] !== 2) throw Error('the last record has no mark')
  if (sealed.length > body.readUInt32BE(16)) throw Error('the record is longer than announced')
  return text.subarray(0, end).toString()
}

// RFC 8292. The signature differs each time, so only its validity counts.
export function sender(authorization) {
  const [, token, key] = authorization?.match(/^vapid t=([\w.-]+), ?k=([\w-]+)$/) ?? []
  if (!token) return { authorization }
  const [header, claims, signature] = token.split('.')
  const point = Buffer.from(key, 'base64url')
  const jwk = { kty: 'EC', crv: 'P-256', x: base64(point.subarray(1, 33)), y: base64(point.subarray(33)) }
  const valid = verify('sha256', Buffer.from(header + '.' + claims),
    { key: createPublicKey({ key: jwk, format: 'jwk' }), dsaEncoding: 'ieee-p1363' }, Buffer.from(signature, 'base64url'))
  return { key, header: read(header), claims: read(claims), valid }
}

// Compare reuse without saving the random key itself.
const stripeKeys = new Map()
function keyNumber(key) {
  if (key === undefined) return undefined
  if (!key) return null
  if (!stripeKeys.has(key)) stripeKeys.set(key, stripeKeys.size + 1)
  return stripeKeys.get(key)
}

const services = {
  'api.stripe.com': {
    name: 'stripe',
    read: ({ headers }, body) => ({
      authorization: headers.authorization, version: headers['stripe-version'],
      type: headers['content-type'], idempotencyKey: keyNumber(headers['idempotency-key']),
      form: [...new URLSearchParams(body.toString())],
    }),
    usual: () => ({ status: 404, body: { error: { type: 'invalid_request_error', message: 'No such object' } } }),
  },
  'push.example.invalid': {
    name: 'push',
    read({ headers, url }, body) {
      const { ttl, urgency, topic, 'content-encoding': encoding, 'content-type': type, authorization } = headers
      const sent = { ttl, urgency, topic, encoding, type, sender: sender(authorization) }
      try {
        return { ...sent, payload: JSON.parse(decrypt(browser(url.split('/')[2]), body)) }
      } catch (cause) {
        return { ...sent, unreadable: cause.message }
      }
    },
    usual: ({ url }) => ({ status: Number(url.split('/')[1]) }),
  },
  'discord.example.invalid': {
    name: 'discord',
    read: ({ headers }, body) => ({ type: headers['content-type'], body: JSON.parse(body) }),
    usual: () => ({ status: 204 }),
  },
}

let clients, replies = []

// The recorder and the replay name their inbox once and the prepared replies before every step.
export function deliverTo(current) {
  clients = current
  prepareReplies()
}
export function prepareReplies(list = []) {
  stripeKeys.clear()
  replies = [...list]
}
export const unusedReplies = () => replies

export function receive(req, body) {
  const service = services[req.headers.host?.replace(/:443$/, '')]
  if (!service) throw Error('unknown service ' + req.headers.host)
  const route = req.method + ' ' + req.url
  // Through JSON, as in a recording: what is undefined is absent.
  const sent = JSON.parse(JSON.stringify(service.read(req, body)))
  ;(clients.messages['outside:' + service.name] ??= []).push([route, sent])
  const prepared = replies.findIndex(reply => reply.to === service.name && reply.route === route)
  return prepared < 0 ? service.usual(req) : replies.splice(prepared, 1)[0]
}

// Pushes and calls from concurrent requests can reach a stand-in in either order.
export function arrange(messages, concurrent = false) {
  for (const [who, list] of Object.entries(messages))
    if (who === 'outside:push' || (concurrent && who.startsWith('outside:')))
      messages[who] = list.map(message => [JSON.stringify(message), message])
        .sort(([a], [b]) => a < b ? -1 : Number(a > b)).map(([, message]) => message)
  return messages
}

// An event as the payment service would send it to the webhook, for the options of a call.
export function signed(event, { secret = process.env.STRIPE_WEBHOOK_SECRET, at = Math.floor(Date.now() / 1000) } = {}) {
  const raw = typeof event === 'string' ? event : JSON.stringify(event)
  const signature = createHmac('sha256', secret).update(at + '.' + raw).digest('hex')
  return { raw, headers: { 'content-type': 'application/json', 'stripe-signature': `t=${at},v1=${signature}` } }
}

export async function startServices() {
  const server = createServer({ cert: readFileSync('/tmp/service.pem'), key: readFileSync('/tmp/service.key') },
    async (req, res) => {
      try {
        const chunks = []
        for await (const chunk of req) chunks.push(chunk)
        const { status, body, text } = receive(req, Buffer.concat(chunks))
        if (!status) return req.socket.destroy() // the connection breaks before an answer
        res.writeHead(status, body ? { 'content-type': 'application/json' } : {})
        res.end(body ? JSON.stringify(body) : text)
      } catch (cause) {
        // Neither a wrong request nor a mistake here may go unnoticed.
        console.error('stand-in', req.method, req.headers.host, req.url, cause)
        ;(clients.messages['outside:error'] ??= []).push([cause.message])
        req.socket.destroy()
      }
    })
  server.listen(443, '127.0.0.1')
  await once(server, 'listening')
  return () => {
    server.close()
    server.closeAllConnections()
  }
}
