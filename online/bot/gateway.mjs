import {createHash} from 'node:crypto'
import {createDeflate,constants} from 'node:zlib'
import {id} from './fixtures.mjs'

export const address = 'wss://gateway.discord.gg'

// The client sends small masked frames. Accept split and coalesced TCP writes.
function frame(socket,op,data) {
  const header = Buffer.alloc(data.length<126 ? 2 : 4)
  header[0] = 128 | op
  if (header.length===2) header[1] = data.length
  else {
    header[1] = 126
    header.writeUInt16BE(data.length,2)
  }
  socket.write(Buffer.concat([header,data]))
}

export function upgrade(lab,req,socket) {
  const url = new URL(req.url,address)
  if (req.headers.host!=='gateway.discord.gg' || url.pathname!=='/') throw Error('Unknown gateway')
  if (url.searchParams.get('v')!=='10' || url.searchParams.get('encoding')!=='json')
    throw Error('Discord gateway requires v=10 and encoding=json')
  const key = createHash('sha1').update(req.headers['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64')
  socket.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '+key+'\r\n\r\n')
  socket.setNoDelay(true)
  const compressed = url.searchParams.get('compress')==='zlib-stream'
  const stream = compressed ? createDeflate() : null
  let chunks = []
  stream?.on('data',part=>chunks.push(part))
  function send(payload) {
    const data = Buffer.from(JSON.stringify(payload))
    if (!stream) return frame(socket,1,data)
    stream.write(data)
    stream.flush(constants.Z_SYNC_FLUSH,()=>{
      frame(socket,2,Buffer.concat(chunks))
      chunks = []
    })
  }
  lab.send = send
  lab.close = code=>{
    const data = Buffer.alloc(2)
    data.writeUInt16BE(code)
    frame(socket,8,data)
  }
  lab.event = (t,d)=>send({op:0,t,d,s:++lab.seq})
  // The number of the last event that this client must know: all that was sent before the last acknowledgement.
  // Before the sign-in there is nothing to compare.
  let told
  function packet(op,bytes) {
    if (op===9) return frame(socket,10,bytes)
    if (op===8) {
      lab.log({service:'gateway',close:bytes.length?bytes.readUInt16BE():null})
      frame(socket,8,bytes)
      return socket.end()
    }
    if (op!==1 && op!==2) throw Error('Unexpected gateway frame '+op)
    const {op:code,d} = JSON.parse(bytes)
    if (code===1) {
      if (told!==undefined && (d===null ? told>0 : !Number.isInteger(d) || d<told || d>lab.seq))
        throw Error('Heartbeat with a wrong sequence')
      if (lab.noAck) { lab.missed = true; return }
      send({op:11,d:null})
      if (told!==undefined) told = lab.seq
      return
    }
    if (![2,6].includes(code)) throw Error('Unexpected gateway opcode '+code)
    if (d.token!==lab.env.DISCORD_BOT_TOKEN) throw Error('Incorrect bot identity')
    if (code===6 && (!Number.isSafeInteger(d.seq) || d.seq!==lab.seq)) throw Error('Wrong Resume sequence')
    const {token,properties,...fields} = d
    lab.log({service:'gateway',op:code,...fields})
    lab.noAck = false
    told = code===6 ? d.seq : 0
    if (code===6) lab.event('RESUMED',{})
    else {
      lab.seq = 0
      lab.event('READY',{v:10,user:lab.bot,application:{id:id(1),flags:0},
        session_id:'local-session',resume_gateway_url:address,guilds:[{id:id(2),unavailable:true}]})
      lab.event('GUILD_CREATE',lab.guild())
    }
    lab.sessions++
  }
  let buffer = Buffer.alloc(0)
  socket.on('data',chunk=>{
    buffer = Buffer.concat([buffer,chunk])
    try {
      while (buffer.length>=2) {
        const size = buffer[1]&127
        if (!(buffer[1]&128) || size===127 || !(buffer[0]&128)) throw Error('Unsupported client frame')
        const offset = size===126 ? 4 : 2
        if (buffer.length<offset+4) return
        const n = size===126 ? buffer.readUInt16BE(2) : size
        if (buffer.length<offset+4+n) return
        const data = buffer.subarray(offset+4,offset+4+n)
        for (let i=0;i<n;i++) data[i] ^= buffer[offset+(i%4)]
        packet(buffer[0]&15,data)
        buffer = buffer.subarray(offset+4+n)
      }
    } catch (e) { lab.error = e; socket.destroy() }
  })
  send({op:10,d:{heartbeat_interval:lab.heartbeat??30000}})
}
