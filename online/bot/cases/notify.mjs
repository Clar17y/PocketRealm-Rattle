import {preferences} from '../fixtures.mjs'
import {down,unlinked} from '../game.mjs'
const read = 'GET notifications/preferences'
const write = 'POST notifications/preferences'
const panel = {preferences}
const button = 'notify:toggle:pvp_attack:1'
const off = 'notify:toggle:pvp_attack:0'
const blocked = [[/^POST channels\/\d+\/messages$/,403]]
export default [
  {name:'outside',command:'notify',dm:true},
  {name:'outside toggle',button,dm:true},
  ...Object.entries({panel,unlinked,down}).map(([name,value])=>({name,command:'notify',game:{[read]:value}})),
  {name:'unlinked toggle',button,game:{[write]:unlinked}},
  {name:'write failed',button,game:{[write]:down}},
  {name:'enable',button,game:{[write]:{},[read]:panel}},
  {name:'disable',button:off,game:{[write]:{},[read]:panel}},
  {name:'blocked',button,game:{[write]:[{},{}],[read]:panel},faults:blocked},
  {name:'rollback failed',button,game:{[write]:[{},down],[read]:down},faults:blocked},
  {name:'refresh failed',button:off,game:{[write]:{},[read]:down}},
  {name:'edit failed',button,game:{[write]:{},[read]:panel},faults:[[/^PATCH webhooks/,404]]},
  {name:'bad type',button:'notify:toggle:unknown:1'}
]
