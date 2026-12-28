import { execFileSync } from 'node:child_process'
import { setTimeout as wait } from 'node:timers/promises'
import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'
import { delta, load, save } from './storage.mjs'
import { http, now, original, password, request, serve } from './session.mjs'

// Two migrations install seven templates and five recipes on an empty cluster.
// Compare every field, binding only the SQL-generated UUIDs via backpack names.
export function pristine(state) {
  if (Object.keys(state).length === 0) return true
  const canonical = data => {
    const templates = Object.values(data.item_templates ?? {})
    const names = new Map(templates.map(t => [t.id, t.name]))
    const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/
    const list = (table, transform) => Object.values(data[table] ?? {}).map(transform)
      .sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)))
    return {
      tables: Object.keys(data).sort(),
      gear: list('item_templates', t => ({ ...t, id: uuid.test(t.id) ? t.name : t.id })),
      recipes: list('crafting_recipes', r => ({ ...r, id: uuid.test(r.id) ? null : r.id,
        result_template_id: names.get(r.result_template_id) })),
    }
  }
  return isDeepStrictEqual(canonical(state), canonical(load('migrated.json.gz')))
}

export async function seedWorld(store) {
  assert.ok(pristine(await store.snapshot()), 'seed requires a fresh database')
  execFileSync(process.execPath, ['-r', './reference/determinism.cjs', '-r', 'tsx/cjs',
    'packages/database/prisma/seed.ts'], {
    stdio: 'inherit', env: { ...process.env, LD_PRELOAD: '/tmp/time.so', REFERENCE_SEED: '1' },
  })
  save('world.json.gz', await store.snapshot())
}

// The request ID fixes what chance decides in a request.
export const draws = id => ({ headers: { 'x-request-id': '49b2bb4e-0000-4000-8000-' + id } })

// Match the early-level scale and the level-one exception in xpForLevel.
export const levelXp = level => BigInt(level <= 1 ? 0 : Math.min(100, 10 * level) * level ** 2)

export async function registerFixtures(store) {
  const before = load('world.json.gz')
  await store.apply(delta(await store.snapshot(), before))
  const users = {}
  const close = await serve()
  try {
    for (const [key, username] of Object.entries({ a: 'AmberOak', b: 'BirchLeaf', c: 'CedarFox', d: 'DeltaAdmin' })) {
      const email = key + '@example.invalid'
      const res = await http(original, request('seed-' + key, null, 'POST /auth/register', {
        username, email, password,
      }))
      assert.equal(res.status, 201, JSON.stringify(res.json?.error))
      const id = res.json.player.id
      const role = key === 'd' ? 'admin' : 'player'
      const player = await store.db.player.update({
        where: { id },
        data: {
          characterLevel: 20, characterXp: levelXp(20), gold: 20000, tutorialStep: -1,
          turnBank: { update: { currentTurns: 10000 } },
          skills: { updateMany: { where: {}, data: { level: 20, xp: levelXp(20) } } },
          account: { update: { role, emailVerified: true } },
        },
        select: { id: true, username: true, accountId: true, currentZoneId: true, homeTownId: true },
      })
      users[key] = { ...player, email, role }
    }
    await wait(150)
    const accountId = { in: Object.values(users).map(u => u.accountId) }
    await store.db.refreshToken.deleteMany({ where: { accountId } })
    await store.db.emailVerificationToken.deleteMany({ where: { accountId } })
    save('players.json.gz', { users, setup: delta(before, await store.snapshot()) })
  } finally {
    await close()
  }
}

export async function prepare(store, suite) {
  const world = load('world.json.gz')
  assert.ok(world.zones && world.players && !world.steps, 'invalid world fixture')
  await store.reset(suite === 'unseeded' ? {} : world)
  if (['journey', 'degraded', 'draining'].includes(suite)) return {}
  const { users, setup } = load('players.json.gz')
  if (suite === 'unseeded') {
    const a = users.a
    const bare = setup.filter(({ table, after }) =>
      (table === 'accounts' && after.id === a.accountId) ||
      (table === 'players' && after.id === a.id) ||
      (['turn_banks', 'player_skills'].includes(table) && after.player_id === a.id))
    const player = bare.find(r => r.table === 'players').after
    player.current_zone_id = player.last_travelled_from_zone_id = player.home_town_id = null
    await store.apply(bare)
    return { a }
  }
  // The original spar validator looks up the player ID in the account columns.
  // Keep the normal failure, and separately exercise its aligned-ID data path.
  if (suite === 'spar') {
    for (const key of ['a', 'b']) {
      const user = users[key]
      const old = user.accountId
      for (const row of setup) {
        if (row.table === 'accounts' && row.after.id === old) row.after.id = user.id
        if (row.table === 'players' && row.after.account_id === old) row.after.account_id = user.id
      }
      user.accountId = user.id
    }
  }
  if (suite === 'guards') {
    const season = {
      id: '49b2bb4e-eeee-4000-8000-000000000001', name: 'Closed for testing', status: 'ended',
      starts_at: '2026-03-01T12:00:00', ends_at: '2026-06-01T12:00:00', constant_overrides: null,
      features: [], created_at: '2026-02-01T12:00:00',
    }
    setup.unshift({ table: 'seasons', before: null, after: season })
    users.c.seasonId = season.id
    setup.find(row => row.table === 'players' && row.after.id === users.c.id).after.season_id = season.id
  }
  await store.apply(setup)
  return users
}

// Limit tests use placeholder credentials and omit normal registration rows.
export async function createSyntheticAccounts(db, prefix, count) {
  const accounts = []
  for (let i = 0; i < count; i++) {
    accounts.push(await db.account.create({
      data: { email: `${prefix}-${i}@parity.local`, passwordHash: 'synthetic-parity-hash', emailVerified: true },
      select: { id: true },
    }))
  }
  return accounts
}

export async function cleanupSyntheticAccounts(db, accounts) {
  if (accounts.length) await db.account.deleteMany({ where: { id: { in: accounts.map(a => a.id) } } })
}

// hpCalculator: 100 + 5 per vitality (zero here) + 4 from the starter buckler.
// The original charges one turn per maximum HP after a knockout.
export const starterMaxHp = 104
export const starterMaxStamina = 139
export const starterMaxMana = 110

export function stateFixtures(db) {
  const player = ({ id }, data) => db.player.update({ where: { id }, data })
  const guild = (id, data) => db.guild.update({ where: { id }, data })
  return {
    setTurns: ({ id }, currentTurns, extra = {}) =>
      db.turnBank.update({ where: { playerId: id }, data: { currentTurns, ...extra } }),
    setLevel: (user, characterLevel) => player(user, { characterLevel, characterXp: levelXp(characterLevel) }),
    setZone: (user, currentZoneId) => player(user, { currentZoneId }),
    setRecovering: (user, isRecovering) => player(user, {
      isRecovering, lastHpRegenAt: now, currentHp: isRecovering ? 0 : 100,
      recoveryCost: isRecovering ? starterMaxHp : null,
    }),
    setGold: (user, gold) => player(user, { gold }),
    setGuildTreasury: (id, treasuryTurns) => guild(id, { treasuryTurns }),
    // addGuildXp subtracts each level's cost. Zero is valid at every new level.
    setGuildLevel: (id, level) => guild(id, { level, xp: 0n }),
  }
}

export function itemFixtures(db, filter = {}) {
  const findTemplate = name => db.itemTemplate.findFirstOrThrow({ where: { name, ...filter } })
  async function findRecipeByResult(name) {
    const template = await findTemplate(name)
    return db.craftingRecipe.findFirstOrThrow({ where: { resultTemplateId: template.id } })
  }
  const giveItem = (ownerId, templateId, data = {}) =>
    db.item.create({ data: { ownerId, templateId, rarity: 'common', quantity: 1, ...data } })
  return { findTemplate, findRecipeByResult, giveItem }
}

export function findShopItem(list, key) {
  const item = list.items.find(i => i.key === key)
  if (!item) throw Error('Missing shop item ' + key)
  return item
}

export function contractWeek(now) {
  const weekStartedAt = new Date(now)
  weekStartedAt.setUTCHours(0, 0, 0, 0)
  weekStartedAt.setUTCDate(weekStartedAt.getUTCDate() - (weekStartedAt.getUTCDay() + 6) % 7)
  return { weekStartedAt, expiresAt: new Date(weekStartedAt.getTime() + 7 * 86400000) }
}

// Use the original generator only while recording. Replay loads the resulting rooms.
export async function tierOneRooms(db) {
  const { default: engine } = await import('@pocketrealm/game-engine')
  const { default: shared } = await import('@pocketrealm/shared/constants/expeditionDefinitions')
  const theme = shared.EXPEDITION_THEMES.find(t => t.tier === 1)
  const templates = await db.mobTemplate.findMany({ where: { isExpeditionMob: true, seasonId: null } })
  const mobs = [...theme.trash, ...theme.elites, theme.miniBoss, ...theme.miniBossAdds,
    theme.casterAdd, theme.finalBoss.mob, theme.regularAdd]
  const ids = new Map(mobs.map(m => [m.key, templates.find(t => t.name === m.name)?.id]))
  const roomDefinitions = engine.generateExpeditionRooms(0, theme, () => 0.5, ids)
  assert.ok(roomDefinitions.length && roomDefinitions.every(room => room.mobs.every(mob => mob.mobTemplateId)))
  return { tier: 1, themeId: theme.id, currentRoom: 0, totalRooms: roomDefinitions.length, roomDefinitions }
}

// Same pools as a tier-one signup with the starting kit and level-20 skills.
export function expeditionMember(playerId) {
  return {
    playerId, currentHp: starterMaxHp, maxHp: starterMaxHp,
    currentStamina: starterMaxStamina, maxStamina: starterMaxStamina,
    currentMana: starterMaxMana, maxMana: starterMaxMana,
  }
}

export async function lockInExpedition(db, playerId, name, tag) {
  const guild = await db.guild.create({ data: {
    name, tag, leaderId: playerId, members: { create: { playerId, role: 'leader' } },
  } })
  await db.guildExpedition.create({ data: {
    guildId: guild.id, launchedBy: playerId, status: 'in_progress', ...await tierOneRooms(db),
    members: { create: expeditionMember(playerId) },
  } })
  return guild
}

export async function createCopperNode(db, zoneId, playerId, remainingCapacity) {
  const copper = await db.resourceNode.findFirstOrThrow({ where: { zoneId, resourceType: 'Copper Ore' } })
  return db.playerResourceNode.create({ data: { playerId, resourceNodeId: copper.id, remainingCapacity } })
}
