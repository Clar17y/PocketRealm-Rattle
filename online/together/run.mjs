// Plays the named scenarios on both servers. Every check gives one line, and the exit code says whether all of them hold.
import { end, ready, tally } from './world.mjs'

await ready()
const completed = []
for (const name of process.argv.slice(2)) {
  tally.scenario = name
  tally.checks = 0
  const { default: play } = await import(`./scenarios/${name}.mjs`)
  try {
    await play()
    completed.push([name, tally.checks])
  } catch (err) {
    tally.bad++
    console.log(JSON.stringify({ scenario: name, check: 'the scenario itself', good: false, seen: String(err?.stack ?? err).slice(0, 900) }))
  }
}
process.exitCode = tally.bad ? 1 : 0
await end()
console.log(JSON.stringify({ completed }))
