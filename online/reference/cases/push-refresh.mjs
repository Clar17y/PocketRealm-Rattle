import { prepareSpawn } from './push-schedule.mjs'

export default async function ({ db, users, call }) {
  await prepareSpawn(db, call)
  const { refreshToken } = await call('session', 'a', 'POST /auth/switch-player', { playerId: users.a.id }, { expected: '200' })
  await call('refresh', null, 'POST /auth/refresh', { refreshToken }, { expected: '200' })
  await call('after-refresh', 'a', 'GET /events')
}
