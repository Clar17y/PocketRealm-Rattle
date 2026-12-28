import {createServer} from 'node:net'
import {performance} from 'node:perf_hooks'

// Commands in this lab have ASCII keys and values.
export function redis(lab) {
  const entries = new Map()
  function dispatch(args) {
    const [cmd,key,value,ex,seconds,nx] = args
    lab.step.redis.push(args)
    if (lab.current.redis?.[cmd]) return '-ERR unavailable'
    if (cmd==='client' && key.toLowerCase()==='setinfo') return '+OK'
    if (cmd==='info') {
      const data = 'redis_version:7.2.0\r\nloading:0\r\n'
      return '$'+data.length+'\r\n'+data
    }
    if (cmd==='del') return entries.delete(key)?':1':':0'
    if (cmd==='set' && ex==='EX' && nx==='NX' && value==='1' && Number(seconds)>0) {
      const now = performance.now()
      if (entries.get(key)>now) return '$-1'
      entries.set(key,now+Number(seconds)*1000/60)
      return '+OK'
    }
    throw Error('Unexpected Redis command '+cmd+' '+key)
  }
  return createServer(socket=>{
    lab.track(socket)
    let buffer = ''
    socket.on('data',chunk=>{
      buffer += chunk
      try {
        while(buffer.length) {
          const lines = buffer.split('\r\n')
          if (lines.length<2) return
          if (!/^\*\d+$/.test(lines[0])) throw Error('Expected Redis array')
          const n = Number(lines[0].slice(1))
          if (lines.length<2*n+2) return
          const args = Array.from({length:n},(_,i)=>lines[2*i+2])
          args[0] = args[0].toLowerCase()
          buffer = lines.slice(2*n+1).join('\r\n')
          socket.write(dispatch(args)+'\r\n')
          lab.touch()
        }
      } catch (error) { lab.error = error; socket.destroy() }
    })
  })
}
