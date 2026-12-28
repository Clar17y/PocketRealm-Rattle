import {id,profile} from '../fixtures.mjs'
import {error,down} from '../game.mjs'
const path = 'GET users/'+id(20)+'/profile'
const get = (name,response,extra={})=>({name,command:'profile',game:{[path]:response},...extra})
const edit = /^PATCH webhooks/
const callback = /^POST interactions/
const rate = {status:429,headers:{'retry-after':'0.25','x-ratelimit-scope':'shared'},
  body:{message:'Wait',retry_after:0.25,global:false}}
export default [
  {name:'health fails',start:true,faults:[[/^POST channels/,403]]},
  get('missing',error('MISSING',404)),get('unavailable',down),
  get('empty',{raw:''}),get('not JSON',{raw:'offline'}),
  get('unstructured refusal',{status:400,raw:'no'}),
  get('empty failure',{status:500,raw:''}),
  get('bad response',{status:400,body:{code:7,message:8}}),
  get('game disconnect',{drop:true}),
  get('late after defer',{delay:3200,body:{profile}}),
  get('late modal',{delay:3200,body:{profile}},{command:'report',faults:[[callback,404]]}),
  get('forbidden',{profile},{faults:[[edit,403]]}),
  get('disappeared',{profile},{faults:[[edit,404]]}),
  get('retry server',{profile},{faults:[[edit,503]]}),
  get('disconnect',{profile},{faults:[[edit,{drop:true}]],quiet:350}),
  get('rate limited',{profile},{faults:[[edit,rate]],quiet:550}),
  {name:'callback refused',command:'link',faults:[[callback,403]]}
]
