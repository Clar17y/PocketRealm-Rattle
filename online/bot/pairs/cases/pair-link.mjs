import { id } from '../../fixtures.mjs'
import { now } from '../../../reference/session.mjs'

export default async function({step,web,db}) {
  async function code(title,actor=20) {
    const {lanes} = await step(title,{command:'link',actor})
    return lanes.main.find(r=>r.service==='game').answer.body.code
  }
  const claim = (name,code,who='a',sync=false)=>web(name,who,'POST /discord/link',{code},sync ? {
    jobs:true,done:lab=>lab.step.lanes.links?.some(r=>r.path.endsWith('/synced'))
  } : {})
  const views = async label=>{
    for (const command of ['profile','skills','turns','rank'])
      await step(label+' '+command,{command,options:command==='rank'?{category:'level'}:{}})
  }
  await web('empty','a','GET /discord/link')
  const first = await code('issue')
  await claim('claim and sync roles',first,'a',true)
  await web('synced','a','GET /discord/link')
  await claim('spent',first,'b')
  await views('linked')
  await web('unlink','a','DELETE /discord/link')
  await views('unlinked')
  await step('report refused',{command:'report'})
  await step('preferences refused',{command:'notify'})
  await claim('link again and sync',await code('new code'),'a',true)
  await claim('account taken',await code('second person',21))
  await claim('user taken',await code('same person'),'b')
  const old = await code('last code',22)
  await step('past deadline',{act:()=>db.discordLinkCode.updateMany({
    where:{discordUserId:id(22)},data:{expiresAt:new Date(+now-1)}
  })})
  await claim('expired',old,'b')
}
