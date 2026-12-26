export default async function ({ call }) {
  await call('empty-zones', 'a', 'GET /zones')
  await call('bootstrap-empty', 'a', 'GET /game/bootstrap')
  await call('vex-no-catalogue', 'a', 'GET /vex/exchanges')
  await call('vex-missing-template', 'a', 'POST /vex/exchanges/wayfarer_aegis/purchase', {})
}
