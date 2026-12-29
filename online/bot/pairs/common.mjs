import { id } from '../fixtures.mjs'
import { now } from '../../reference/session.mjs'

export function linked(db,player,n=20) {
  return db.discordAccountLink.create({data:{
    accountId:player.accountId,discordGuildId:id(2),discordUserId:id(n),roleSyncedAt:now
  }})
}

// A step of the jobs is over as soon as this lane has a request with this end.
export const seen = (lane,end) => ({jobs:true,done:lab=>lab.step.lanes[lane]?.some(r=>r.path.endsWith(end))})
export const registered = seen('support','/triage-message')

export const ticket = {
  title:'Map issue',description:'The cave has disappeared from the map.',privacy:'public_candidate',
  area:'other',category:'bug'
}
