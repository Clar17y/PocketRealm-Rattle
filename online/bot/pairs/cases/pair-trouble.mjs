import { registered, seen, ticket } from '../common.mjs'

export default async function({step,web}) {
  for (const when of ['before','after']) {
    await step('disconnect '+when+' code',{command:'link',cut:{route:/^link-codes$/,when}})
  }
  const retry = await step('retry code',{command:'link'})
  const {code} = retry.lanes.main.find(r=>r.service==='game').answer.body
  // Stop at the receipt, while the two role writes are visible only to Discord.
  await web('stop before receipt','a','POST /discord/link',{code},{
    jobs:true,cut:{route:/^links\/.+\/synced$/,when:'before'},signal:'SIGKILL'
  })
  await web('no receipt','a','GET /discord/link',undefined,{stopped:true})
  await step('restart and repeat roles',{start:true,...seen('links','/synced')})
  await web('receipt saved','a','GET /discord/link')
  const send = (title,when)=>web(title,'a','POST /support/tickets',{...ticket,title},{
    ...registered,cut:{route:/\/triage-message$/,when}
  })
  // Finish the saved mapping first. A lost request leaves a pending ticket
  // that would otherwise be visible to every subsequent poll.
  await send('Lost confirmation','after')
  await step('poll after deletion',{pause:650})
  await send('Lost registration','before')
  await step('another poll',{jobs:true,done:lab=>registered.done(lab) ||
    lab.step.lanes.support?.filter(r=>r.path.endsWith('/tickets/unposted')).length>=2})
  await step('inspect triage',{command:'staff',sub:'cleanup-triage',staff:true,channel:5})
}
