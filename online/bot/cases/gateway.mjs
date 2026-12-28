import {id} from '../fixtures.mjs'
import {member,channel,role,message,user} from '../discord.mjs'
const reconnect = (name,trigger)=>({name,async act(lab,until) {
  const sessions = lab.sessions
  trigger(lab)
  await until(()=>lab.sessions>sessions,22000)
  if (name==='lost heartbeat' && !lab.missed) throw Error('No heartbeat received')
}})
const guild_id = id(2)
const ping = {staff:true,command:'announcement'}
const chat = n=>({...message(n,id(14)),author:user(20),member:member(20),content:'A long enough message here',guild_id})
export default Object.assign([
  {name:'second guild',act(lab){
    lab.event('GUILD_CREATE',{...lab.guild(),id:id(90),name:'Other',members:[member(1)],roles:[{...role(2),id:id(90)}],channels:[],threads:[]})
    lab.event('GUILD_MEMBER_ADD',{guild_id:id(90),...member(43)})
  }},
  {name:'remove role',...ping,act:lab=>lab.event('GUILD_ROLE_DELETE',{guild_id,role_id:id(11)})},
  {name:'restore role',...ping,act:lab=>lab.event('GUILD_ROLE_CREATE',{guild_id,role:role(11)})},
  {name:'change channel',act(lab){
    lab.event('CHANNEL_UPDATE',channel(14,0,'staff'))
    lab.event('MESSAGE_CREATE',chat(800))
  }},
  {name:'restore channel',act(lab){
    lab.event('CHANNEL_UPDATE',channel(14))
    lab.event('MESSAGE_CREATE',chat(801))
  },game:{'POST xp/messages':{result:{eligible:false,reason:'daily_cap'}}}},
  reconnect('reconnect',lab=>lab.send({op:7,d:null})),
  reconnect('resumable',lab=>lab.send({op:9,d:true})),
  reconnect('lost heartbeat',lab=>{lab.noAck=true}),
  reconnect('invalid session',lab=>lab.send({op:9,d:false})),
  {name:'fatal',act:lab=>lab.close(4014),pause:800},
  {name:'job after close',jobs:true,game:{'GET notifications/pending':{events:[]}}},
  {name:'stop after close',signal:'SIGTERM'}
],{heartbeat:400})
