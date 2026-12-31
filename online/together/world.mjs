// What the scenarios share: both sites, players with a session on each of them, live connections, the tables and Redis.
import { createInterface } from 'node:readline'
import { setTimeout as wait } from 'node:timers/promises'
import { PrismaClient } from '@prisma/client'
import { Redis } from 'ioredis'
import { io } from 'socket.io-client'

export { wait }
export const SITES = { a: 'http://127.0.0.1:4000', b: 'http://127.0.0.1:4001' }
/** `original` or `rattle` for each site. */
export const KINDS = Object.fromEntries((process.env.KINDS ?? '').split(' ').map((kind, i) => [Object.keys(SITES)[i], kind]))
export const PASSWORD = 'Sample-Only-4567'
export const redis = new Redis(process.env.REDIS_URL)
export const tally = { scenario: '', bad: 0, checks: 0 }
const db = new PrismaClient()
const plain = (key, value) => typeof value === 'bigint' ? Number(value) : value

export function check(name, good, seen) {
  tally.checks++
  if (!good) tally.bad++
  console.log(JSON.stringify({ scenario: tally.scenario, check: name, good: Boolean(good), seen }, plain))
}
export const sql = async (text, ...values) => JSON.parse(JSON.stringify(await db.$queryRawUnsafe(text, ...values), plain))
export const one = async (text, ...values) => (await sql(text, ...values))[0]
export const both = work => Promise.all(Object.keys(SITES).map(work))
/** What `work` gives while somebody has begun a change of the database and has not finished it. */
export const during = (change, work) => db.$transaction(async open => {
  await open.$executeRawUnsafe(change)
  return work()
}, { timeout: 20000 })
/** What `what` gives as soon as it is enough, or nothing after so many seconds. */
export async function until(what, seconds = 10, enough = Boolean) {
  for (const last = Date.now() + seconds * 1000; ; await wait(100)) {
    const found = await what()
    if (enough(found)) return found
    if (Date.now() > last) return undefined
  }
}

/** Asks lab.py to pause, unpause, kill, start or restart `redis`, `a` or `b`, for example `order('b kill')`. */
let answers
export async function order(text) {
  answers ??= createInterface({ input: process.stdin })[Symbol.asyncIterator]()
  console.log('@' + text)
  const { value } = await answers.next()
  if (value !== 'done') throw Error(`${text}: ${value}`)
}

// Every request comes from its own address, so the limit for one address never matters here.
let address = 0
export async function http(site, method, path, body, token) {
  const headers = { 'x-forwarded-for': `10.${++address >> 16 & 255}.${address >> 8 & 255}.${address & 255}` }
  if (token) headers.authorization = 'Bearer ' + token
  if (body !== undefined) headers['content-type'] = 'application/json'
  const reply = await fetch(SITES[site] + '/api/v1' + path, { method, headers, body: JSON.stringify(body), signal: AbortSignal.timeout(20000) })
  const text = await reply.text()
  let json
  try { json = JSON.parse(text) } catch { json = text }
  return { site, status: reply.status, json }
}

export const alive = site => fetch(SITES[site] + '/health/ready').then(r => r.ok, () => false)

export async function ready() {
  await both(async site => {
    const good = await until(() => alive(site), 60)
    if (!good) throw Error(`site ${site} never became ready`)
  })
}

export const place = async name => (await one('SELECT id FROM zones WHERE name=$1 AND season_id IS NULL', name)).id
export const gold = async people => (await one('SELECT sum(gold)::int gold FROM players WHERE id = ANY($1)', people.map(me => me.id))).gold
export const bag = list => JSON.stringify(list.map(entry => JSON.stringify(entry)).sort())
export const purses = async people => new Map((await sql('SELECT id, gold FROM players WHERE id = ANY($1)', people.map(me => me.id)))
  .map(row => [row.id, row.gold]))

// A named boss or the strongest at Forest Edge, made by an administrator.
export async function boss(host, name = null) {
  await sql("UPDATE world_events SET status='expired' WHERE status='active'")
  const mob = await one('SELECT id FROM mob_templates WHERE season_id IS NULL AND boss_base_hp IS NOT NULL AND ($1::text IS NULL OR name=$1) ORDER BY level DESC LIMIT 1', name)
  const made = await host.ask('a', 'POST', '/admin/boss/spawn', { mobTemplateId: mob.id, zoneId: await place('Forest Edge') })
  if (!made.json?.encounter?.id) throw Error(`no boss: ${made.status} ${JSON.stringify(made.json)}`)
  return made.json.encounter.id
}

// Two players look at the page on both sites again and again while a round comes due.
export async function watch(people, path) {
  for (let i = 0; i < 14; i++) {
    await both(site => Promise.all([0, 1].map(k => people[k].ask(site, 'GET', path))))
    await wait(60)
  }
}

/** After a change of the tables by hand, the servers have to read these players again. */
export const forget = (...ids) => redis.del(...ids.flatMap(id => ['player:zone:', 'equipment:stats:', 'guild:member:', 'guild:modifiers:'].map(key => key + id)))

// A grown player with a session on each site. `home` is the site where the account is made.
let serial = 0
export async function player(home, { name = 'Walker', level = 20, gold = 20000, turns = 10000, zone = 'Millbrook', role = 'player' } = {}) {
  const username = `${name}${++serial}`, email = username.toLowerCase() + '@example.invalid'
  const made = await http(home, 'POST', '/auth/register', { username, email, password: PASSWORD })
  if (made.status !== 201) throw Error(`register ${username}: ${made.status} ${JSON.stringify(made.json)}`)
  const { id } = made.json.player, town = await place('Millbrook')
  await sql(`UPDATE players SET character_level=$2, character_xp=100*$2*$2, gold=$3, tutorial_step=-1, current_zone_id=$4, home_town_id=$5
    WHERE id=$1`, id, level, gold, await place(zone), town)
  await sql('UPDATE turn_banks SET current_turns=$2, regen_progress=0, last_regen_at=now() WHERE player_id=$1', id, turns)
  await sql('UPDATE player_skills SET level=$2, xp=100*$2*$2 WHERE player_id=$1', id, level)
  const { account } = await one('SELECT account_id account FROM players WHERE id=$1', id)
  await sql('UPDATE accounts SET email_verified=true, role=$2 WHERE id=$1', account, role)
  await forget(id)
  const me = { id, username, email, account, home, away: home === 'a' ? 'b' : 'a', tokens: {}, socket: {}, heard: { a: [], b: [] } }
  await both(site => signIn(me, site))
  me.ask = (site, method, path, body) => http(site, method, path, body, me.tokens[site])
  return me
}

export async function signIn(me, site) {
  const reply = await http(site, 'POST', '/auth/login', { email: me.email, password: PASSWORD })
  if (reply.status !== 200) throw Error(`login ${me.username} at ${site}: ${reply.status} ${JSON.stringify(reply.json)}`)
  me.tokens[site] = reply.json.accessToken
}

export async function live(me, site) {
  const socket = io(SITES[site], { transports: ['websocket'], reconnection: false, forceNew: true, timeout: 8000, auth: { token: me.tokens[site] } })
  socket.onAny((event, body) => me.heard[site].push({ at: Date.now(), event, body }))
  socket.on('disconnect', body => me.heard[site].push({ at: Date.now(), event: 'disconnect', body }))
  await new Promise((resolve, reject) => { socket.once('connect', resolve); socket.once('connect_error', reject) })
  me.socket[site] = socket
}
/** A guild of these players that can pay for its raids. The first one founds and leads it. */
export async function guild(people) {
  const [leader, ...members] = people, tag = 'G' + leader.username.match(/\d+$/)[0]
  const { status, json } = await leader.ask('a', 'POST', '/guild', { name: 'Guild ' + tag, tag })
  if (status >= 300) throw Error(`guild: ${status} ${JSON.stringify(json)}`)
  const { id } = await one('SELECT guild_id id FROM guild_members WHERE player_id=$1', leader.id)
  await sql('UPDATE guilds SET level=10, xp=6400, treasury_turns=5000000 WHERE id=$1', id)
  for (const me of members) await sql("INSERT INTO guild_members (guild_id, player_id, role) VALUES ($1, $2, 'member')", id, me.id)
  await forget(...people.map(me => me.id))
  return id
}

// The shared numbers of realm/online/NUMBERS.md.
export const page = async site => (await http(site, 'GET', '/game-numbers')).json
export const tune = (key, value) => sql('UPDATE game_numbers SET value=$2 WHERE key=$1', key, value)
/** No action may begin with an older reading of them: ten seconds and a little for the way. */
export const OLDEST = 10_200
/** Makes a change and gives what both pages show as soon as nobody may use an older reading. */
export async function after(change) {
  await change()
  await wait(OLDEST)
  return both(page)
}

export const heard = (me, site, event) => me.heard[site].filter(h => h.event === event).map(h => h.body)
export const leave = me => Object.values(me.socket).forEach(socket => socket.disconnect())

export async function end() {
  process.stdin.destroy()
  await db.$disconnect()
  redis.disconnect()
  setTimeout(() => process.exit(), 200)
}
