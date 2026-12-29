import {id,date} from '../fixtures.mjs'
import {channel} from '../discord.mjs'
const health = /^POST channels/
const links = [{id:'same',discordGuildId:id(2),discordUserId:id(20),linkedAt:date,roleSyncedAt:null}]
export default Object.assign([
  {name:'stop during health',start:true,signal:'SIGTERM',faults:[[health,{delay:400,body:{}}]],
    act:async(lab,until)=>until(()=>lab.pending && !lab.faults[0].values.length)},
  {name:'ready again',start:true},
  {name:'same roles',jobs:true,game:{'GET links/unsynced':{links},'POST links/same/synced':{}}},
  {name:'duel category',command:'duel',channel:7,options:{opponent:21}},
  {name:'missing staff member',button:'support:accepted:SUP-A',dm:true},
  {name:'unknown guild',command:'staff',sub:'xp-adjust',staff:true,guild:99,options:{user:21,amount:5,reason:'bonus'},
    game:{'POST xp/adjustments':{adjustment:{targetDiscordUserId:id(21),newLevel:3,newXp:455,profileId:'p'}}}},
  {name:'nonthread mapping',button:'support:archive_thread:SUP-A',channel:5,staff:true,
    game:{'GET support/tickets/SUP-A/action-context':{ticket:{publicId:'SUP-A',threadId:id(14)}}}}
],{env:{DISCORD_VERIFIED_ROLE_ID:id(8),POCKETREALM_API_BASE_URL:'https://game.example.invalid/'},
  prepare(lab){lab.channels.set(id(7),channel(7,4))}})
