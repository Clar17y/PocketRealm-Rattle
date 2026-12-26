import { password } from '../session.mjs'

export default async function ({ db, call, now }) {

  // 1. Missing permanent starter zone -> 500 NO_STARTER_ZONE on register, then restore
  const starterZone = await db.zone.findFirst({
    where: { isStarter: true, seasonId: null },
    select: { id: true },
  })
  if (!starterZone) {
    throw new Error('Expected permanent starter zone in seed data')
  }

  await db.zone.update({
    where: { id: starterZone.id },
    data: { isStarter: false },
  })
  await call('register-no-starter-zone', null, 'POST /auth/register', {
    username: 'NoStarterZone',
    email: 'no-starter-zone@example.invalid',
    password,
  })
  await db.zone.update({
    where: { id: starterZone.id },
    data: { isStarter: true },
  })

  // 2. Missing starter off-hand template -> 500 MISSING_STARTER_ITEM on register, then restore & succeed
  const offHandId = 'starter_wayfinder_buckler'
  const offHandHiddenId = 'starter_wayfinder_buckler_hidden'
  const offHandTemplate = await db.itemTemplate.findUnique({
    where: { id: offHandId },
    select: { id: true },
  })
  if (!offHandTemplate) {
    throw new Error(`Expected starter off-hand template ${offHandId} in seed data`)
  }

  await db.itemTemplate.update({
    where: { id: offHandId },
    data: { id: offHandHiddenId },
  })
  await call('register-missing-starter-item', null, 'POST /auth/register', {
    username: 'MissingOffHand',
    email: 'missing-offhand@example.invalid',
    password,
  })
  await db.itemTemplate.update({
    where: { id: offHandHiddenId },
    data: { id: offHandId },
  })

  const registered = await call('register-recovered', null, 'POST /auth/register', {
    username: 'MissingRecover',
    email: 'missing-recover@example.invalid',
    password,
  }, { bind: 'fresh' })
  if (!registered?.accessToken) {
    throw new Error('Expected register-recovered to succeed and return accessToken')
  }

  // 3. Missing starter weapon template -> 500 MISSING_TEMPLATE on POST /player/starter-weapon, then restore & claim
  const swordId = 'starter_training_sword'
  const swordHiddenId = 'starter_training_sword_hidden'
  const swordTemplate = await db.itemTemplate.findUnique({
    where: { id: swordId },
    select: { id: true },
  })
  if (!swordTemplate) {
    throw new Error(`Expected starter weapon template ${swordId} in seed data`)
  }

  await db.itemTemplate.update({
    where: { id: swordId },
    data: { id: swordHiddenId },
  })
  await call('starter-weapon-missing-template', 'a', 'POST /player/starter-weapon', {
    weaponType: 'melee',
  })
  await db.itemTemplate.update({
    where: { id: swordHiddenId },
    data: { id: swordId },
  })
  await call('starter-weapon-recovered', 'a', 'POST /player/starter-weapon', {
    weaponType: 'melee',
  })

  // 4. Active season without starter zone -> 500 NO_STARTER_ZONE on POST /auth/join-season
  const season = await db.season.create({
    data: {
      name: 'Missing Starter Season',
      status: 'active',
      startsAt: new Date(now.getTime() - 86400_000),
      endsAt: new Date(now.getTime() + 7 * 86400_000),
    },
    select: { id: true },
  })
  await call('join-season-no-starter-zone', 'fresh', 'POST /auth/join-season', {
    username: 'SeasonHero',
  })

  // 5. Active season with starter zone but missing off-hand template -> 500 MISSING_STARTER_ITEM, then restore & join
  await db.zone.create({
    data: {
      name: 'Season Starter Town',
      seasonId: season.id,
      zoneType: 'town',
      isStarter: true,
      travelCost: 10,
    },
  })

  await db.itemTemplate.update({
    where: { id: offHandId },
    data: { id: offHandHiddenId },
  })
  await call('join-season-missing-starter-item', 'fresh', 'POST /auth/join-season', {
    username: 'SeasonHero',
  })
  await db.itemTemplate.update({
    where: { id: offHandHiddenId },
    data: { id: offHandId },
  })
  await call('join-season-recovered', 'fresh', 'POST /auth/join-season', {
    username: 'SeasonHero',
  })

}
