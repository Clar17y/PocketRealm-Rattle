// A raid of one player with hired companions, fought on both sites. Rules: realm/online/COMPANIONS.md
import { both, check, one, player, sql, wait } from '../world.mjs'

const THEMES = ['spider_nest', 'wolf_pack', 'bandit_camp', 'corrupted_grove']
const CREW = ['torvin', 'ysolde', 'tamsin', 'corvin']
const PAY = { trash: 5, elite: 8, final_boss: 20 }
const text = value => JSON.stringify(value)
/** The tables keep the fields of an object in another order, and Prisma drops the last digits of a long fraction. */
const fields = value => JSON.stringify(value, (key, v) => typeof v === 'number' ? Number(v.toPrecision(12))
  : v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort()) : v)
const statuses = replies => replies.map(reply => [reply.status, reply.json?.error?.code ?? null])
/** Exactly one of both got its way, and the other one learns why it did not. */
const once = (replies, good, refused) => text(statuses(replies).sort()) === text([[good, null], refused].sort())

export default async function () {
  const me = await player('a', { name: 'Loner', level: 40, gold: 100000, turns: 60000 })
  await sql(`UPDATE players SET attributes='{"vitality":120,"strength":60}' WHERE id=$1`, me.id)
  await sql(`INSERT INTO items (id, template_id, owner_id, rarity, quantity) SELECT gen_random_uuid(), min(id), $1, 'common', 50 FROM item_templates
    WHERE season_id IS NULL AND name='Health Potion'`, me.id)
  await sql(`WITH plan AS (INSERT INTO combat_templates (id, player_id, name, is_active, updated_at) VALUES (gen_random_uuid(), $1, 'Raid', true, now()) RETURNING id)
    INSERT INTO combat_template_slots (id, template_id, sort_order, action_id) SELECT gen_random_uuid(), id, 0, 'use_hp_potion' FROM plan
    UNION ALL SELECT gen_random_uuid(), id, 1, 'normal_attack' FROM plan`, me.id)
  const purse = () => one(`SELECT gold, expedition_tokens tokens, current_turns turns, (SELECT coalesce(sum(quantity), 0)::int FROM items i JOIN item_templates t
    ON t.id=i.template_id WHERE i.owner_id=p.id AND t.name='Health Potion') potions FROM players p JOIN turn_banks b ON b.player_id=p.id WHERE p.id=$1`, me.id)
  const row = () => one("SELECT * FROM companion_raids WHERE player_id=$1 ORDER BY started_at DESC LIMIT 1", me.id)
  const look = () => both(async site => (await me.ask(site, 'GET', '/raids')).json)
  const same = pages => fields(pages[0]) === fields(pages[1])
  const ask = (site, path, body) => me.ask(site, 'POST', '/raids' + path, body)
  const orders = ({ id, attempt, current_room, round_number }, mode) => ({ id, mode, attempt, currentRoom: current_room, roundNumber: round_number })

  const empty = await look()
  check('both sites offer the same companions and raids', same(empty) && empty[0].companions.length === 6 && empty[0].raid === null &&
    text(empty[0].themes.map(({ id }) => id)) === text(THEMES), empty)

  // Two starts in the same moment. Only one is paid for, and the same one is seen on both sites.
  for (const [i, themeId] of THEMES.entries()) {
    const before = await purse()
    const replies = await both(async site => { if (site === 'b') await wait(i * 10); return ask(site, '', { themeId, companionIds: CREW }) })
    const after = await purse(), pages = await look()
    check('of two starts in the same moment one is paid', once(replies, 201, [409, 'ALREADY_IN_RAID']) && before.gold - after.gold === 10000 &&
      before.turns - after.turns === 300 && same(pages) && pages[0].raid.themeId === themeId, [statuses(replies), before, after])
    if (i < THEMES.length - 1) await ask(i % 2 ? 'a' : 'b', '/abandon', { id: pages[0].raid.id })
  }
  // These monsters hardly hurt and never fall by themselves.
  const hold = async (hp, rooms) => {
    for (const mob of rooms.flatMap(room => room.mobs)) {
      Object.assign(mob, { hp, maxHp: hp })
      Object.assign(mob.stats, { damageMin: 1, damageMax: 1 })
    }
    await sql('UPDATE companion_raids SET rooms=$2::jsonb, mobs=$2::jsonb->current_room->\'mobs\' WHERE id=$1', (await row()).id, text(rooms))
  }
  await hold(100000, (await row()).rooms)

  // Round after round on the one and the other site. Each goes on where the other one has stopped.
  const seen = []
  for (let round = 1; round <= 8; round++) {
    const site = round % 2 ? 'a' : 'b', { status, json } = await ask(site, '/fight', { ...orders(await row(), 'round'), healTargetId: me.id })
    const now = await row(), pages = await look()
    seen.push([site, status, now.round_number, now.round_logs.length, now.round_logs.at(-1)?.round, same(pages), fields(pages[0].raid) === fields(json.raid),
      now.party.every(({ templateRound }) => templateRound === now.party[0].templateRound)])
  }
  check('a raid goes on at the other site', seen.every(([, status, round, logs, last, equal, answer, step], i) =>
    status === 200 && round === i + 1 && logs === round && last === round && equal && answer && step), seen)

  // The same order at both sites in the same moment. One of them fights, and the wounded player drinks one potion in each second round.
  for (let i = 0; i < 8; i++) {
    await sql("UPDATE companion_raids SET party=jsonb_set(jsonb_set(party, '{0,currentHp}', '50'), '{0,activeEffects}', '[]') WHERE player_id=$1", me.id)
    const before = await row(), bag = await purse(), order = orders(before, 'round')
    const replies = await both(async site => { if (site === (i % 2 ? 'a' : 'b')) await wait(i * 3); return ask(site, '/fight', order) })
    const after = await row(), drunk = bag.potions - (await purse()).potions
    check('a round that is ordered twice is fought once', once(replies, 200, [409, 'CONCURRENT_MODIFICATION']) &&
      after.round_number === before.round_number + 1 && after.round_logs.length === after.round_number && drunk === (before.round_number % 2 ? 0 : 1),
    [statuses(replies), before.round_number, after.round_number, drunk])
  }

  // Now one blow is enough. Whoever wins a room is paid for it once.
  await hold(1, (await row()).rooms)
  const { rooms } = await row()
  let owed = 0
  for (const [i, { roomType }] of rooms.entries()) {
    const before = await purse(), at = await row(), order = orders(at, 'room')
    const replies = await both(async site => { if (site === (i % 2 ? 'b' : 'a')) await wait(i * 3); return ask(site, '/fight', order) })
    const after = await purse(), now = await row(), base = PAY[roomType]
    owed += base
    // A quarter of what a guild gets. The first room has begun round by round, so it pays no extra. The last one doubles what the rooms are worth.
    const due = Math.round((base + (at.round_number ? 0 : Math.floor(base / 4)) + (i === rooms.length - 1 ? owed : 0)) / 4)
    check('a room that is ordered twice is paid once', once(replies, 200, i === rooms.length - 1 && replies.some(({ status }) => status === 404) ?
      [404, 'NOT_IN_RAID'] : [409, 'CONCURRENT_MODIFICATION']) && after.tokens - before.tokens === due &&
      (i === rooms.length - 1 ? now.status === 'completed' : now.current_room === i + 1), [statuses(replies), due, before, after, now.status, now.current_room])
  }

  const closed = await look(), theme = THEMES.at(-1)
  const late = await both(site => ask(site, '', { themeId: theme, companionIds: [] }))
  check('a raid that is over is closed on both sites', same(closed) && closed[0].raid === null && closed[0].themes.at(-1).timesCompleted === 1 &&
    closed[0].themes.at(-1).opensAt !== null && late.every(({ status, json }) => status === 400 && json.error.code === 'RAID_CLOSED'), [closed[0].themes, statuses(late)])
}
