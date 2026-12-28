import {id,ticket} from './fixtures.mjs'
import {container} from './discord.mjs'
import {error,down} from './game.mjs'
const root = 'support/tickets/'+ticket.publicId+'/'
const get = 'GET '+root+'action-context'
const create = 'POST '+root+'thread'
const archive = 'POST '+root+'archive-thread'
const status = 'POST '+root+'status'
const context = {ticket:{...ticket,reporterDiscordUserId:id(21),threadId:null,triageChannelId:id(5),triageMessageId:id(99)}}
const existing = {ticket:{...context.ticket,threadId:id(16)}}
const conflict = error('SUPPORT_DISCORD_THREAD_CONFLICT',409)
const post = /^POST channels.*messages$/
const add = /^PUT channels/
const patch = /^PATCH channels/
const remove = /^DELETE channels/
const action = (name,key,game={},other={})=>({name,button:'support:'+key+':'+ticket.publicId,channel:5,staff:true,game,...other})
const ask = (name,response=context,extra={})=>action(name,'ask_reporter',{[get]:response,[create]:{}},extra)
const close = (name,response,extra={})=>action(name,'archive_thread',{[get]:existing,[archive]:response},extra)
const change = (key,extra={},response=existing)=>action(key,key,{[status]:{},[get]:response},extra)
const card = (tail='')=>({components:[container('**SUP-ABCD1234**\nSummary Status: old\nStatus: `new`'+tail)]})
export const threads = [
  action('denied','ask_reporter',{},{staff:false}),
  action('obsolete','legacy'),
  action('context failed','ask_reporter',{[get]:down}),
  action('already exists','ask_reporter',{[get]:existing}),
  action('not text','ask_reporter',{[get]:context},{channel:16}),
  ask('new'),
  ask('unlinked',{ticket:{...context.ticket,reporterDiscordUserId:null}}),
  ask('same actor',{ticket:{...context.ticket,reporterDiscordUserId:id(20)}}),
  ask('actor missing',context,{faults:[[add,403]]}),
  ask('reporter missing',context,{faults:[[add,null,403]]}),
  ask('both missing and intro failed',context,{faults:[[add,403,403],[post,403]]}),
  action('registration failed','ask_reporter',{[get]:context,[create]:down}),
  action('create failed','ask_reporter',{[get]:context},{faults:[[/^POST channels/,403]]}),
]
export const conflicts = [
  action('conflict','ask_reporter',{[get]:[context,existing],[create]:conflict}),
  action('delete duplicate','ask_reporter',{[get]:[context,context],[create]:conflict},{faults:[[patch,403]]}),
  action('stranded duplicate','ask_reporter',{[get]:[context,down],[create]:conflict},{faults:[[patch,403],[remove,403]]}),
]
export const statuses = [
  change('needs_info',{message:card()}),
  change('accepted',{message:card('\nLast Update: `SUP-A` marked `new` by <@123>.')}),
  change('rejected',{message:{flags:0}},context),
  change('security',{},down),
  change('closed',{message:card(),faults:[[patch,403],[post,403]]}),
  change('closed',{name:'same status',message:{components:[container('Status: `closed`')]},channel:16}),
  change('accepted',{name:'legacy row',message:{components:[{type:10,content:'text'}]}},context),
  action('status failed','accepted',{[status]:down}),
  action('no thread','archive_thread',{[get]:context}),
  action('missing thread','archive_thread',{[get]:{ticket:{...existing.ticket,threadId:id(99)}}},{faults:[[/^GET channels/,404]]}),
  action('wrong thread','archive_thread',{[get]:{ticket:{...existing.ticket,threadId:id(99)}}},{channel:16}),
  action('archive failed','archive_thread',{[get]:existing},{faults:[[patch,403]]}),
  close('revert',down),
  close('revert failed',down,{faults:[[patch,null,403]]}),
  close('archived',{}, {channel:16})
]
