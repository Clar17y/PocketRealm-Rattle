// Run the pinned HTTP and Socket.IO app with the same local bridge and cache.
// Wall-clock jobs (analytics export, mail sweeps, etc.) are outside a request recording.
require('./determinism.cjs')
require('../apps/api/dist/instrument')
const http = require('node:http')
const { createApp, createCorsOriginChecker } = require('../apps/api/dist/app')
const { createSocketServer } = require('../apps/api/dist/socket')
const { startRealtimeBridge } = require('../apps/api/dist/services/realtimeBridge')
const { refreshSeasonCache } = require('../apps/api/dist/services/seasonCacheService')

async function start() {
  const isAllowedCorsOrigin = createCorsOriginChecker()
  const server = http.createServer(createApp({ isAllowedCorsOrigin }))
  const io = await createSocketServer(server, isAllowedCorsOrigin)
  if (process.env.REFERENCE_DRAINING)
    require('../apps/api/dist/services/healthChecks').markShuttingDown()
  // The real entry point logs and continues if the database is unavailable.
  await refreshSeasonCache().catch(err => {
    if (!process.env.DATABASE_URL.includes('@127.0.0.1:1/')) throw err
  })
  startRealtimeBridge(io)
  server.listen(4000, '127.0.0.1', () => process.send?.('ready'))
}
start().catch(err => { console.error(err); process.exit(1) })
