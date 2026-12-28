import {id,date} from './fixtures.mjs'
import {address} from './gateway.mjs'

export const user = n=>({id:id(n),username:'player'+n,discriminator:'0001',avatar:null,bot:n===1})
export const member = (n,roles=[],pending=false)=>({user:user(n),roles,joined_at:date,pending,flags:0,deaf:false,mute:false})
export const role = n=>({id:id(n),name:n===2?'@everyone':'role'+n,position:n,permissions:'3072',color:0,managed:false,mentionable:true,hoist:false})
export const channel = (n,type=0,name='chat')=>({id:id(n),guild_id:id(2),name,type,position:n,permission_overwrites:[]})
export const thread = n=>({...channel(n,12,'follow-up'),parent_id:id(5),owner_id:id(1),
  thread_metadata:{archived:false,locked:false,invitable:false,archive_timestamp:date,auto_archive_duration:1440}})
export const message = (num,channel_id,data={})=>({id:id(num),channel_id,author:user(1),content:'',type:0,flags:0,
  timestamp:date,edited_timestamp:null,tts:false,mention_everyone:false,mentions:[],mention_roles:[],attachments:[],embeds:[],components:[],pinned:false,...data})
export const container = content=>({type:17,components:[{type:10,content}]})

export function discord(lab,firstId) {
  lab.bot = user(1)
  lab.channels = new Map([channel(3),channel(4),channel(5),channel(6,4),channel(7,0,'duels'),channel(10),
    channel(13),channel(14),channel(15),thread(16)].map(c=>[c.id,c]))
  lab.members = new Map([member(1),member(20),member(21)].map(m=>[m.user.id,m]))
  lab.roles = new Map([2,8,9,11,12,17,18].map(n=>[id(n),role(n)]))
  lab.messages = new Map()
  lab.interactions = new Map()
  lab.guild = ()=>({id:id(2),name:'Realm',icon:null,owner_id:id(22),afk_timeout:60,
    roles:[...lab.roles.values()],members:[...lab.members.values()],emojis:[],stickers:[],features:[],presences:[],
    channels:[...lab.channels.values()].filter(c=>c.type!==12),threads:[thread(16)],voice_states:[],member_count:3,
    unavailable:false,large:false,joined_at:date,verification_level:0,default_message_notifications:0,explicit_content_filter:0})
  let next = firstId
  lab.issue = kind=>{
    const value = id(next++)
    lab.step.ids.push({value,kind})
    return value
  }
}

export function interaction(lab,s,n=1000+lab.steps.length) {
  const actor = s.actor??20
  const who = member(actor,s.staff?[id(11)]:[])
  const ch = lab.channels.get(id(s.channel??14))??channel(s.channel??14)
  const token = 'interaction-'+n
  const data = {id:id(n),type:2,application_id:id(1),token,version:1,locale:'en-US',channel_id:ch.id,
    channel:ch,app_permissions:s.permissions??'3072',authorizing_integration_owners:{},entitlements:[],attachment_size_limit:10485760,
    ...(s.dm ? {user:who.user} : {guild_id:id(s.guild??2),guild_locale:'en-US',member:{...who,permissions:'3072'}})}
  if (s.button) {
    data.type = 3
    data.message = message(3000+n,ch.id,{flags:32768,...s.message})
    lab.messages.set(data.message.id,data.message)
    data.data = {custom_id:s.button,component_type:2}
  } else if (s.modal) {
    data.type = 5
    data.data = {custom_id:s.modal,components:Object.entries(s.fields).map(([custom_id,value])=>
      ({type:1,components:[{type:4,custom_id,value}]}))}
  } else {
    const users = {}
    let options = Object.entries(s.options??{}).map(([name,value])=>{
      if (name==='user'||name==='opponent') {
        users[id(value)] = user(value)
        return {name,type:6,value:id(value)}
      }
      return {name,value,type:typeof value==='boolean'?5:typeof value==='number'?4:3,...(s.focus?{focused:true}:{})}
    })
    if (s.sub) options = [{name:s.sub,type:1,options}]
    if (s.focus) data.type = 4
    data.data = {id:id(50),name:s.command,type:s.context?2:1,options,resolved:{users}}
    if (s.context) {
      users[id(21)] = user(21)
      data.data.target_id = id(21)
    }
  }
  lab.interactions.set(token,data)
  lab.event('INTERACTION_CREATE',data)
}

export function rest(lab,r) {
  const {method,path,body} = r
  if (!path.startsWith('/api/v10/')) throw Error('Unknown Discord path '+path)
  const [root,a,b,c,d,e,...tail] = path.slice(9).split('/')
  const route = method+' '+path.slice(9)
  if (tail.length || (root==='channels' && d) || (root==='interactions' && d) ||
      (root==='webhooks' && e)) throw Error('Unexpected Discord request '+route)
  const replies = lab.faults.find(f=>f.match.test(route) && f.values.length)
  const fault = replies?.values.shift()
  let lane = 'main'
  if (lab.current.jobs) {
    if (root==='guilds') lane = 'links'
    else if (a===id(5)) lane = 'support'
    else lane = 'notifications'
  }
  lab.log(r,lane)
  const answer = fn=>{
    if (fault) return typeof fault==='number' ?
      {status:fault,body:{message:'Rejected',code:50013}} : fault
    const data = fn()
    return data===undefined?{status:204}:{body:data}
  }
  if (route==='GET gateway/bot') return answer(()=>({url:address,shards:1,
    session_start_limit:{total:1000,remaining:999,reset_after:60000,max_concurrency:1}}))
  if (route==='PUT applications/'+id(1)+'/guilds/'+id(2)+'/commands') return answer(()=>body)
  if (root==='interactions' && lab.interactions.get(b)?.id===a && c==='callback' && method==='POST')
    return answer(()=>{
      const source = lab.interactions.get(b)
      source.updating = body.type===6
      if (body.type===7 && source.message)
        lab.messages.set(source.message.id,{...source.message,...body.data})
    })
  if (root==='webhooks' && a===id(1) && lab.interactions.has(b) &&
    ((method==='PATCH' && c==='messages' && d==='@original') || (method==='POST' && !c))) {
    const source = lab.interactions.get(b)
    return answer(()=>{
      const reply = message(0,source.channel_id,{...body,id:source.message?.id??lab.issue('reply')})
      if (method==='PATCH' && source.updating && source.message) lab.messages.set(reply.id,reply)
      return reply
    })
  }
  if (root==='users' && method==='GET' && !b && /^\d+$/.test(a)) return answer(()=>({...user(22),id:a}))
  if (route==='POST users/@me/channels') return answer(()=>{
    const recipient = {...user(22),id:body.recipient_id}
    const dm = {type:1,id:lab.issue('dm-'+recipient.id),recipients:[recipient]}
    lab.channels.set(dm.id,dm)
    return dm
  })
  if (root==='guilds' && a===id(2) && b==='members') {
    if (method==='GET' && !d) return answer(()=>{
      const m = lab.members.get(c)??{...member(22),user:{...user(22),id:c}}
      lab.members.set(c,m)
      return m
    })
    if (method==='PUT' && d==='roles' && lab.roles.has(e)) return answer(()=>{
      const m = lab.members.get(c)
      if (m && !m.roles.includes(e)) m.roles.push(e)
    })
  }
  if (root==='channels') {
    const ch = lab.channels.get(a)
    if (!b && method==='GET' && (ch || fault)) return answer(()=>ch)
    if (ch?.type===12) {
      if (!b && method==='PATCH') return answer(()=>{
        ch.thread_metadata.archived = body.archived
        return ch
      })
      if (!b && method==='DELETE') return answer(()=>{ lab.channels.delete(a); return ch })
      if (b==='thread-members' && method==='PUT') return answer(()=>{ (ch.people??=[]).push(c) })
    }
    if (ch && b==='threads' && method==='POST') return answer(()=>{
      const created = {...thread(0),...body,id:lab.issue('thread'),parent_id:a}
      lab.channels.set(created.id,created)
      return created
    })
    if (ch && b==='messages') {
      if (!c && method==='GET') return answer(()=>[...lab.messages.values()].filter(m=>m.channel_id===a).reverse().slice(0,Number(r.query.limit)))
      if (method==='DELETE' && lab.messages.get(c)?.channel_id===a) return answer(()=>{ lab.messages.delete(c) })
      if ((!c && method==='POST') || (c && method==='PATCH' && lab.messages.get(c)?.channel_id===a)) return answer(()=>{
        const msg = message(0,a,{...lab.messages.get(c),...body,id:c??lab.issue('message-'+a)})
        lab.messages.set(msg.id,msg)
        return msg
      })
    }
  }
  throw Error('Unexpected Discord request '+route)
}
