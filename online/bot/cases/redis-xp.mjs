// Redis refuses a command. Only the original has it.
import {env,refuse,send} from './xp.mjs'
export default Object.assign([
  send('claim failed',27,{redis:{set:true}}),
  send('release failed',28,{...refuse('daily_cap'),redis:{del:true}}),send('still cooling',28)
],{env})
