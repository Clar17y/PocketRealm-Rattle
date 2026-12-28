import { password } from '../session.mjs'
import { prepareSpawn } from './push-schedule.mjs'

export default async function ({ db, users, call }) {
  await prepareSpawn(db, call)
  await call('login', null, 'POST /auth/login', { email: users.a.email, password }, { expected: '200' })
  await call('after-login', 'a', 'GET /events')
}
