// An unexpired, correctly signed session can outlive its player/account row.
export default async function ({ call, users, db, missing }) {
  for (const path of [
    '/game/bootstrap', '/player/attributes', '/player/skills', '/turns', '/hp',
    '/hp/rest/estimate?turns=100', '/resources', '/resources/estimate?type=stamina&turns=100',
    '/premium/status', '/vex/exchanges', '/expedition/shop', '/friends', '/friends/block', '/friends/mail/inbox',
    '/friends/mail/sent', '/friends/mail/unread-count', '/friends/requests/incoming',
    '/friends/requests/outgoing', '/guild', '/pvp/rating', '/training/cooldown',
  ]) await call('absent' + path.split('?')[0], 'gone', 'GET ' + path)
  for (const [route, body] of [
    ['PATCH /player/tutorial', { step: 1 }],
    ['POST /player/attributes', { attribute: 'strength', points: 1 }],
    ['POST /hp/rest', { turns: 10 }], ['POST /hp/recover', {}],
    ['POST /resources/rest', { type: 'stamina', turns: 10 }],
    ['POST /skillpoints/respec', {}],
    ['POST /friends/request/search', { username: users.b.username }],
    ['POST /casino/exchange', { turns: 5 }],
    ['POST /training/fight', { mobTemplateId: missing }],
    ['POST /expedition/shop/purchase', { itemId: 'vanguard_gloves' }],
  ]) await call('absent-' + route, 'gone', route, body)
  // A valid admin account whose active character no longer exists.
  for (const [path, body] of [
    ['player/attributes', { attributePoints: 1, attributes: { vitality: 10 } }],
    ['player/level', { level: 10 }], ['player/xp', { amount: 100 }],
    ['turns/grant', { amount: 100 }], ['set-skill-level', { skillType: 'mining', level: 5 }],
    ['set-skill-levels', { skillTypes: ['melee', 'ranged'], level: 5 }],
  ]) await call('retired-' + path, 'retired', 'POST /admin/' + path, body)
  // Missing turn bank for an otherwise valid session.
  await db.turnBank.delete({ where: { playerId: users.b.id } })
  await call('no-bank', 'b', 'GET /turns')
  await db.player.update({ where: { id: users.b.id }, data: { lastTravelledFromZoneId: null } })
  await call('no-bank-travel', 'b', 'POST /zones/travel', { zoneId: users.b.homeTownId })
  await call('no-bank-explore', 'b', 'POST /exploration/start', { zoneId: users.b.currentZoneId, turns: 100 })
  await call('no-bank-fight', 'b', 'POST /combat/start', { zoneId: users.b.currentZoneId })
}
