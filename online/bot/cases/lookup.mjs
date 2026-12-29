import {item,mob,resource} from '../fixtures.mjs'
import {down} from '../game.mjs'
const steps = []
for (const [command,match] of Object.entries({item,mob,resource})) {
  for (const [name,response] of Object.entries({blank:null,found:{match,suggestions:[]},
    suggestions:{match:null,suggestions:['A','B_*']},none:{match:null,suggestions:[]},error:down})) {
    steps.push({name:command+' '+name,command,options:{query:response?'  x @#? à  ':' '},
      game:response?{['GET '+command+'s/lookup']:response}:{}})
  }
}
const results = ['https://[','https://elsewhere.invalid/wiki','/wikix','/wiki/a(b)?q=[:]#here','/wiki',
  '/wiki/1','/wiki/2','/wiki/3','/wiki/4'].map((url,i)=>({url,title:'Page ['+i+']',...(i===3?{section:'Part',snippet:'@here *'}:{})}))
for (const [name,value] of Object.entries({filtered:{results},empty:{results:[]},failure:down}))
  steps.push({name:'wiki '+name,command:'wiki',options:{query:'  @here *A*  '},game:{'GET wiki/search':value}})
export default steps
