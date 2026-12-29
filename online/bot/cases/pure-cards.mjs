import {id,date,env,item,mob,resource,profile,rank,turns,skills,ticket,preferences,notices} from '../fixtures.mjs'

export default async function(call) {
  const custom = '<:test:'+id(50)+'>'
  const map = Object.fromEntries((await call('discord/emojis','DISCORD_EMOJI_KEYS')).value.map(k=>[k,custom]))
  const odd = '@everyone **Test** #1'
  for (const emoji of [{},map]) {
    for (const [kind,...values] of [
      ['Profile',profile,{username:odd,characterLevel:0,realmLabel:null,activeTitle:null}],
      ['Skills',skills,[]],
      ['Turns',turns,{currentTurns:0},{currentTurns:42,timeToCapMs:-5,lastRegenAt:'bad'},
        {currentTurns:4,timeToCapMs:3600000},{currentTurns:3,timeToCapMs:1}],
      ['Rank',rank,{category:'skill--foo_bar',rank:null,score:null},{category:'xp',rank:1,score:0,lastRefreshedAt:'bad'}]
    ]) for (const value of values) await call('interactions/playerCommands','build'+kind+'Card',value,emoji)
    await call('discord/welcome','buildWelcomeCard',id(20),{emojiMap:emoji,duelsChannelId:id(7),webBaseUrl:env.POCKETREALM_WEB_BASE_URL})
    for (const status of ['new','needs_info','accepted','rejected','security','closed'])
      await call('support/triageCards','buildTriageCard',{...ticket,status,...(status==='closed' ?
        {summary:'',sensitivityFlags:[],realmLabel:null,createdAt:'bad'}:{})},emoji)
    for (const prefs of [[],preferences.slice(0,5),preferences])
      await call('interactions/notifyCommand','buildPreferenceCard',prefs,emoji)
    for (const [type,payload] of [...Object.entries(notices),['expedition_finished',{tier:1,outcome:'failed',attempts:4}],['unknown',{}]])
      await call('notifications/notificationPoll','buildNotificationCard',{type,payload},env.POCKETREALM_WEB_BASE_URL+'/',emoji)
    for (const kind of ['item','mob','resource']) {
      await call('discord/lookupCard','buildSuggestionCard',odd,['A','B_C'],kind,emoji)
      await call('discord/lookupCard','buildNotFoundCard',odd,kind,emoji)
    }
  }
  const many = Array.from({length:17},(_,i)=>({mobName:'Fox',zoneName:'Lake',dropRatePct:3.5,
    itemName:'Egg',itemType:'food',tier:1,minQty:1,maxQty:i+1}))
  const season = {name:odd}
  const flavor = 'x'.repeat(301)
  for (const [kind,...values] of [
    ['Item',item,{...item,requiredLevel:4},{...item,slot:'main',weightClass:'light',season,requiredSkill:'melee',
      stats:[{key:'HP',value:5}],sellPrice:0,flavorText:flavor,sources:{drops:many,craft:{skillType:'smithing',
        requiredLevel:10,turnCost:4,xpReward:7,materials:many.map(()=>({name:'Ore',quantity:2}))}}}],
    ['Mob',mob,{...mob,zones:['Lake',odd]},{...mob,isBoss:true,isExpeditionMob:true,season,drops:many,flavorAppearance:flavor}],
    ['Resource',resource,{query:odd,resources:[{name:'Gem',tier:null,zones:many.slice(0,9).map(()=>({name:'Sea',
      levelRequired:3,skillRequired:'Dive',baseYield:4,discoveryChancePct:12,minCapacity:1,maxCapacity:5}))},
      ...Array(15).fill(resource.resources[0])]}]
  ]) for (const value of values) await call('discord/lookupCard','build'+kind+'Card',value,{})
  for (const everyone of [false,true]) for (const message of ['  ','# Announcement','# Just a title','plain @here',
    '# @everyone\r\n## Part\r### Small\n#### Deeper\n- bullet\n* next\n• here\n\n\n  # indent  \n@here @hereafter',
    '## Title\n```\n# raw\n  - demo\n```','x'.repeat(3878),'x'.repeat(3900)])
    await call('discord/announcementCard','buildAnnouncementCard',{message,everyone},everyone?{emojiMap:map}:{})
  await call('discord/v2Card','textCard',{title:'Hello',lines:['','detail'],accentColor:0})
  for (const key of ['info','warning','success','error']) await call('discord/v2Card','statusCard',key,'Status','Detail',{},{ephemeral:true})
  await call('discord/messageFormat','botStatus','info','Status','Detail')
  await call('discord/messageFormat','compactLines',['','A',null,false,' ','B'])
  for (const prior of [true,false,null]) for (const pending of [true,false,null])
    await call('discord/welcome','shouldWelcomeAfterMemberUpdate',{pending:prior},{pending})
  await call('utils','escapeDiscordText','@here <@!123> \\ `*_{}[]()#+.!|><~- 🎵')
  for (const limit of [0,2,3,4,5,6,7,8,9]) await call('utils','truncateText','a🎵bcdef',limit)
  for (const value of [date,'invalid','1969-12-31T23:59:59.500Z'])
    for (const style of ['F','R']) await call('utils','formatDiscordTimestamp',value,style,'?')
}
