// The same people act on both sites in the same moment. Every answer names its amount, so the sums must be exact.
import { KINDS, both, check, one, player, sql } from '../world.mjs'

const PEOPLE = 10, STEPS = 40

export default async function () {
  const people = []
  for (let i = 0; i < PEOPLE; i++) people.push(await player(i % 2 ? 'b' : 'a', { name: 'Busy' }))
  const thing = await one(`SELECT id, max_durability wear, sell_price price FROM item_templates
    WHERE season_id IS NULL AND slot='main_hand' AND required_level<=5 AND sell_price>0 ORDER BY name, id LIMIT 1`)
  const answers = {}, wrong = []
  // The original keeps the time from before it waited. A second purchase in the same moment can then cost it one turn more.
  const slack = Object.values(KINDS).includes('original') ? STEPS : 0
  const count = (what, reply) => {
    const key = `${KINDS[reply.site]} ${what} ${reply.status}${reply.json?.error?.code ? ' ' + reply.json.error.code : ''}`
    answers[key] = (answers[key] ?? 0) + 1
    return reply
  }
  await Promise.all(people.map(async me => {
    const items = (await sql(`INSERT INTO items (id, template_id, owner_id, rarity, current_durability, max_durability, quantity)
      SELECT gen_random_uuid(), $1, $2, 'common', $3, $3, 1 FROM generate_series(1, $4::int) RETURNING id`, thing.id, me.id, thing.wear, STEPS)).map(row => row.id)
    const purse = () => one('SELECT p.gold, b.current_turns turns, extract(epoch FROM now())::float8 at FROM players p JOIN turn_banks b ON b.player_id=p.id WHERE p.id=$1', me.id)
    const start = await purse()
    let gold = start.gold, spent = 0
    for (let step = 0; step < STEPS; step++) {
      const turns = 11 + step
      const [sales, swaps] = await Promise.all([
        both(site => me.ask(site, 'POST', '/inventory/sell', { itemId: items[step] })),
        both(site => me.ask(site, 'POST', '/casino/exchange', { turns })),
      ])
      const sold = sales.filter(reply => count('sell', reply).status === 200)
      if (sold.length !== 1 || sold[0].json?.goldEarned !== thing.price) wrong.push(`${me.username} item ${step} needs one sale for ${thing.price}`)
      for (const reply of swaps) {
        if (count('exchange', reply).status !== 200 || reply.json?.goldGained !== turns || reply.json?.turnsSpent !== turns)
          wrong.push(`${me.username} failed to exchange ${turns} turns at ${reply.site}`)
      }
      gold += thing.price + 2 * turns
      spent += 2 * turns
    }
    const left = await sql('SELECT id FROM items WHERE id = ANY($1)', items)
    if (left.length) wrong.push(`${me.username} still has ${left.length} sold items`)
    const end = await purse()
    const exact = start.turns - spent, least = exact - slack, most = exact + Math.ceil((end.at - start.at) * 1.1) + 2
    if (end.gold !== gold) wrong.push(`${me.username} has ${end.gold} gold instead of ${gold}`)
    if (end.turns < least || end.turns > most) wrong.push(`${me.username} has ${end.turns} turns instead of ${least} to ${most}`)
  }))
  check('nothing is lost, doubled or sold twice', !wrong.length, wrong.slice(0, 12))
  // The original answers 500 to the second sale of one item. That is its own weakness, so only the Rattle server is judged.
  check('our server never answers with a fault', !Object.keys(answers).some(key => /^rattle .* 5\d\d/.test(key)), answers)
}
