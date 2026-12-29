import { id } from '../../fixtures.mjs'
import { user, member, message } from '../../discord.mjs'
import { now } from '../../../reference/session.mjs'

async function xp({step,db}) {
  const say = (name,content,actor=20,ch=14)=>step(name,{act:lab=>{
    lab.event('MESSAGE_CREATE',message(7000+lab.steps.length,id(ch),{
      guild_id:id(2),author:user(actor),member:member(actor),content
    }))
  }})
  const adjust = (name,amount,staff=true)=>step(name,{actor:21,command:'staff',staff,sub:'xp-adjust',
    options:{user:20,amount,reason:'Event bonus'}})
  const text = 'Where is the entrance to the mine?'
  await say('too short','x')
  await say('command',' /help please')
  await say('bot',text,1)
  await say('excluded channel',text,20,13)
  await say('first award',text)
  await say('cooldown','How many turns will I need?')
  await step('cooldown expires',{pause:1550})
  await say('same fingerprint',text)
  await adjust('no staff role',100,false)
  await adjust('promotion',110)
  await adjust('demotion',-100)
  await adjust('clamp',-300)
  await step('last point available',{act:()=>db.discordCommunityProfile.updateMany({
    where:{discordUserId:id(20)},data:{dailyXp:499,dailyXpDate:now,xp:99,level:1}
  })})
  await say('last point','The mine is north of here.')
  await step('wait for another grant',{pause:1550})
  await say('daily cap','What tools will I need?')
  await step('yesterday',{act:()=>db.discordCommunityProfile.updateMany({
    where:{discordUserId:id(20)},data:{dailyXpDate:new Date(+now-86400000)}
  })})
  await say('new day','Bring a pickaxe for the ore.')
}
xp.env = {DISCORD_XP_IGNORED_CHANNEL_IDS:id(13)}
export default xp
