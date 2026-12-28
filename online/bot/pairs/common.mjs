import { id } from '../fixtures.mjs'
import { now } from '../../reference/session.mjs'

export function linked(db,player,n=20) {
  return db.discordAccountLink.create({data:{
    accountId:player.accountId,discordGuildId:id(2),discordUserId:id(n),roleSyncedAt:now
  }})
}

export const registered = {
  jobs:true,done:lab=>lab.step.lanes.support?.some(r=>r.path.endsWith('/triage-message'))
}

export const ticket = {
  title:'Map issue',description:'The cave has disappeared from the map.',privacy:'public_candidate',
  area:'other',category:'bug'
}
