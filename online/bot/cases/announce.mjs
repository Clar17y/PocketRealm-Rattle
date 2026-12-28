import {id} from '../fixtures.mjs'
import {channel} from '../discord.mjs'
const post = {command:'announcement',staff:true}
const form = {modal:'announcement:1',staff:true,fields:{message:'# News\n- Go @everyone'}}
export default [
  {...post,name:'outside',dm:true},
  {...post,name:'denied',staff:false},
  {...post,name:'editor'},
  {...post,name:'editor ping',options:{message:'  ',everyone:true}},
  {...form,name:'lost role',staff:false},
  {...form,name:'outside submit',dm:true},
  {...form,name:'empty submit',fields:{message:' '}},
  {...form,name:'obsolete',modal:'announcement:2'},
  {...form,name:'post ping'},
  {...form,name:'post quiet',modal:'announcement:0'},
  {...post,name:'direct',options:{message:' News '}},
  {...post,name:'too long',options:{message:'x'.repeat(3900)}},
  {...form,name:'send failed',faults:[[/^POST channels/,403]]},
  {...form,name:'channel missing',act:lab=>lab.event('CHANNEL_DELETE',channel(4)),faults:[[/^GET channels/,404]]},
  {...form,name:'wrong type',act:lab=>{
    lab.channels.set(id(4),channel(4,4))
    lab.event('CHANNEL_CREATE',channel(4,4))
  }}
]
