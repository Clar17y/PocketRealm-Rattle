import { withTurnBank } from './versions.mjs'
export { dependencies } from './versions.mjs'

// Exercise the same operations after losing precisely the acting player's bank.
export default context => withTurnBank(context, 'missing')
