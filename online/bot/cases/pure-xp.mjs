import {createHash} from 'node:crypto'
import {id} from '../fixtures.mjs'

export default async function(call) {
  async function evaluate(change,config={}) {
    const message = {id:id(30),content:'A long enough message',author:{id:id(20)},guildId:id(2),channelId:id(3),...change}
    const step = await call('xp/messageXp','evaluateXpMessage',message,{config})
    if (!step.value?.fingerprint) return
    const text = message.content.normalize('NFKC').toLowerCase()
      .replace(/https?:\/\/\S+/g,'<url>').replace(/<@!?\d+>/g,'<user>')
      .replace(/<#\d+>/g,'<channel>').replace(/<@&\d+>/g,'<role>')
      .replace(/[^\p{Letter}\p{Number}\s<>]/gu,' ').replace(/\s+/g,' ').trim()
    if (createHash('sha256').update(text).digest('hex') !== step.value.fingerprint) throw Error('Normalization mismatch')
    step.normalized = text
  }
  for (const content of [null,'','   /command here',' !hello world','?hello world','　ｈｅＬＬＯ   Ⅲ  café ',
    'Ω 漢字 \n ß e\u0301 １２３','🎶!!.....🏠🏠🏠🏠','<@1> <@!12> <@&3> <#456> <abc>','HTTP://ONE?x=12 https://two. www.a',
    'ＦＵＬＬ width Ⅲ Café cafe\u0301 Ω 漢字 １２３','🎶'.repeat(10),'?hello world this counts',
    ...Array.from({length:21},(_,i)=>'  '+'x'.repeat(i)+' ')]) await evaluate({content})
  for (const key of ['guildId','author','channelId','id']) await evaluate({[key]:null})
  await evaluate({author:{bot:true}})
  await evaluate({channelId:null,channel:{id:id(3)}})
  for (const type of [0,1,3,11,12]) await evaluate({channel:{type}})
  for (const name of [' Duels ','supporter','The Staff room','mOd chat','Moderation  log','duel','moderators']) await evaluate({channel:{name}})
  for (const config of [{xpIgnoredChannelIds:[id(3)]},{xpEligibleChannelIds:[id(4)]},{xpEligibleChannelIds:[id(3)]},
    {duelsChannelId:id(3)},{supportTriageChannelId:id(3)},{supportCategoryId:id(6)}]) await evaluate({channel:{parentId:id(6)}},config)
}
