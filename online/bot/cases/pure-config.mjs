import {env,id} from '../fixtures.mjs'
export default async function(call) {
  const parse = data=>call('config','parseBotConfig',data)
  const emoji = '<:ok_'+1+':'+id(40)+'>'
  const full = {...env, DISCORD_WELCOME_CHANNEL_ID:id(10), DISCORD_SUPPORT_STAFF_ROLE_IDS:id(11)+', '+id(12),
    DISCORD_XP_IGNORED_CHANNEL_IDS:id(13), DISCORD_XP_ELIGIBLE_CHANNEL_IDS:id(14),
    DISCORD_LEVEL_ROLE_MAP:'10:'+id(8)+', 01 : '+id(9)+',1:'+id(12), DISCORD_EMOJI_MAP:'success='+emoji}
  await parse(env)
  await parse(Object.fromEntries(Object.entries(full).map(([k,v])=>[k,' '+v+' '])))
  await parse({})
  for (const key of Object.keys(full)) {
    const copy = {...full}
    delete copy[key]
    await parse(copy)
    for (const value of ['  ','bad']) await parse({...full,[key]:value})
  }
  for (const length of [16,17,18,19,20,21]) await parse({...env,DISCORD_CLIENT_ID:'1'.repeat(length)})
  for (const value of ['1','1:2:3','0:'+id(1),'-1:'+id(1),'2.5:'+id(1),'1:22','1:'+id(1)+',',' '])
    await call('config','parseLevelRoleMap',value)
  for (const value of ['',id(1)+',',id(2)+', '+id(2)]) await call('config','parseSnowflakeList',value)
  const keys = (await call('discord/emojis','DISCORD_EMOJI_KEYS')).value
  await call('discord/emojis','DEFAULT_DISCORD_EMOJIS')
  for (const key of keys) {
    await call('discord/emojis','formatDiscordEmoji',key)
    await call('discord/emojis','formatDiscordEmoji',key,{[key]:emoji},'?')
  }
  for (const value of ['',' =a','duel=','duel=b=c','other=x','duel=⭐','duel=<:a:'+id(1)+'>',
    'duel=<:ab:123>','duel=<:'+'a'.repeat(33)+':'+id(1)+'>','duel='+emoji+', duel = <a:OK:'+id(2)+'>',
    keys.map(k=>k+'='+emoji).join(',')]) await call('discord/emojis','parseDiscordEmojiMap',value)
}
