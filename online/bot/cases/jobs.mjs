import {id,ticket,date,notices} from '../fixtures.mjs'
import {down} from '../game.mjs'
const roles = 'GET links/unsynced'
const triage = 'GET support/tickets/unposted'
const noticesDue = 'GET notifications/pending'
const ack = 'POST notifications/ack'
const registration = key=>'POST support/tickets/SUP-'+key+'/triage-message'
const tickets = (...keys)=>({tickets:keys.map(key=>({...ticket,publicId:'SUP-'+key}))})
const events = (...keys)=>({events:keys.map(key=>({
  id:'event-'+key,discordGuildId:id(2),discordUserId:key===0?null:id(40+key),createdAt:date,
  type:'boss_appeared',payload:notices.boss_appeared
}))})
const links = (...keys)=>({links:keys.map(key=>({id:'link'+key,discordUserId:id(key),discordGuildId:id(2),linkedAt:date,roleSyncedAt:null}))})
const step = (name,game,extra={})=>({name,jobs:true,game,...extra})
const send = /^POST channels\/\d+\/messages/
const del = /^DELETE channels/
const one = tickets('A')
export default [
  step('busy ticks',{
    [roles]:{delay:1250,body:links()},[triage]:{delay:750,body:tickets()},[noticesDue]:{delay:750,body:events()}
  }),
  step('all failed',{[roles]:down,[triage]:down,[noticesDue]:down}),
  step('all recover',{
    [roles]:links(31,32,33,34),'POST links/link31/synced':{},'POST links/link34/synced':down,
    [triage]:one,[registration('A')]:{},[noticesDue]:events(0,1,2),[ack]:down
  },{faults:[[new RegExp('GET guilds/.+/members/'+id(32)),404],[new RegExp('PUT guilds/.+/members/'+id(33)),null,403],
    [new RegExp('GET users/'+id(42)),404]]}),
  step('suppressed and retry',{[noticesDue]:events(1,2),[ack]:{}}),
  step('both suppressed',{[noticesDue]:events(1,2)}),
  step('dm blocked',{[noticesDue]:events(3),[ack]:{}},{faults:[[send,403]]}),
  step('dm retry',{[noticesDue]:events(3),[ack]:{}}),
  step('dm claim failed',{[noticesDue]:events(4),[ack]:{}},{redis:{set:true}}),
  step('dm release failed',{[noticesDue]:events(5),[ack]:{}},{redis:{del:true},faults:[[send,403]]}),
  step('card send failed',{[triage]:one},{faults:[[send,403]]}),
  step('card registration failed',{[triage]:one,[registration('A')]:down}),
  step('card retry',{[triage]:one,[registration('A')]:{}}),
  step('card claim failed',{[triage]:one,[registration('A')]:{}},{redis:{set:true}}),
  step('card release failed',{[triage]:tickets('B'),[registration('B')]:{}},{redis:{del:true}}),
  step('card stranded',{[triage]:one,[registration('A')]:down},{faults:[[del,403]]}),
  step('both cards suppressed',{[triage]:tickets('A','B')}),
  step('confirmed suppression',{[noticesDue]:events(5)})
]
