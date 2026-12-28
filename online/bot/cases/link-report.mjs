import {id,date,profile,ticket} from '../fixtures.mjs'
import {down,unlinked} from '../game.mjs'
const modal = 'report:'+id(20)
const fields = {title:'  No HP  ',description:'   Failure on turn 3 ',steps:' A then B ',area:' COMBAT ',privacy:' Public-Candidate '}
export default [
  {name:'link outside',command:'link',dm:true},
  {name:'code',command:'link',game:{'POST link-codes':{code:'TEST123',expiresAt:date}}},
  {name:'invalid expiry',command:'link',game:{'POST link-codes':{code:'TEST234',expiresAt:'bad'}}},
  {name:'code refused',command:'link',game:{'POST link-codes':down}},
  {name:'report outside',command:'report',dm:true},
  ...Object.entries({linked:{profile},unlinked,outage:down}).map(([name,value])=>
    ({name,command:'report',game:{['GET users/'+id(20)+'/profile']:value}})),
  {name:'form outside',modal,fields,dm:true},
  {name:'send',modal,fields,game:{'POST reports':{ticket}}},
  {name:'actor and defaults',modal,actor:21,fields:{...fields,steps:' ',area:'bad',privacy:'?'},game:{'POST reports':{ticket}}},
  {name:'lost link',modal,fields,game:{'POST reports':unlinked}},
  {name:'submit failed',modal,fields,game:{'POST reports':down}}
]
