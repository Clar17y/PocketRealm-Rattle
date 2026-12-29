import {isDeepStrictEqual} from 'node:util'

export const error = (code='UNAVAILABLE',status=400)=>({status,body:{code,message:'Unavailable'}})
export const unlinked = error('DISCORD_LINK_REQUIRED')
export const down = error('SERVER_ERROR',503)
export const polls = {
  'links/unsynced':{links:[]},
  'support/tickets/unposted':{tickets:[]},
  'notifications/pending':{events:[]}
}

// Require an explicit answer for each foreground request and each job write.
export function game(lab,request) {
  const {method} = request
  const route = routeOf(request.path)
  const key = method+' '+route
  const pending = lab.answers.get(key)
  if (pending?.length) {
    const value = pending.shift()
    lab.log(request,laneOf(lab,route))
    return value?.status || value?.drop || value?.raw!==undefined || value?.delay ? value : {body:value}
  }
  if (method==='GET' && Object.hasOwn(polls,route)) {
    if (lab.initial.delete(route)) lab.log(request,job(route))
    else {
      if (lab.busy.has(route)) throw Error('Overlapping poll '+route)
      if (!isDeepStrictEqual(request.query,pollQuery(route,lab.env.DISCORD_GUILD_ID)) || 'body' in request)
        throw Error('Unexpected background read '+route)
      lab.step.idle.push(request)
      return {body:polls[route],idle:true}
    }
    return {body:polls[route]}
  }
  throw Error('Unexpected game request '+key)
}
const job = route => route.split('/')[0]
// Requests of the background jobs stand in a lane of their own.
export const laneOf = (lab,route) => lab.current.jobs ? job(route) : 'main'
export function routeOf(path) {
  const route = path.replace(/^\/api\/v1\/discord\//,'')
  if (route===path) throw Error('Unknown game path '+path)
  return route
}
export function pollQuery(route,guildId) {
  return {'links/unsynced':{guildId},'support/tickets/unposted':{},'notifications/pending':{limit:'50'}}[route]
}
