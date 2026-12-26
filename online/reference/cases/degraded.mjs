export default async function ({ call }) {
  await call('alive', null, 'GET /health/live')
  await call('ready', null, 'GET /health/ready')
  await call('snapshot', null, 'GET /health')
}
