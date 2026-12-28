import {channel} from '../discord.mjs'
import {id} from '../fixtures.mjs'
export default Object.assign([
  {name:'registration failed',register:true,faults:[[/^PUT applications/,403]]},
  {name:'unsendable health and triage',start:true,initial:['links/unsynced','notifications/pending']},
  {name:'stop',signal:'SIGINT'},
  {name:'login failed',start:true,failStart:true,faults:[[/^GET gateway/,403]]}
],{prepare(lab){
  // Keep the text parent of the existing thread intact.
  for (const n of [3,19]) lab.channels.set(id(n),channel(n,4))
  lab.env.DISCORD_SUPPORT_TRIAGE_CHANNEL_ID = id(19)
}})
