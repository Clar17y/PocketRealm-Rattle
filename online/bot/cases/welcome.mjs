import {id} from '../fixtures.mjs'
import {channel,member} from '../discord.mjs'
const join = (name,n,pending=false,update=false,extra={})=>({name,act(lab){
  const m = member(n,[],pending)
  lab.members.set(m.user.id,m)
  lab.event(update?'GUILD_MEMBER_UPDATE':'GUILD_MEMBER_ADD',{guild_id:id(2),...m})
},...extra})
export default [
  join('immediate',30),join('pending',31,true),join('still pending',31,true,true),
  join('approved',31,false,true),join('already approved',31,false,true),join('bot',32,false,false,{
    act:lab=>lab.event('GUILD_MEMBER_ADD',{guild_id:id(2),...member(32),user:{...member(32).user,bot:true}})}),
  join('send failed',33,false,false,{faults:[[/^POST channels/,403]]}),
  {name:'remove channel',act:lab=>lab.event('CHANNEL_DELETE',channel(10))},
  join('missing',34,false,false,{faults:[[/^GET channels/,404]]}),
  {name:'category',act:lab=>lab.event('CHANNEL_CREATE',channel(10,4))},
  join('unavailable',35)
]
