import {host} from '../host.mjs'
import {env,id} from '../fixtures.mjs'

const optional = ['DISCORD_WELCOME_CHANNEL_ID','DISCORD_SUPPORT_STAFF_ROLE_IDS','DISCORD_XP_IGNORED_CHANNEL_IDS',
  'DISCORD_XP_ELIGIBLE_CHANNEL_IDS','DISCORD_LEVEL_ROLE_MAP','DISCORD_EMOJI_MAP']
export default host('emojis',[
  {name:'first'},
  {name:'repeat',resume:true},
  {name:'asset setting',fromEnv:true,seed:{items:[{name:'hp_full',id:id(81)},{name:'other',id:id(82)}]}},
  {name:'interrupted',fault:403,reject:true},
  {name:'continue after 403',resume:true},
  ...[401,404,429,500,'broken','disconnect'].map(fault=>({
    name:'upload '+fault,fault,reject:![429,500].includes(fault),
  })),
  {name:'no PNGs',empty:true,reject:true},
  {name:'offline',offline:true,reject:true},
  ...Object.keys(env).map(key=>({name:'missing '+key,env:{[key]:undefined},reject:true})),
  ...[...Object.keys(env),...optional].map(key=>({
    name:'bad '+key,env:{[key]:key==='DISCORD_BOT_TOKEN'?'  ':'bad'},reject:true,
  })),
  {name:'bad LOG_LEVEL',log:'unknown',reject:true},
])
