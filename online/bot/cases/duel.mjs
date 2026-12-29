import {id,date,result,replay} from '../fixtures.mjs'
import {down,error} from '../game.mjs'
const create = {command:'duel',channel:7,options:{opponent:21}}
const duel = {...result,status:'pending',expiresAt:date}
const ok = {'POST duels':{duel},'POST duels/d1/message':{}}
const accept = {button:'duel:accept:d1:'+id(20),channel:7}
const decline = {button:'duel:decline:d1:'+id(20),channel:7}
const resolved = {'POST duels/d1/resolve':{duel:{...result,status:'resolved',replay}}}
const show = {button:'duel:replay:d1:2',channel:7}
const old = {flags:0}
const edit = /^PATCH webhooks/
const callback = /^POST interactions/
const links = ['DISCORD_LINK_REQUIRED','DISCORD_DUEL_CHALLENGER_LINK_REQUIRED','DISCORD_DUEL_TARGET_LINK_REQUIRED']
export default [
  {...create,name:'wrong channel',channel:14},
  {...create,name:'outside',dm:true},
  {...create,name:'self',options:{opponent:20}},
  {...create,name:'bot',options:{opponent:1}},
  {...create,name:'no permission',permissions:'0'},
  {...create,name:'challenge',game:ok},
  {...create,name:'record failed',game:{...ok,'POST duels/d1/message':down}},
  {...create,name:'send failed',game:{'POST duels':{duel}},faults:[[/^POST channels/,403]]},
  ...[...links,'DISCORD_PLAYER_NOT_FOUND','DISCORD_DUEL_CHALLENGER_PLAYER_NOT_FOUND','DISCORD_DUEL_TARGET_PLAYER_NOT_FOUND',
    'DISCORD_SELF_CHALLENGE','DISCORD_DUEL_SELF_CHALLENGE','OTHER'].map(code=>({...create,name:'create '+code,game:{'POST duels':error(code)}})),
  {...accept,name:'wrong player',actor:21},
  {...decline,name:'decline'},
  {...accept,name:'accept',game:resolved},
  ...[...links,'DISCORD_DUEL_EXPIRED','DISCORD_DUEL_NOT_PENDING','DISCORD_DUEL_NOT_FOUND',404,409,410,500]
    .map(code=>({...accept,name:'resolve '+code,game:{'POST duels/d1/resolve':typeof code==='number'?error('OTHER',code):error(code)}})),
  {...accept,name:'old edit',message:old,game:resolved,faults:[[edit,403]]},
  {...accept,name:'current edit',game:resolved,faults:[[edit,403]]},
  {...decline,name:'old update',message:old,faults:[[callback,403]]},
  {...decline,name:'notice lost',message:old,faults:[[callback,403,403]]},
  {...show,name:'page',game:{'GET duels/d1/replay':{replay:{...replay,page:2,entries:['test']}}}},
  {...show,name:'page failed',game:{'GET duels/d1/replay':down}},
  {...show,name:'page notice lost',game:{'GET duels/d1/replay':down},faults:[[/^POST webhooks/,403]]},
  {name:'builds',button:'duel:builds:d1'},
  {name:'rematch',button:'duel:rematch:d1'},
  {name:'bad page',button:'duel:replay:d1:0'}
]
