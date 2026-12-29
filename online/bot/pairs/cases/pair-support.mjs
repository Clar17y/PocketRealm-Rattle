import { id } from '../../fixtures.mjs'
import { linked, registered, ticket } from '../common.mjs'

export default async function({step,web,db,users,lab}) {
  await step('linked reporter',{act:()=>linked(db,users.a)})
  await step('form',{command:'report'})
  const form = await step('private report',{modal:'report:'+id(20),...registered,
    fields:{title:'Missing reward',description:'No reward after winning the battle.',
      steps:'Fight in the arena',area:'combat',privacy:'private'}})
  async function triage(record,label,statuses) {
    const posted = record.lanes.support.find(r=>r.path.endsWith('/triage-message'))
    const key = posted.path.split('/').at(-2)
    const press = (action,staff=true)=>step(label+' '+(staff?action:'denied'),{
      button:'support:'+action+':'+key,channel:5,actor:21,staff,
      message:lab.messages.get(posted.body.triageMessageId)
    })
    await press('ask_reporter',false)
    await press('ask_reporter')
    for (const status of statuses) await press(status)
    await press('archive_thread')
  }
  await triage(form,'private',['needs_info','accepted','security','rejected','closed'])
  const site = await web('public ticket','a','POST /support/tickets',ticket,registered)
  await triage(site,'public',['accepted','closed'])
}
