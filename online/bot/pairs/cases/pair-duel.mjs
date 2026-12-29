import { id } from '../../fixtures.mjs'
import { interaction } from '../../discord.mjs'
import { now } from '../../../reference/session.mjs'
import { linked } from '../common.mjs'
import { callbackPath, contest, presses } from '../presses.mjs'

export default async function({step,web,db,users,lab}) {
  await step('linked opponents',{act:async()=>{
    await linked(db,users.a)
    await linked(db,users.b,21)
  }})
  const challenge = {command:'duel',channel:7,options:{opponent:21}}
  async function start(name) {
    const {lanes} = await step(name,challenge)
    const duel = lanes.main.find(r=>r.path.endsWith('/duels')).answer.body.duel
    const messageId = lanes.main.find(r=>r.path.endsWith('/message')).body.messageId
    const press = (action,target=id(21))=>({channel:7,actor:21,message:lab.messages.get(messageId),
      button:'duel:'+action+':'+duel.id+':'+target})
    return {key:duel.id,accept:press('accept'),decline:press('decline'),page:n=>press('replay',n)}
  }
  async function fight(name) {
    const duel = await start(name)
    await step(name+' accept',duel.accept)
    for (let n=1;n<=100;n++) {
      const {lanes} = await step(name+' page '+n,duel.page(n))
      const {answer,query} = lanes.main.find(r=>r.path.endsWith('/replay'))
      if (!answer.body.replay) throw Error('Replay '+answer.status+' '+JSON.stringify(query)+' '+answer.body.error?.code)
      if (!answer.body.replay.hasMore) return
    }
    throw Error('Replay exceeded page limit')
  }
  const first = await start('invitation')
  await step('wrong actor',{...first.accept,actor:20})
  await step('decline',first.decline)
  await fight('equal')
  const old = await start('deadline')
  await step('expire',{act:()=>db.discordDuel.update({where:{id:old.key},data:{expiresAt:now}})})
  await step('too late',old.accept)
  const twice = await start('contested')
  // Both presses send the same body. Start the second when the first reaches
  // the relay, before it has an answer, so request IDs identify the callers.
  const tokens = [1017,9000]
  const requests = []
  const resolve = contest(()=>interaction(lab,twice.accept,tokens[1]))
  const race = await step('two presses',{
    act(){ interaction(lab,twice.accept,tokens[0]) },
    onRequest(r,requestId,forward) {
      const n = tokens[requests.length]
      if (!n || !lab.step.lanes.main?.some(event=>event.path===callbackPath(n))) throw Error('Missing duel callback')
      r.requestId = requestId
      requests.push(requestId)
      if (!r.path.endsWith('/resolve') || r.method!=='POST') throw Error('Expected duel resolve')
      return resolve(forward)
    },
    done:lab=>lab.step.lanes.main?.filter(r=>r.path.endsWith('/resolve')).length===2
  })
  race.lanes = presses(race.lanes,tokens,requests)
  await step('weaken target',{act:()=>db.playerSkill.updateMany({
    where:{playerId:users.b.id},data:{level:1,xp:0n}
  })})
  await fight('unequal')
  const stale = await start('before unlink')
  await web('unlink target','b','DELETE /discord/link')
  await step('accept after unlink',stale.accept)
  await step('new invitation after unlink',challenge)
}
