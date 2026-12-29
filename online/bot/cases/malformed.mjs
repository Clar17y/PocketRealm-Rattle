import {id,date,preferences,ticket} from '../fixtures.mjs'
import {container} from '../discord.mjs'

// Change just one game answer, even when a button writes and then reads.
export function malformed(name,event,path,withNull,other={}) {
  const answers = {html:{raw:'<html>Maintenance</html>'},missing:{}}
  if (withNull) answers.null = withNull
  return Object.entries(answers).map(([kind,value])=>({
    name:name+' '+kind,...event,game:{...other,[path]:value}
  }))
}

const read = 'GET notifications/preferences'
const write = 'POST notifications/preferences'
const toggle = {button:'notify:toggle:pvp_attack:0'}
const off = {type:'pvp_attack',enabled:false}
const panel = {preferences:preferences.map(p=>p.type===off.type?off:p)}

const root = 'support/tickets/'+ticket.publicId+'/'
const context = 'GET '+root+'action-context'
const status = 'POST '+root+'status'
const card = {channel:5,staff:true,message:{components:[container('**'+ticket.publicId+'**\nStatus: `new`')]}}
const ask = {...card,button:'support:ask_reporter:'+ticket.publicId}
const accept = {...card,button:'support:accepted:'+ticket.publicId}
const updated = {ticket:{...ticket,status:'accepted',threadId:null}}
const fields = {title:'Missing HP',description:'Failure on turn 3',steps:'A then B',area:'combat',privacy:'private'}

const steps = [
  ...malformed('link',{command:'link'},'POST link-codes',{code:null,expiresAt:date}),
  ...malformed('notify',{command:'notify'},read,{preferences:null}),
  ...malformed('toggle write',toggle,write,{preference:null},{[read]:panel}),
  ...malformed('toggle refresh',toggle,read,{preferences:null},{[write]:{preference:off}}),
  ...malformed('ask reporter',ask,context,{ticket:null}),
  ...malformed('status write',accept,status,null,{[context]:updated}),
  ...malformed('status context',accept,context,{ticket:null},{[status]:{}}),
  ...malformed('report',{command:'report'},'GET users/'+id(20)+'/profile',{profile:null}),
  ...malformed('report form',{modal:'report:'+id(20),fields},'POST reports',{ticket:null}),
  ...malformed('skills',{command:'skills'},'GET users/'+id(20)+'/skills',{skills:null})
]

for (const command of ['wiki','item','mob','resource']) {
  const event = {command,options:{query:'iron'}}
  const wiki = command==='wiki'
  const path = wiki?'GET wiki/search':'GET '+command+'s/lookup'
  steps.push(...malformed(command,event,path,wiki?{results:null}:{match:null,suggestions:null}))
  // Only rank has autocomplete. The other choice lists never reach the game.
  steps.push({name:command+' choices',...event,focus:true})
}
export default steps
