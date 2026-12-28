// Test-only preload. The API still runs its own middleware, workers (when enabled),
// JWT verification, Express handlers, Socket.IO adapter and persistence code.
const { AsyncLocalStorage } = require('node:async_hooks')
const http = require('node:http')
const { constants } = require('node:os')
const { threadId } = require('node:worker_threads')
const assert = require('node:assert/strict')

assert.equal(Date.now(), 1781697600000, 'clock.c must be loaded before Node')
// On glibc Prisma wants its engine to look for names in the system's libraries first. That way the engine
// would read the real clock. musl has no such flag. The engine then takes OpenSSL from Node, as on musl.
const { dlopen } = process
process.dlopen = (module, file, flags = constants.dlopen.RTLD_LAZY) =>
  dlopen(module, file, flags & ~constants.dlopen.RTLD_DEEPBIND)

const streams = new AsyncLocalStorage()
// The main thread has the number 0. With the same stream all worker threads would draw the same numbers.
// Two explorations that find an event at the same moment end with 500 in the original.
const fallback = { x: 0x49b2bb4e ^ Math.imul(threadId, 0x9e3779b9) }
// The generator of the Rattle rules (realm/wilds), so that both servers draw the same numbers.
function next(state) {
  state.x = Math.imul(state.x, 1664525) + 1013904223 >>> 0
  return state.x / 4294967296
}
Math.random = () => next(streams.getStore() ?? fallback)
const emit = http.Server.prototype.emit
http.Server.prototype.emit = function (event, ...args) {
  const id = event === 'request' && args[0].headers['x-request-id']
  if (!id) return emit.call(this, event, ...args)
  const x = parseInt(id.slice(-8), 16)
  return streams.run({ x }, () => emit.call(this, event, ...args))
}

// Only the seed's template UUIDs use this sequence. Runtime opaque identifiers
// and authentication material stay random and are bound by the comparator.
if (process.env.REFERENCE_SEED === '1') {
  let serial = 0
  require('node:crypto').randomUUID = () =>
    '49b2bb4e-0000-4000-8000-' + (++serial).toString(16).padStart(12, '0')
  require('node:module').syncBuiltinESMExports()
}
