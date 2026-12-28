import {id,notices} from '../fixtures.mjs'
export default async function(call) {
  await call('commands/definitions','buildCommandDefinitions')
  const ranks = (await call('rankCategories','RANK_CATEGORY_OPTIONS')).value
  await call('rankCategories','INVALID_RANK_CATEGORY_COPY')
  for (const input of ['', '??', ' PVP--raTING!! ', 'sKiLL','armour','unknown', ...ranks.flatMap(r=>[r.value,r.name,...r.aliases??[]])]) {
    for (const name of ['resolveRankCategory','getRankCategoryAutocompleteChoices']) await call('rankCategories',name,input)
  }
  const button = (fn,...args)=>call('discord/components',fn,...args)
  for (const [kind,invalid,examples] of [
    ['Duel',['duel::d','duel:accept:','duel:accept:d','duel:decline:d:','duel:other:d','duel:builds:d:x',
      ...['','0','01','-1','2.3','a','999999999999999999999'].map(x=>'duel:replay:d:'+x)],
      [['duelAcceptButtonId','d',id(20)],['duelDeclineButtonId','d',id(20)],['duelReplayButtonId','d',3],
        ['duelBuildsButtonId','d'],['duelRematchButtonId','d']]],
    ['Support',['support:x','support::y','support:a:','support:a:b:c','support:unknown:y'],[['supportButtonId','accepted','SUP-1']]],
    ['Notify',['notify:toggle:other:0','notify:a:pvp_attack:1','notify:toggle:pvp_attack:2','bad:toggle:pvp_attack:0'],
      Object.keys(notices).flatMap(type=>[true,false].map(v=>['notifyToggleButtonId',type,v]))]
  ]) {
    for (const args of examples) invalid.push((await button(...args)).value)
    for (const input of ['', 'bad:a:b',...invalid]) await button('parse'+kind+'ButtonId',input)
  }
  for (const input of ['report:','report:'+id(20),'announcement:0','announcement:1','announcement:2','announcement:1:x','bad']) {
    await call('interactions/announcementCommand','isAnnouncementModalCustomId',input)
    await call('interactions/reportCommand','isReportModalCustomId',input)
  }
}
