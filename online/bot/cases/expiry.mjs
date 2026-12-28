import {id,date,ticket,notices} from '../fixtures.mjs'
const mail = 'GET notifications/pending'
const ack = 'POST notifications/ack'
const cards = 'GET support/tickets/unposted'
const write = 'POST support/tickets/'+ticket.publicId+'/triage-message'
const due = {
  [mail]:{events:[{id:'expiry',discordGuildId:id(2),discordUserId:id(21),type:'pvp_scout',payload:notices.pvp_scout,createdAt:date}]},
  [cards]:{tickets:[ticket]}
}
export default [
  {name:'claims',jobs:true,game:{...due,[write]:{},[ack]:{}},redis:{del:true}},
  {name:'suppressed',jobs:true,game:due},
  {name:'one hour',pause:60100},
  {name:'new claims',jobs:true,game:{...due,[write]:{},[ack]:{}}}
]
