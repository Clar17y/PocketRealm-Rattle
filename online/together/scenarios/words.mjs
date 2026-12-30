// Chat, notices, online numbers and sign-outs with people on both sites.
import { PASSWORD, both, check, forget, heard, http, leave, live, one, place, player, signIn, sql, until, wait } from '../world.mjs'

const said = (me, site) => heard(me, site, 'chat:message').map(m => m.message)
const online = (me, site, zone) => { const last = heard(me, site, 'chat:presence').at(-1); return zone ? last?.zoneOnline?.[zone] : last?.worldOnline }

export default async function () {
  const town = await place('Millbrook')
  const anna = await player('a', { name: 'Anna', turns: 60000 }), bert = await player('b', { name: 'Bert' }), cleo = await player('a', { name: 'Cleo', turns: 12000 })
  await live(anna, 'a')
  await live(bert, 'b')
  await wait(1500)
  const say = (me, site, channelType, channelId, message) => me.socket[site].emit('chat:send', { channelType, channelId, message })

  say(anna, 'a', 'world', 'world', 'world from a')
  await wait(700)
  say(bert, 'b', 'world', 'world', 'world from b')
  await wait(700)
  const world = [said(anna, 'a'), said(bert, 'b')]
  check('both sites hear the world once and in order', world.every(list => list.join() === 'world from a,world from b'), world)
  say(anna, 'a', 'zone', 'zone:' + town, 'town from a') // A place has its own waiting time of a second.
  await wait(700)
  say(bert, 'b', 'zone', 'zone:' + town, 'town from b')
  await wait(700)
  const zone = [said(anna, 'a').slice(2), said(bert, 'b').slice(2)]
  check('both sites hear the same place', zone.every(list => list.join() === 'town from a,town from b'), zone)

  await live(cleo, 'b')
  await wait(1500)
  const numbers = [online(anna, 'a'), online(bert, 'b'), online(cleo, 'b')]
  check('everybody sees all people of both sites online', numbers.every(n => n === 3), numbers)
  const inTown = [online(anna, 'a', town), online(bert, 'b', town)]
  check('and all people of a place', inTown.every(n => n === 3), inTown)

  // A guild that is founded on one site and joined on the other, while the live connection stands on the first.
  const guild = await anna.ask('a', 'POST', '/guild', { name: 'Two Sites ' + anna.username.slice(4), tag: 'TS' + anna.username.slice(4) })
  const guildId = (await one('SELECT guild_id id FROM guild_members WHERE player_id=$1', anna.id))?.id
  check('a guild is founded', guild.status === 201 && guildId, [guild.status, guild.json?.error])
  await sql("INSERT INTO guild_members (guild_id, player_id, role) VALUES ($1, $2, 'member'), ($1, $3, 'member')", guildId, bert.id, cleo.id)
  await forget(bert.id, cleo.id)
  const members = [[anna, 'a'], [cleo, 'b'], [bert, 'b']]
  for (const [me, site] of members) me.socket[site].emit('chat:refresh-rooms')
  await wait(900)
  say(anna, 'a', 'guild', 'guild:' + guildId, 'guild from a')
  await wait(1200)
  const left = await bert.ask('a', 'POST', `/guild/${guildId}/leave`, {})
  say(anna, 'a', 'guild', 'guild:' + guildId, 'secret from a')
  await wait(900)
  const expected = ['guild from a', 'secret from a']
  const lines = members.map(([me, site]) => heard(me, site, 'chat:message').filter(m => expected.includes(m.message)))
  const right = lines.every((list, i) => list.length === (members[i][0] === bert ? 1 : 2)
    && list.every((m, j) => m.channelType === 'guild' && m.channelId === 'guild:' + guildId && m.message === expected[j]))
  check('members on both sites hear both guild posts once in order, the one who leaves only the first',
    left.status === 200 && right, [left.status, lines.map(list => list.map(m => [m.channelType, m.channelId, m.message]))])

  // Whoever travels on one site hears the old place no longer on the other.
  const road = await place('Forest Edge')
  await sql('UPDATE players SET current_zone_id=$2 WHERE id=$1', bert.id, road)
  await forget(bert.id)
  say(anna, 'a', 'zone', 'zone:' + town, 'after the journey')
  await wait(900)
  check('nobody hears a place after leaving it', !said(bert, 'b').includes('after the journey') && said(cleo, 'b').includes('after the journey'), [said(bert, 'b').at(-1), said(cleo, 'b').at(-1)])

  // An achievement or a level goes to every open window of the player.
  await live(cleo, 'a')
  await sql("DELETE FROM player_achievements WHERE player_id=$1", cleo.id)
  const traded = await cleo.ask('a', 'POST', '/casino/exchange', { turns: 10000 })
  await until(() => heard(cleo, 'b', 'achievement_unlocked').length, 5)
  await wait(700) // A second copy may come a little later.
  const notices = ['a', 'b'].map(site => heard(cleo, site, 'achievement_unlocked').map(it => it.id).sort())
  const once = notices.every(ids => ids.length && new Set(ids).size === ids.length) && notices[0].join() === notices[1].join()
  check('a notice reaches the windows on both sites once', traded.status === 200 && once, [traded.status, traded.json?.error, notices])

  // A new password ends the sessions everywhere.
  const changed = await cleo.ask('a', 'POST', '/auth/change-password', { currentPassword: PASSWORD, newPassword: 'Sample-Only-7654' })
  await until(() => ['a', 'b'].every(site => heard(cleo, site, 'disconnect').length), 5)
  const ended = ['a', 'b'].map(site => [heard(cleo, site, 'session:revoked').map(e => e.reason), heard(cleo, site, 'disconnect').length])
  check('a new password closes the windows of both sites', changed.status === 200 && ended.every(([why, gone]) => why.join() === 'password_changed' && gone === 1), [changed.status, ended])
  await sql('UPDATE accounts SET password_hash=(SELECT password_hash FROM accounts WHERE id=$2) WHERE id=$1', cleo.account, anna.account)
  await signIn(cleo, 'b')

  // A sign-out ends all windows of one character. Dora and Elsa belong to the same account, and only Dora signs out.
  const dora = await player('a', { name: 'Dora' }), elsa = await player('a', { name: 'Elsa' })
  const session = await http('a', 'POST', '/auth/login', { email: dora.email, password: PASSWORD })
  await sql('UPDATE accounts SET active_player_id=NULL WHERE id=$1', elsa.account)
  await sql('UPDATE players SET account_id=$2 WHERE id=$1', elsa.id, dora.account)
  await sql('UPDATE accounts SET active_player_id=$2 WHERE id=$1', dora.account, elsa.id)
  elsa.email = dora.email
  await both(site => signIn(elsa, site))
  for (const me of [dora, elsa]) await both(site => live(me, site))
  await wait(500)
  const out = await http('a', 'POST', '/auth/logout', { refreshToken: session.json.refreshToken })
  await until(() => ['a', 'b'].every(site => heard(dora, site, 'disconnect').length), 5)
  await wait(500)
  const windows = me => ['a', 'b'].map(site => [heard(me, site, 'session:revoked').map(e => e.reason), heard(me, site, 'disconnect').length])
  const closed = windows(dora), open = windows(elsa)
  check('a sign-out closes the windows of both sites', out.status === 200 && closed.every(([why, gone]) => why.join() === 'logout' && gone === 1), [out.status, closed])
  check('and not those of another character of the same account', open.every(([why, gone]) => !why.length && !gone), open)

  // A note that an administrator pins on one site is there for everybody who comes to the other one later.
  const host = await player('a', { name: 'Host', role: 'admin' })
  await live(host, 'a')
  await wait(500)
  host.socket.a.emit('chat:pin', { channelId: 'world', message: 'pinned on a' })
  await wait(700)
  const now = heard(bert, 'b', 'chat:pinned').map(p => p.message)
  await live(cleo, 'b')
  await wait(700)
  const later = heard(cleo, 'b', 'chat:pinned').map(p => p.message)
  check('a pinned note reaches the other site at once', now.join() === 'pinned on a', now)
  check('and everybody who comes there later', later.at(-1) === 'pinned on a', later)
  const everybody = [anna, bert, cleo, dora, elsa, host]
  const errors = everybody.flatMap(me => ['a', 'b'].flatMap(site => heard(me, site, 'chat:error')))
  check('no message is refused', !errors.length, errors)
  everybody.forEach(leave)
}
