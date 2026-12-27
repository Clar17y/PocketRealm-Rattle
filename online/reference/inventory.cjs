// Walk the real Express 4 stack (including nested mounts). Fail on unknown mounts.
const { createApp, createCorsOriginChecker } = require('../apps/api/dist/app')
const { writeFileSync, mkdirSync } = require('node:fs')
const app = createApp({ isAllowedCorsOrigin: createCorsOriginChecker() })
const routes = []
const guards = {}
function walk(layers, prefix = '', inherited = []) {
  const active = [...inherited]
  const policy = ['authenticate', 'requireAdmin', 'requireActiveSeason']
  for (const layer of layers) {
    if (layer.route) {
      for (const verb of Object.keys(layer.route.methods)) {
        const path = (prefix + layer.route.path).replace(/\/$/, '')
        const route = verb.toUpperCase() + ' ' + path
        routes.push(route)
        guards[route] = [...new Set([...active, ...layer.route.stack.map(h => h.name)].filter(n => policy.includes(n)))]
      }
    } else if (layer.handle.stack) {
      const suffix = layer.regexp.fast_slash ? '' :
        layer.regexp.source.replace(/^\^/, '').replaceAll('\\/', '/').split('/?')[0]
      if (!/^(\/[a-z0-9-]+)*$/.test(suffix)) throw Error('unrecognised mount ' + layer.regexp.source)
      walk(layer.handle.stack, prefix + suffix, active)
    } else if (policy.includes(layer.name)) active.push(layer.name)
  }
}
walk(app._router.stack)
const excluded = {}
const included = []
// The website asks for these even when the services behind them are switched off.
const website = /\/notifications\/(status|subscribe|unsubscribe)$|\/v1\/premium\/(checkout|confirm|purchases)$|^(GET|POST) .*\/discord\/link$/
for (const route of routes.sort()) {
  if (website.test(route)) included.push(route)
  else if (route.includes('/discord/')) excluded[route] = 'Discord'
  else if (route.includes('/notifications/') && !route.includes('/pvp/')) excluded[route] = 'push'
  else if (/\/premium\/(checkout|confirm|purchases|webhook)/.test(route)) excluded[route] = 'payments'
  else included.push(route)
}
mkdirSync(__dirname + '/recordings', { recursive: true })
writeFileSync(__dirname + '/recordings/routes.json', JSON.stringify({ included, excluded, guards: Object.fromEntries(included.map(r => [r, guards[r]])) }, null, 2) + '\n')
console.log(included.length, 'included,', Object.keys(excluded).length, 'excluded')
process.exit(0)
