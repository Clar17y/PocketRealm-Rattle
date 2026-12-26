const assert = require('node:assert/strict')
const http = require('node:http')
const { setTimeout: delay } = require('node:timers/promises')
require('./determinism.cjs')

const draw = () => Math.random() * 4294967296
const vectors = {
  '00000001': [270369, 67634689, 2647435461, 307599695, 2398689233],
  '49b2bb4e': [3317035075, 201858621, 4130898586, 723354703, 3910211877],
}

// Interleave asynchronous continuations of two requests. The production
// preload hooks HTTP dispatch, so this also checks that it survives awaits.
const server = http.createServer(async (req, done) => {
  const numbers = []
  for (let i = 0; i < 5; ++i) {
    await delay(2)
    numbers.push(draw())
  }
  done(numbers)
})
const start = process.hrtime.bigint()
const samples = Object.keys(vectors).map(seed => new Promise(resolve => {
  server.emit('request', { headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-0000' + seed } }, resolve)
}))
Promise.all(samples).then(values => {
  assert.deepEqual(values, Object.values(vectors))
  assert.equal(Date.now(), 1781697600000)
  assert.ok(process.hrtime.bigint() > start)
})
