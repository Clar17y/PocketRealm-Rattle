import {writeFileSync} from 'node:fs'

// Both launchers use a fresh container. Mark a difference only after the
// last suite and its cleanup, since a failed launch can also return 1.
export async function run(main) {
  const [action,...names] = process.argv.slice(2)
  try {
    if (!['record','replay','test'].includes(action)) throw Error('Expected record, replay or test')
    if (action==='record' && !names.length) throw Error('record requires at least one suite name')
    const different = await main(action,names)
    if (action==='replay' && different) {
      const marker = process.env.BOT_REPLAY_MARKER
      if (marker) writeFileSync(marker,JSON.stringify(names),{flag:'wx'})
      process.exitCode = 1
    }
  } catch (error) {
    console.error(error)
    process.exit(2)
  }
}
