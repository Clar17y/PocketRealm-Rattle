import { createHash } from 'node:crypto'
import { password } from '../session.mjs'

export default async function ({ db, users, call, now, missing }) {
  const { a, b, c } = users
  const post = (name, endpoint, body, actor = null, options) =>
    call(name, actor, 'POST /auth/' + endpoint, body, options)
  const credentials = { email: a.email, password }
  const address = 'new-address@example.invalid'
  const replacement = 'Another-Sample-6789'
  const weak = 'password123'
  await post('weak-password', 'register', { ...credentials, username: 'Weak', password: weak })
  await post('taken-name', 'register', { email: address, username: a.username, password })
  await post('taken-email', 'register', { ...credentials, username: 'OtherName' })
  await post('unknown-email', 'login', { email: 'nobody@example.invalid', password })
  await post('bad-login', 'login', { ...credentials, password: 'wrong' })
  const session = await post('login-clears-failure', 'login', credentials)
  await post('refresh-bad-format', 'refresh', { refreshToken: 'invalid' })
  await post('access-as-refresh', 'refresh', { refreshToken: session.accessToken })
  const first = { refreshToken: session.refreshToken }
  const rotated = await post('rotate', 'refresh', first)
  await post('already-rotated', 'refresh', first)
  const next = { refreshToken: rotated.refreshToken }
  await post('logout-invalid', 'logout', { refreshToken: 'invalid' })
  await post('logout', 'logout', next)
  await post('logout-again', 'logout', next)
  await post('revoked', 'refresh', next)

  await call('characters', 'b', 'GET /auth/characters')
  await call('archives', 'b', 'GET /auth/season-archives')
  await post('others-character', 'switch-player', { playerId: a.id }, 'b')
  await post('missing-character', 'switch-player', { playerId: missing }, 'b')
  await post('own-character', 'switch-player', { playerId: b.id }, 'b')
  await post('inactive', 'join-season', { username: 'Autumn' }, 'c')

  await post('verified', 'resend-verification', {}, 'c')
  await post('change-email-invalid', 'change-email', { email: address, password: 'bad' }, 'c')
  await post('email-used', 'change-email', credentials, 'c')
  await post('email', 'change-email', { email: address, password }, 'c')
  await post('unverified-reset', 'forgot-password', { email: address })
  await post('resend', 'resend-verification', {}, 'c')
  await post('unknown-token', 'verify-email', { token: 'absent' })

  // Stand in for the user's inbox, without contacting an email service.
  async function link(model, accountId, token, offset) {
    await db[model].deleteMany({ where: { accountId } })
    await db[model].create({ data: {
      accountId, tokenHash: createHash('sha256').update(token).digest('hex'),
      expiresAt: new Date(now.getTime() + offset),
    } })
  }
  const verification = { token: 'offline-verification' }
  await link('emailVerificationToken', c.accountId, verification.token, -1000)
  await post('expired-link', 'verify-email', verification)
  await link('emailVerificationToken', c.accountId, verification.token, 60000)
  await post('verify', 'verify-email', verification)
  await post('verify-twice', 'verify-email', verification)
  await link('emailVerificationToken', c.accountId, verification.token, 60000)
  await post('no-second-trial', 'verify-email', verification)

  await post('forgotten-unknown', 'forgot-password', { email: address + '.invalid' })
  for (let i = 1; i <= 4; ++i)
    await post('forgotten-' + i, 'forgot-password', { email: b.email })
  const reset = { token: 'offline-reset', password: replacement }
  await post('weak-reset', 'reset-password', { ...reset, password: weak })
  await post('unknown-reset', 'reset-password', reset)
  await link('passwordResetToken', b.accountId, reset.token, -1000)
  await post('expired-reset', 'reset-password', reset)
  await link('passwordResetToken', b.accountId, reset.token, 60000)
  await post('reset', 'reset-password', reset)
  await post('reset-twice', 'reset-password', reset)
  await post('old-rejected', 'login', { email: b.email, password })
  await post('new-accepted', 'login', { email: b.email, password: replacement })

  const change = { currentPassword: password, newPassword: replacement }
  await post('weak-change', 'change-password', { ...change, newPassword: weak }, 'c')
  await post('wrong-current', 'change-password', { ...change, currentPassword: 'bad' }, 'c')
  await post('change', 'change-password', change, 'c')
  await post('changed-login', 'login', { email: address, password: replacement })
  for (let i = 1; i <= 5; ++i)
    await post('failure-' + i, 'login', { ...credentials, password: 'wrong' })
  await post('locked-valid', 'login', credentials)
  await post('locked-invalid', 'login', { ...credentials, password: 'wrong' })
}
