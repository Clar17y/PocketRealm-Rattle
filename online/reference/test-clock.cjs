const assert = require('node:assert/strict')
const http = require('node:http')
const { setTimeout: delay } = require('node:timers/promises')
require('./determinism.cjs')

const draw = () => Math.random() * 4294967296
const vectors = {
  '00000000': [1013904223, 1196435762, 3519870697, 2868466484, 1649599747],
  '49b2bb4e': [2076281429, 615372720, 1835206479, 4128689250, 3331874905],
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
