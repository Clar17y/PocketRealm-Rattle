// Redis refuses a command. Only the original has it.
import {ack,events,noticesDue,registration,send,step,tickets,triage} from './jobs.mjs'
export default [
  step('dm claim failed',{[noticesDue]:events(4),[ack]:{}},{redis:{set:true}}),
  step('dm release failed',{[noticesDue]:events(5),[ack]:{}},{redis:{del:true},faults:[[send,403]]}),
  step('dm suppressed',{[noticesDue]:events(5)}),
  step('card claim failed',{[triage]:tickets('A'),[registration('A')]:{}},{redis:{set:true}}),
  step('card release failed',{[triage]:tickets('B'),[registration('B')]:{}},{redis:{del:true}}),
  step('card suppressed',{[triage]:tickets('B')})
]
