export const id = n => String(1500000000000000000n + BigInt(n))
export const env = {
  DISCORD_BOT_TOKEN: 'local-bot',
  DISCORD_CLIENT_ID: id(1), DISCORD_GUILD_ID: id(2),
  POCKETREALM_API_BASE_URL: 'https://game.example.invalid',
  POCKETREALM_WEB_BASE_URL: 'https://play.example.invalid',
  REDIS_URL: 'redis://127.0.0.1:6379',
  DISCORD_INTERNAL_API_KEY: 'x'.repeat(32),
  DISCORD_BOT_HEALTH_CHANNEL_ID: id(3), DISCORD_ANNOUNCEMENT_CHANNEL_ID: id(4),
  DISCORD_SUPPORT_TRIAGE_CHANNEL_ID: id(5), DISCORD_SUPPORT_CATEGORY_ID: id(6),
  DISCORD_DUELS_CHANNEL_ID: id(7), DISCORD_PLAYER_ROLE_ID: id(8), DISCORD_VERIFIED_ROLE_ID: id(9)
}
export const date = '2026-06-17T12:00:00.000Z'
export const ticket = {
  publicId:'SUP-ABCD1234', status:'new', privacy:'private', category:'bug', area:'combat',
  sensitivityFlags:['security','other'], title:'Missing HP', summary:'HP went below zero',
  realmLabel:'Realm 1', createdAt:date
}
export const notices = {
  pvp_attack:{attackerName:'Red'}, pvp_scout:{scouterName:'Blue'},
  boss_appeared:{bossName:'Ice',zoneName:'North'}, boss_defeated:{bossName:'Ice'},
  expedition_recruiting:{tier:2}, expedition_finished:{tier:3,outcome:'victory'},
  turns_capped:{currentTurns:1200,bankCap:1200,username:'Red'}
}
export const preferences = Object.keys(notices).map((type,i)=>({type,enabled:i%2===0}))
export const item = {
  name:'Axe', itemType:'weapon', slot:null, tier:1, weightClass:null, requiredSkill:null,
  requiredLevel:1, sellPrice:null, flavorText:null, season:null, stats:[], sources:{drops:[],craft:null}
}
export const mob = {name:'Fox',isBoss:false,isExpeditionMob:false,season:null,zones:[],flavorAppearance:null,drops:[]}
export const resource = {query:'ore',resources:[{name:'Iron',tier:2,zones:[]}]}
export const profile = {username:'Red',characterLevel:4,activeTitle:'Fighter',realmLabel:'Realm 1'}
export const skills = [{skillType:'magic',level:2,xp:100},{skillType:'wood_cutting',level:12,xp:3100}]
export const rank = {category:'pvp_rating',rank:7,totalPlayers:30,score:2000,lastRefreshedAt:date}
export const turns = {currentTurns:40,timeToCapMs:5400000,lastRegenAt:date}
export const result = {id:'d1',challengerUsername:'Red',targetUsername:'Blue',winnerUsername:'Red',
  isDraw:false,summary:{totalRounds:4,challengerHpRemaining:2,targetHpRemaining:0}}
export const replay = {id:'d1',status:'resolved',page:1,pageSize:12,hasMore:false,summary:null,entries:[]}
