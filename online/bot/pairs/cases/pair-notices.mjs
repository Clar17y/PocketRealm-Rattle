import { id, notices } from '../../fixtures.mjs'
import { linked } from '../common.mjs'
import { now } from '../../../reference/session.mjs'
import { expeditionMember } from '../../../reference/fixtures.mjs'

export default async function({step,web,db,users}) {
  const {a,b} = users
  await step('linked recipient',{act:()=>linked(db,b)})
  await step('preferences',{command:'notify'})
  const toggle = (type,on=1)=>({button:'notify:toggle:'+type+':'+on})
  await step('refused test message',{...toggle('pvp_attack'),faults:[[/^POST channels\/\d+\/messages$/,403]]})
  for (const key of Object.keys(notices)) await step('enable '+key,toggle(key))
  await step('enabled',{command:'notify'})
  const delivery = {jobs:true,done:lab=>lab.step.lanes.notifications?.some(r=>r.path.endsWith('/ack'))}
  await step('in town',{act:()=>db.player.update({where:{id:a.id},data:{
    currentHp:1,lastHpRegenAt:now,currentZoneId:a.homeTownId
  }})})
  await web('scout','a','POST /pvp/scout',{targetId:b.id},delivery)
  await web('attack','a','POST /pvp/challenge',{targetId:b.id},delivery)
  await step('mute scouts',toggle('pvp_scout',0))
  await web('muted scout','a','POST /pvp/scout',{targetId:b.id},{pause:650})

  const wolf = await db.mobTemplate.findFirstOrThrow({where:{name:'Alpha Wolf',isBoss:true}})
  const spawn = await web('boss appears','d','POST /admin/boss/spawn',{
    mobTemplateId:wolf.id,zoneId:b.currentZoneId
  },delivery)
  const boss = spawn.web.json.encounter.id
  for (const actor of ['b','c']) await web('join '+actor,actor,'POST /boss/'+boss+'/signup',{})
  await step('wounded boss',{act:()=>db.bossEncounter.update({where:{id:boss},data:{
    currentHp:1,maxHp:300,nextRoundAt:now
  }})})
  await web('defeat','b','GET /boss/'+boss,undefined,delivery)
  await step('guild',{act:()=>db.guild.create({data:{
    name:'North Ridge',tag:'RDGE',leaderId:a.id,treasuryTurns:100000,
    members:{create:[{playerId:a.id,role:'leader'},{playerId:b.id,role:'officer'}]}
  }})})
  const start = await web('recruit','a','POST /expedition/launch',{tier:1},delivery)
  const expedition = start.web.json.expedition.id
  await step('last attempt',{act:()=>db.guildExpedition.update({where:{id:expedition},data:{
    status:'in_progress',wipeCount:2,members:{create:[a,b].map(p=>({
      ...expeditionMember(p.id),isKnockedOut:true,currentHp:0
    }))}
  }})})
  await web('expedition ends','b','POST /expedition/'+expedition+'/auto-resolve',undefined,delivery)

  await step('one turn short',{act:()=>db.turnBank.update({where:{playerId:b.id},data:{
    currentTurns:64799,lastRegenAt:new Date(+now-3600000),regenProgress:0
  }})})
  const full = await web('full bank','b','GET /turns',undefined,{pause:650})
  await step('show full bank',{command:'turns'})
  // The separate wall-clock sweep is absent. Start with its outbox row.
  await step('blocked delivery and retry',{jobs:true,act:()=>db.discordNotificationEvent.create({data:{
    discordUserId:id(20),discordGuildId:id(2),type:'turns_capped',
    payload:{username:b.username,currentTurns:full.web.json.currentTurns,bankCap:64800}
  }}),faults:[[/^POST channels\/\d+\/messages$/,403]],
    done:lab=>lab.step.lanes.notifications?.filter(r=>r.path.endsWith('/ack')).length===2})
}
