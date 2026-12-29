import {member} from '../discord.mjs'
import {id} from '../fixtures.mjs'
export default Object.assign([
  {name:'no staff',command:'staff',sub:'sync-roles',staff:true},
  {name:'no posting',command:'announcement',staff:true},
  {name:'no support',button:'support:ask_reporter:SUP-A',staff:true},
  {name:'no welcome',act:lab=>lab.event('GUILD_MEMBER_ADD',{guild_id:id(2),...member(35)})}
],{env:{DISCORD_SUPPORT_STAFF_ROLE_IDS:'',DISCORD_WELCOME_CHANNEL_ID:''}})
