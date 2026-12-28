import {id,date,ticket,notices} from '../fixtures.mjs'
import {down} from '../game.mjs'
const mail = 'GET notifications/pending'
const ack = 'POST notifications/ack'
const cards = 'GET support/tickets/unposted'
const write = 'POST support/tickets/'+ticket.publicId+'/triage-message'
const due = {
  [mail]:{events:[{id:'expiry',discordGuildId:id(2),discordUserId:id(21),type:'pvp_scout',payload:notices.pvp_scout,createdAt:date}]},
  [cards]:{tickets:[ticket]}
}
export default [
  // The claim of a card stays only if nobody can take the card back.
  {name:'claims',jobs:true,game:{...due,[write]:down,[ack]:{}},faults:[[/^DELETE channels/,403]]},
  {name:'suppressed',jobs:true,game:due},
  {name:'one hour',pause:60100},
  {name:'new claims',jobs:true,game:{...due,[write]:{},[ack]:{}}}
]
