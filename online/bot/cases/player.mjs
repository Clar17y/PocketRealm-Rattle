import {id,profile,rank,skills,turns} from '../fixtures.mjs'
import {down,unlinked,error} from '../game.mjs'
const steps = []
for (const [command,value] of Object.entries({profile,turns,skills,rank})) {
  const options = command==='rank'?{category:' Arena '}:{}
  const path = 'GET users/'+id(20)+'/'+(command==='rank'?'rank/pvp_rating':command)
  for (const [name,response] of Object.entries({found:{[command]:value},unlinked,missing:error('DISCORD_PLAYER_NOT_FOUND'),failure:down}))
    steps.push({name:command+' '+name,command,options,game:{[path]:response}})
}
export default [...steps,
  {name:'other',command:'profile',options:{user:21},game:{['GET users/'+id(21)+'/profile']:{profile}}},
  {name:'other unlinked',command:'profile',options:{user:21},game:{['GET users/'+id(21)+'/profile']:unlinked}},
  {name:'unknown category',command:'rank',options:{category:'??'}},
  {name:'rejected category',command:'rank',options:{category:'xp'},game:{['GET users/'+id(20)+'/rank/character_xp']:error('INVALID_CATEGORY')}},
  ...['','PvP','zzzz'].map(category=>({name:'complete '+category,command:'rank',focus:true,options:{category}})),
  {name:'other completion',command:'wiki',focus:true,options:{query:'a'}},
  {name:'unknown command',command:'retired'},
  {name:'unknown button',button:'other:yes'},
  {name:'unknown modal',modal:'other',fields:{x:'test'}},
  {name:'ignored context',command:'inspect',context:true}
]
