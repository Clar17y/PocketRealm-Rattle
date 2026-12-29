import { bot } from '../services.mjs'
import { asBot, member } from './discord-link.mjs'

export default async function ({ call, db, users }) {
  const ask = asBot(call)
  const path = 'POST /discord/link-codes'
  const expected = '500 INTERNAL_ERROR'
  await call('parser', null, path, undefined, { raw: '{', headers: { 'content-type': 'application/json' }, expected })
  await call('origin', null, path, member, { headers: { ...bot, origin: 'https://other.example.invalid' }, expected })
  await call('player-only', 'a', path, member, { expected: '401 BOT_UNAUTHORIZED' })
  await call('blank', null, path, member, { headers: { 'x-pocketrealm-bot-key': ' ' }, expected: '401 BOT_UNAUTHORIZED' })
  await call('array', null, path, [], { headers: bot, expected: '400 VALIDATION_ERROR' })
  const { code } = await ask('issue', 'link-codes', member, '201')
  await call('missing-account', 'gone', 'POST /discord/link', { code }, { expected })
  await db.player.update({ where: { id: users.c.id }, data: { currentZoneId: null } })
  await call('no-zone', 'c', 'POST /discord/link', { code }, { expected: '201' })
  await call('another-player', 'a', 'GET /discord/link', undefined, { expected: '200' })
  await call('absent-account-read', 'gone', 'GET /discord/link', undefined, { expected: '200' })
  await call('absent-account-unlink', 'gone', 'DELETE /discord/link', undefined, { expected: '200' })
}
