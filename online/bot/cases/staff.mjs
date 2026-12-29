import {date,id} from '../fixtures.mjs'
import {container,message,channel,user} from '../discord.mjs'
import {down} from '../game.mjs'

const staff = {command:'staff',staff:true}
const sync = {...staff,sub:'sync-roles'}
const cleanup = {...staff,sub:'cleanup-triage'}
const adjustment = {profileId:'p',targetDiscordUserId:id(21),amount:30,previousXp:70,newXp:100,previousLevel:1,newLevel:2,reason:'bonus'}
function adjust(name,change={},extra={},options={}) {
  return {...staff,name,sub:'xp-adjust',options:{user:21,amount:30,reason:' bonus ',...options},
    game:{'POST xp/adjustments':{adjustment:{...adjustment,...change}},...extra.game},faults:extra.faults}
}
function seed(lab) {
  const rows = [
    {content:'New support ticket SUP-A'},
    {embeds:[{title:'Ticket SUP-A'}]},
    {components:[container('**SUP-A - Old**')]},
    {components:[container('Support ticket here SUP-B')]},
    {content:'New support ticket sup-b'},
    {author:user(20),content:'New support ticket SUP-B'},
    {content:'ignore'},
    {components:[container('Other')]}
  ]
  rows.forEach((row,i)=>{
    // The newest A is a millisecond later. B needs the snowflake tie break.
    const msg = message(500+i+(i>=2?4194304:0),id(5),row)
    lab.messages.set(msg.id,msg)
  })
}
const links = [31,32,33].map(n=>({id:'link'+n,discordUserId:id(n),discordGuildId:id(2),linkedAt:date,roleSyncedAt:null}))
export default [
  {...sync,name:'outside',dm:true},{...sync,name:'denied',staff:false},
  {...sync,name:'guild unavailable',guild:99},
  ...['repair-ticket','sync-ticket','known-issue'].map(sub=>({...staff,name:sub,sub,options:{public_id:'SUP-A'}})),
  {name:'next role tick',jobs:true,game:{'GET links/unsynced':{links:[]}}},
  {...sync,name:'manual',game:{'GET links/unsynced':{links},'POST links/link31/synced':{}},
    faults:[[new RegExp('GET guilds/.+/members/'+id(32)),404],[new RegExp('PUT guilds/.+/members/'+id(33)),403]]},
  {...sync,name:'manual failure',game:{'GET links/unsynced':down}},
  adjust('role synced',{}, {game:{'POST xp/role-sync':{}}}),
  adjust('no profile',{profileId:null},{},{reason:' '}),
  adjust('no threshold',{newLevel:1},{},{reason:'R'.repeat(501),amount:-10}),
  adjust('no member',{targetDiscordUserId:id(35)},{faults:[[/^GET guilds/,404]]},{user:35}),
  adjust('add failed',{},{faults:[[/^PUT guilds/,403]]}),
  adjust('sync failed',{},{game:{'POST xp/role-sync':down}}),
  adjust('adjust failed',{},{game:{'POST xp/adjustments':down}}),
  {...cleanup,name:'preview',act:seed},
  {...cleanup,name:'filtered',options:{public_id:' sup-b ',scan_limit:200}},
  {...cleanup,name:'none',options:{scan_limit:0,public_id:'SUP-C'}},
  {...cleanup,name:'delete',options:{confirm:true},faults:[[/^DELETE channels/,403]]},
  {...cleanup,name:'fetch failed',faults:[[/^GET channels/,403]]},
  {...cleanup,name:'unavailable',async act(lab,until){
    // Delete just after a poll so the next timer cannot race the command for the 404.
    await until(()=>lab.step.idle.some(r=>r.path.endsWith('/support/tickets/unposted')))
    lab.event('CHANNEL_DELETE',channel(5))
    lab.touch()
  },faults:[[/^GET channels/,404]]}
]
