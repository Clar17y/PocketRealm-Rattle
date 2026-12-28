import {id} from '../fixtures.mjs'
import {user,message,member} from '../discord.mjs'
import {down} from '../game.mjs'
const grant = {eligible:true,reason:'granted',xpGranted:7,previousLevel:4,newLevel:5,profileId:'p'}
const xp = 'POST xp/messages'
const sync = 'POST xp/role-sync'
const send = (name,n,extra={},data={})=>({name,act(lab){
  const author = user(n)
  const value = message(7000+lab.steps.length,id(14),{
    guild_id:id(2),author,member:member(n),content:'Hello @here from the test channel',...data})
  lab.members.set(author.id,member(n))
  lab.event('MESSAGE_CREATE',value)
},...extra})
const award = (change={},also={})=>({game:{[xp]:{result:{...grant,...change}},...also}})
const refuse = reason=>award({eligible:false,reason})
export default Object.assign([
  send('bot',1),send('command',20,{}, {content:' /ignore please'}),send('short',20,{}, {content:'x'}),
  send('ignored',20,{}, {channel_id:id(13)}),send('not listed',20,{}, {channel_id:id(15)}),
  send('grant',20,award({},{[sync]:{}})),send('cooldown',20),
  {name:'expiry',pause:1600},send('after expiry',20,award({newLevel:4})),
  send('duplicate',21,refuse('duplicate_fingerprint')),send('excluded',21,refuse('excluded_from_xp')),
  send('cap',21,refuse('daily_cap')),send('processed',21,refuse('already_processed')),
  send('rejected',21,{game:{[xp]:down}}),send('retry',21,award({profileId:null})),
  send('no mapping',22,award({previousLevel:0,newLevel:1})),
  send('add failed',23,{...award(),faults:[[/^PUT guilds/,403]]}),
  send('report failed',24,award({},{[sync]:down})),
  send('member missing',25,{...award(),faults:[[/^GET guilds/,404]]},{member:undefined}),
  send('member fetched',26,award({},{[sync]:{}}),{member:undefined}),
  send('redis down',27,{redis:{set:true}}),
  send('release failed',28,{...refuse('daily_cap'),redis:{del:true}}),send('still cooling',28),
  send('no level',29,award({newLevel:undefined})),send('no old level',30,award({previousLevel:undefined}))
],{env:{DISCORD_XP_IGNORED_CHANNEL_IDS:id(13),DISCORD_XP_ELIGIBLE_CHANNEL_IDS:id(14)+','+id(13)}})
