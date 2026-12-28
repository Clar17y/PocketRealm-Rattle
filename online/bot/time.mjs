// Only accelerate the three job timers installed by the bot entry point.
const interval = globalThis.setInterval
globalThis.setInterval = function(callback,ms,...args) {
  if ((ms===30000 || ms===60000) && new Error().stack.split('\n')[2]?.includes('/discord-bot/dist/index.js:'))
    ms /= 60
  return interval(callback,ms,...args)
}
