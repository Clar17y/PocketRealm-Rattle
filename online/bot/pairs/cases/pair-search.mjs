import { now } from '../../../reference/session.mjs'

export default async function({step,db}) {
  for (const [command,queries] of Object.entries({
    item:['Copper Ingot','sword','Coper Ore','zzzzzzz'],
    mob:['Field Mouse','Rat King','rat','Field Mous','zzzzzzz'],
    resource:['Iron Ore','ore','wood','Coper Ore','zzzzzzz'],
    wiki:['turns','combat','skill points','pvp','zzzzzzz']
  })) {
    await step(command+' choices',{command,focus:true,options:{query:queries[0].slice(0,3)}})
    for (const query of queries) await step(command+' '+query,{command,options:{query}})
  }
  await step('rank choices',{command:'rank',focus:true,options:{category:'PvP'}})
  await step('retired mine',{act:async()=>{
    const {id:seasonId} = await db.season.create({data:{name:'First',status:'ended',
      startsAt:new Date(+now-200000),endsAt:new Date(+now-1)}})
    const {id:zoneId} = await db.zone.create({data:{name:'Old Mine',seasonId,travelCost:1}})
    const item = await db.itemTemplate.create({data:{name:'Blue Quartz',seasonId,tier:1,itemType:'resource',baseStats:{}}})
    const mob = await db.mobTemplate.create({data:{name:'Quartz Bat',seasonId,zoneId,hp:10,accuracy:1,
      defence:1,evasion:1,damageMin:1,damageMax:2,xpReward:2}})
    await db.dropTable.create({data:{mobTemplateId:mob.id,itemTemplateId:item.id,dropChance:'0.1234'}})
    await db.resourceNode.create({data:{zoneId,resourceType:item.name,baseYield:1,
      skillRequired:'mining',discoveryChance:'0.2534'}})
  }})
  for (const [command,query] of Object.entries({item:'Blue Quartz',mob:'Quartz Bat',resource:'Quartz'}))
    await step('retired '+command,{command,options:{query}})
}
