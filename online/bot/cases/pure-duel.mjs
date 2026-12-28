import {id,result,replay} from '../fixtures.mjs'
export default async function(call) {
  const card = (name,...args)=>call('discord/duelCard',name,...args)
  for (const name of ['DEFAULT_DUEL_EMOJI','DEFAULT_DUEL_ACTION_ICONS','DEFAULT_DUEL_RESULT_ICONS'])
    await call('discord/duelEmoji',name)
  await call('discord/duelCustomEmoji','DUEL_CUSTOM_EMOJI')
  for (const key of ['unknown','hp_full']) await call('discord/duelEmoji','customEmoji',key,'?')
  for (const n of [-1,0,0.5,2.49,2.5,10,11]) {
    await call('discord/duelEmoji','roundResourceValue',n)
    for (const max of [0,10]) await call('discord/duelEmoji','renderResourceBar',n,max,{full:'+',empty:'.'},5)
  }
  await card('buildChallengeCard',{duelId:'d1',challengerMention:'<@'+id(20)+'>',opponentMention:'<@'+id(21)+'>',opponentDiscordUserId:id(21)})
  await card('buildDeclineCard',{declinerMention:'<@'+id(21)+'>'})
  for (const change of [{},{winnerUsername:'Blue',summary:'  done '},{winnerUsername:null,summary:null},
    {winnerUsername:null,isDraw:true,summary:{}},{winnerUsername:'Other',summary:' '}])
    await card('buildResultCard',{...result,...change})
  const hit = {round:3,action:'attack',hitChance:0.6,hitRollValue:0.2,attackerHitScore:20,defenderAvoidScore:10}
  const meters = {combatantAHpAfter:0,combatantBHpAfter:15.5,combatantAManaAfter:3,combatantBManaAfter:6,
    combatantAStaminaAfter:2,combatantBStaminaAfter:0}
  const summary = {...result,challengerMaxHp:70,targetMaxHp:45,challengerMaxMana:30,targetMaxMana:25,
    challengerMaxStamina:3,targetMaxStamina:10}
  const entries = [null,12,'some text',{}, {message:'test'}, {round:8,actionName:'Swing'}, {damageDealt:3},
    {...hit,damage:4},{...hit,hitRollValue:0.6,spellName:'Fire'}, {...hit,isCritical:true,damageDealt:2},
    {action:'spell',spellName:'Mist',effectsApplied:[null,{}, {stat:'speed'}]},
    {targetMagicDefence:0},{targetMagicDefence:1,targetDefence:2},{spellName:'Rain'},
    {action:'defend'},{action:'defend',actionId:'ward'},{action:'defend',actionId:'counter'},
    {action:'defend',actionId:'counter',actorName:'Red',forcedActionReason:'pinned'},
    {action:'potion',healAmount:7},{action:'cleanse'},{action:'heal'}, {action:'regen'},
    {action:'regen',damage:0},{action:'regen',round:3,effectsApplied:[{}]},
    ...['mana','hp','stamina'].map(healResourceType=>({action:'spell',actorName:'Blue',healAmount:3,healResourceType})),
    {combatantBHpAfter:0},meters]
  for (const entry of entries) {
    await card('actionIcon',entry)
    await card('isKnockout',entry)
  }
  for (const change of [{},{entries:[{action:'regen'}],page:2,hasMore:true},{entries:entries.slice(0,12),hasMore:true},
    {entries:entries.slice(12),page:2,pageSize:20},{entries:[meters],summary},{entries:['text']},
    {entries:[{combatantAHpAfter:2}],summary:{challengerMaxHp:0}}, {entries:[...Array(20).fill('a'.repeat(245)),meters],pageSize:21,summary},
    {entries:['first','second'],pageSize:1,page:2}]) await card('buildReplayCard',{...replay,...change})
}
