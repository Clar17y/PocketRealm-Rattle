// Plays the named scenarios on both servers. Every check gives one line, and the exit code says whether all of them hold.
import { end, ready, tally } from './world.mjs'

await ready()
for (const name of process.argv.slice(2)) {
  tally.scenario = name
  const { default: play } = await import(`./scenarios/${name}.mjs`)
  try {
    await play()
  } catch (err) {
    tally.bad++
    console.log(JSON.stringify({ scenario: name, check: 'the scenario itself', good: false, seen: String(err?.stack ?? err).slice(0, 900) }))
  }
}
process.exitCode = tally.bad ? 1 : 0
await end()
