import {host} from '../host.mjs'
import {id} from '../fixtures.mjs'

const channel = (n,name,type=0)=>({id:id(n),name,type})
const mixed = {
  roles:[{id:id(80),name:'Linked Account'}],
  channels:[channel(81,'Support',4), channel(82,'welcome'), channel(83,'support-triage'),channel(84,'rules')],
  messages:[
    {id:id(85),channel_id:id(82),author:{id:id(20)},content:'**Welcome to PocketRealm**'},
    {id:id(86),channel_id:id(84),author:{id:id(1)},content:'**Server rules**\nOlder instructions'},
  ],
  hooks:[{id:id(87),name:'PocketRealm Support',channel_id:id(83)}],
  rules:[{id:id(88),name:'PocketRealm: mention protection',trigger_type:5},
    {id:id(89),name:'Existing keywords',trigger_type:1}],
}
export default host('setup',[
  {name:'first'},
  {name:'repeat',resume:true},
  {name:'mixed',seed:mixed,local:true,env:{DISCORD_BOT_TOKEN:'',DISCORD_GUILD_ID:''}},
  {name:'resume mixed',resume:true},
  {name:'existing webhook URL',seed:{...mixed,hooks:[...mixed.hooks,
    {id:id(92),name:'PocketRealm Support',channel_id:id(83),direct:true}]}},
  {name:'offline',offline:true,reject:true},
  {name:'interrupted',fault:403},
  {name:'continue after 403',resume:true},
  ...[401,404,429,500,'broken','disconnect'].map(fault=>({name:'setup '+fault,fault})),
  ...['DISCORD_BOT_TOKEN','DISCORD_GUILD_ID'].flatMap(key=>[undefined,'   '].map(value=>({
    name:(value?'blank ':'missing ')+key,env:{[key]:value},reject:true,
  }))),
  ...[3,4,5].map(trigger_type=>({name:'unmanaged rule '+trigger_type,
    seed:{rules:[{id:id(90),name:'Other',trigger_type}]},reject:true})),
  {name:'stale rule',seed:{rules:[{id:id(91),name:'PocketRealm: private data guard',trigger_type:4}]},reject:true},
  {name:'setup 400',fault:400},
])
