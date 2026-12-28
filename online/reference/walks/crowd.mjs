// Seven players and their accounts: letters, friends, chat, casino, tickets and rankings.
import { createHash } from 'node:crypto'
import { password } from '../session.mjs'
import { contractWeek, stateFixtures } from '../fixtures.mjs'
import { walk } from '../walk.mjs'

const actor = w => w.pick(Object.keys(w.users))
const reader = w => w.chance(.18) ? w.pick([null, 'expired']) : actor(w)
const owner = (w, id) => Object.keys(w.users).find(k => w.users[k].accountId === id)
const address = w => 'visitor' + ++w.serial + '@example.invalid'
const other = (w, who) => w.pick(Object.keys(w.users).filter(k => k !== who))

async function setup(w) {
  w.serial = w.between(100, 900)
  w.sessions = []
  w.tickets = []
  w.pins = new Set()
  w.tick = -1000
  w.passwords = {}
  w.state = stateFixtures(w.db)
  for (const [who, name] of [['e', 'Scout'], ['f', 'Traveller'], ['g', 'Miner']]) {
    const email = address(w)
    const username = name + w.serial
    const result = await w.call('register', null, 'POST /auth/register',
      { email, username, password }, { bind: who })
    w.users[who] = await w.db.player.findUniqueOrThrow({ where: { id: result.player.id } })
    if (who === 'f') w.sessions.push(result.refreshToken)
  }
  // Random IDs decide between equal levels on a board.
  await w.state.setLevel(w.users.f, 2)
  await w.state.setLevel(w.users.g, 3)
  await w.call('round', null, 'GET /casino/roulette/round')
  for (const [who, user] of Object.entries(w.users)) {
    w.passwords[who] = password
    if (who === 'a' || (who !== 'c' && w.chance(.6))) {
      await w.state.setZone(user, user.homeTownId)
    }
    if (who === 'b' || who === 'e') await w.state.setGold(user, w.pick([0, 24, 25, 50]))
  }
  for (const [from, to] of [['a', 'b'], ['e', 'c'], ['f', 'd']]) {
    await w.db.friendship.create({ data: {
      senderId: w.users[from].accountId, receiverId: w.users[to].accountId,
      ...(from === 'f' ? {} : { status: 'accepted', acceptedAt: w.now }),
    } })
  }
}

async function crownWinners(w) {
  const weekStart = contractWeek(w.now).weekStartedAt
  weekStart.setUTCDate(weekStart.getUTCDate() - 7)
  const data = []
  for (const category of ['character_xp', 'total_kills', 'casino_profit']) {
    const players = ['a', 'b', 'c', 'd']
    for (const rank of [1, 2, 3]) {
      const [who] = players.splice(w.below(players.length), 1)
      data.push({ playerId: w.users[who].id, category, rank, weekStart })
    }
  }
  await w.db.playerCrown.createMany({ data })
  // The public summary reads two independent snapshots. Refresh both before reading it.
  await w.call('levels', 'a', 'GET /leaderboard/character_level')
  await w.call('winners', 'b', 'GET /leaderboard/crowns?around_me=true&limit=2')
  await w.call('summary', null, 'GET /leaderboard/public-summary')
  w.crowns = true
  w.refreshed = true
}

async function account(w) {
  // Logout and password changes disconnect sockets. Keep the chat participants online.
  const who = w.pick(['b', 'f'])
  const { accountId, id, username } = w.users[who]
  const { email } = await w.db.account.findUniqueOrThrow({ where: { id: accountId } })
  const current = w.passwords[who]
  const next = current === password ? 'Travel-Again-732' : password
  const post = (action, body, key = null) => w.call(action, key, 'POST /auth/' + action, body)
  const action = w.pick(['register', 'login', 'login', 'refresh', 'refresh', 'logout', 'logout',
    'change-email', 'change-password', 'forgot-password', 'resend-verification', 'reset-password',
    'verify-email', 'switch-player', 'join-season'])
  switch (action) {
    case 'register':
      return post(action, { email: w.pick([email, address(w)]), username: w.pick([username, 'x']), password })
    case 'login': {
      const result = await post(action, { email: w.pick([email, email, email.toUpperCase(), '']), password: current })
      if (result.refreshToken) w.sessions.push(result.refreshToken)
      return
    }
    case 'refresh':
    case 'logout': {
      const refreshToken = w.sessions.length ? w.sessions.splice(w.below(w.sessions.length), 1)[0] : undefined
      const result = await post(action, refreshToken ? { refreshToken } : {})
      if (result?.refreshToken) w.sessions.push(result.refreshToken)
      return
    }
    case 'change-email':
      return post(action, { email: w.pick([address(w), email, w.users.a.email, 'incomplete']), password: current }, who)
    case 'forgot-password':
      return post(action, { email: w.pick([email, address(w), '']) })
    case 'resend-verification':
      return post(action, {}, who)
    case 'switch-player':
      return post(action, { playerId: w.pick([id, id, w.missing, '']) }, who)
    case 'join-season':
      return post(action, { username: w.pick([username, 'Snow' + ++w.serial, '']) }, who)
    case 'change-password': {
      const result = await post(action, { currentPassword: current, newPassword: w.pick([next, next, 'short']) }, who)
      if (!result.error) w.passwords[who] = next
      return
    }
    default: {
      const reset = action === 'reset-password'
      const links = w.db[reset ? 'passwordResetToken' : 'emailVerificationToken']
      const token = 'letter-' + ++w.serial
      await links.deleteMany({ where: { accountId } })
      await links.create({ data: {
        accountId, tokenHash: createHash('sha256').update(token).digest('hex'),
        expiresAt: new Date(w.now.getTime() + w.pick([-1, 1, 60000])),
      } })
      const result = await post(action, reset ? { token, password: next } : { token })
      if (reset && !result.error) w.passwords[who] = next
    }
  }
}

async function preferences(w) {
  const who = actor(w)
  const { currentZoneId, homeTownId, tutorialStep } =
    await w.db.player.findUniqueOrThrow({ where: { id: w.users[who].id } })
  if (w.chance(.35)) return w.call('tutorial', who, 'PATCH /player/tutorial', {
    step: w.pick([-1, tutorialStep + 1, 1, 2, 10, .5]),
  })
  await w.call('settings', who, 'PATCH /player/settings', w.pick([
    { homeTownId: w.pick([currentZoneId, homeTownId, w.missing]) },
    { combatLogSpeedMs: w.pick([0, 150, 300]), autoSkipKnownCombat: w.chance(.5) },
    { notifyTurnBankFull: w.chance(.5), lowHpWarning: false, showNpcDialogue: w.chance(.5) },
    { quickRestHealPercent: w.pick([25, 30, 75]), defaultExploreTurns: w.pick([10, 55, 200]) },
    { confirmRarity: w.pick(['common', 'rare', 'epic', '']), showBestiaryLore: false },
  ]))
}

async function friendship(w) {
  const who = actor(w)
  const target = w.users[other(w, who)]
  const action = w.pick(['request', 'request', 'request', 'search', 'accept', 'decline', 'block',
    'unblock', 'remove', 'profile', 'spar'])
  if (action === 'search') return w.call(action, who, 'POST /friends/request/search',
    { username: w.pick([target.username, target.username.toLowerCase(), target.username.slice(0, 3), '']) })
  if (action === 'block' || action === 'request') {
    const targetId = w.chance(.8) ? target.id : w.pick([w.users[who].id, w.missing, ''])
    const result = await w.call(action, who, 'POST /friends/' + action, { targetId })
    if (!result.friendshipId || !w.chance(.6)) return
    return w.call('answer', owner(w, target.accountId),
      'POST /friends/requests/' + result.friendshipId + '/' + w.pick(['accept', 'accept', 'decline']))
  }
  if (action === 'unblock') {
    const row = w.pick(await w.db.playerBlock.findMany({ orderBy: { createdAt: 'asc' } }))
    return w.call(action, row && w.chance(.75) ? owner(w, row.blockerId) : who,
      'DELETE /friends/block/' + (row?.id ?? w.missing))
  }
  const pending = action === 'accept' || action === 'decline'
  const row = w.pick(await w.db.friendship.findMany({
    where: { status: pending ? 'pending' : 'accepted' }, orderBy: { createdAt: 'asc' },
  }))
  const member = row && w.chance(.75) ? owner(w, pending ? row.receiverId : w.pick([row.senderId, row.receiverId])) : who
  const id = row?.id ?? w.missing
  if (pending) return w.call(action, member, 'POST /friends/requests/' + id + '/' + action)
  if (action === 'remove') return w.call(action, member, 'DELETE /friends/' + id)
  if (action === 'spar') return w.call(action, w.chance(.2) ? null : member, 'POST /friends/' + id + '/spar')
  return w.call(action, member, 'GET /friends/' + id + '/profile')
}

async function letters(w) {
  if (w.chance(.5)) {
    const pair = w.pick(await w.db.friendship.findMany({ where: { status: 'accepted' }, orderBy: { createdAt: 'asc' } }))
    let from = actor(w), to = actor(w)
    if (pair && w.chance(.8)) {
      from = owner(w, pair.senderId)
      to = owner(w, pair.receiverId)
      if (w.chance(.5)) [from, to] = [to, from]
    }
    if (w.chance(.3)) await w.state.setGold(w.users[from], w.pick([24, 25, 50]))
    return w.call('letter', from, 'POST /friends/mail', {
      recipientId: w.users[to].id, subject: w.pick(['  News  ', 'Trade', 'Hello', ' ']),
      body: w.pick(['Meet at the gate.', 'At noon?', 'x'.repeat(w.pick([1000, 1001]))]),
    })
  }
  const mail = w.pick(await w.db.friendMail.findMany({ orderBy: { createdAt: 'asc' } }))
  const who = mail && w.chance(.8) ? owner(w, w.pick([mail.senderId, mail.recipientId])) : actor(w)
  const method = w.pick(['GET', 'DELETE'])
  await w.call('mail', who, method + ' /friends/mail/' + (mail?.id ?? w.missing))
}

async function chat(w) {
  // New players only, because the limit of one line in a second outlasts a suite.
  const who = w.pick(['e', 'g'])
  const { currentZoneId } = await w.db.player.findUniqueOrThrow({ where: { id: w.users[who].id } })
  const zoneId = w.chance(.75) ? currentZoneId : w.missing
  const channelType = w.pick(['world', 'world', 'zone', 'casino', 'guild'])
  const channelId = channelType === 'zone' ? 'zone:' + zoneId
    : channelType === 'guild' ? 'guild:' + w.missing : channelType
  const message = w.pick(['  Meet here  ', 'Ready?', '  ', 'x'.repeat(w.pick([500, 1001]))])
  const event = w.pick(['history', 'history', 'history', 'send', 'send', 'send', 'pin', 'unpin',
    'join-casino', 'leave-casino', 'switch-zone', 'refresh-rooms', 'npc', 'npc'])
  switch (event) {
    case 'history': {
      // Equal times leave the order open. The new ones stay close enough together for the limit.
      const lines = await w.db.chatMessage.findMany({
        where: { channelId, createdAt: w.now }, orderBy: [{ username: 'asc' }, { message: 'asc' }],
      })
      if (lines.length > 1) {
        for (const { id } of lines) {
          await w.db.chatMessage.update({ where: { id }, data: { createdAt: new Date(w.now.getTime() + ++w.tick) } })
        }
      }
      return w.call(event, who, 'GET /chat/history?channelType=' + channelType + '&channelId=' + channelId +
        w.pick(['', '&messageType=activity', '&messageType=player', '&messageType=bad']))
    }
    case 'npc': {
      // Give announcements distinct times so the newest is independent of random IDs.
      const fresh = await w.db.chatActivity.findMany({
        where: { createdAt: w.now }, orderBy: [{ actorUsername: 'asc' }, { subjectName: 'asc' }],
      })
      for (const { id } of fresh) {
        await w.db.chatActivity.update({ where: { id }, data: { createdAt: new Date(w.now.getTime() + ++w.tick) } })
      }
      return w.call(event, who, 'GET /chat/activity/npc-reaction?npcKey=' +
        w.pick(['millbrook-general-store', 'town-guard', 'millbrook-quest-board', 'unknown', '']))
    }
    case 'pin':
    case 'unpin': {
      const sender = w.chance(.65) ? 'd' : who
      if (sender === 'd') {
        if (event === 'pin') w.pins.add(channelId)
        else w.pins.delete(channelId)
      }
      return w.emit(event, sender, 'chat:' + event, { channelId, message })
    }
    case 'send': return w.emit(event, who, 'chat:send', { channelType, channelId, message })
    case 'switch-zone': return w.emit(event, who, 'chat:switch-zone', { zoneId })
    case 'join-casino':
    case 'leave-casino':
      await w.emit(event, who, 'chat:' + event)
      if (w.chance(.5)) return w.emit('table', who, 'chat:send',
        { channelType: 'casino', channelId: 'casino', message: 'Place a bet?' })
      return
    default: return w.emit(event, who, 'chat:' + event)
  }
}

async function casino(w) {
  const who = w.chance(.5) ? 'a' : actor(w)
  if (w.chance(.32)) return w.call('exchange', who, 'POST /casino/exchange',
    { turns: w.pick([1, 10, 100, 450, 99999, 0, -1, 1.5]) })
  const [betType, betValue] = w.pick([
    ['red', 'red'], ['black', 'black'], ['straight', String(w.between(0, 37))], ['split', '1,2'],
    ['split', '3,4'], ['dozen', '13-24'], ['column', 'col3'], ['corner', '5,4,2,1'], ['even', 'even'], ['odd', 'odd'],
  ])
  await w.call('bet', who, 'POST /casino/roulette/bet', {
    betType, betValue, amount: w.pick([1, 10, 10, 25, 100, 1000, 1001, 0, .5]),
  })
  if (!w.chance(.12)) return
  const row = await w.db.rouletteRound.findFirst({ where: { resolvedAt: null } })
  if (!row) return
  const startedAt = w.now.getTime() - w.pick([49999, 50000, 60000])
  await w.db.rouletteRound.update({ where: { id: row.id }, data: { startedAt: new Date(startedAt) } })
  w.cache('roulette:current_round', { roundId: row.id, startedAt })
  await w.call('advance', who, 'GET /casino/roulette/round')
}

async function support(w) {
  const who = actor(w)
  const staff = w.chance(.75) ? 'd' : 'a'
  switch (w.pick(['create', 'create', 'update', 'update', 'list', 'list'])) {
    case 'create': {
      const result = await w.call('ticket', who, 'POST /support/tickets', {
        title: w.pick(['Missing gold', ' Map will not open ', 'x']),
        description: 'I returned to town and the map was blank.',
        privacy: w.pick(['private', 'public_candidate', 'not_sure']),
        category: w.pick(['bug', 'account', 'suggestion']), area: w.pick(['auth', 'mobile', 'combat']),
      })
      if (result.ticket) w.tickets.push(result.ticket.publicId)
      return
    }
    case 'update': {
      const id = w.pick(w.tickets) ?? 'SUP-00000000'
      return w.call('update', staff, 'PATCH /support/tickets/' + id,
        { status: w.pick(['accepted', 'rejected', 'needs_info', 'missing']), note: 'Checked in town.' })
    }
    default:
      return w.call('tickets', staff, w.pick(['GET /support/tickets', 'GET /support/tickets/export']) +
        w.pick(['', '?limit=0', '?status=needs_info,accepted&limit=2', '?status=rejected']))
  }
}

function notices(w) {
  const who = actor(w)
  const endpoint = w.chance(.8) ? 'https://example.invalid/push/' + w.below(4) : 'relative'
  if (w.chance(.4)) return w.call('unsubscribe', who, 'DELETE /notifications/unsubscribe', { endpoint })
  return w.call('subscribe', who, 'POST /notifications/subscribe', {
    endpoint, keys: { p256dh: 'public', auth: 'sample-' + w.below(10) },
  })
}

function read(w) {
  const route = w.pick(['player', 'player', 'auth/characters', 'auth/season-archives', 'friends', 'friends/block',
    'friends/requests/incoming', 'friends/requests/outgoing', 'friends/mail/inbox', 'friends/mail/sent',
    'friends/mail/unread-count', 'notifications/status', 'casino/roulette/round', 'casino/roulette/history',
    'casino/roulette/stats', 'discord/link'])
  const page = /inbox|sent/.test(route) ? '?page=' + w.pick([1, 1, 2, 0, 1.5]) : ''
  return w.call(route.split('/').at(-1), reader(w), 'GET /' + route + page)
}

function ranking(w) {
  // The summary stays empty until somebody asks for a ranking.
  const summary = w.refreshed ? 'categories' : 'public-summary'
  const category = w.crowns
    ? w.pick(['public-summary', 'crowns', 'crowns', 'character_xp'])
    : w.pick(['categories', summary, 'crowns', 'character_level', 'missing', w.refreshed ? 'character_level' : summary])
  if (category === 'character_level') w.refreshed = true
  const query = w.pick(['', '?period=weekly', '?seasonId=permanent', '?around_me=true&limit=2', '?limit=0'])
  return w.call('rank', reader(w), 'GET /leaderboard/' + category + query)
}

const moves = [
  [36, account], [14, preferences], [51, friendship], [20, letters], [39, chat], [30, casino],
  [25, support], [13, notices], [58, read], [17, ranking],
  // Valid codes come from a bot that is not here.
  [4, w => w.call('link', reader(w), 'POST /discord/link', { code: w.pick(['short', '']) })],
]

export const crowd = (seed, { crowns = false } = {}) => async tools => {
  let world
  await walk({ seed, steps: 300, moves, setup: async w => {
    world = w
    await setup(w)
    if (crowns) await crownWinners(w)
  } })(tools)
  // One process replays all suites, and pins outlast them.
  for (const channelId of world.pins) await world.emit('clear', 'd', 'chat:unpin', { channelId })
}
