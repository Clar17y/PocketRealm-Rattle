# Roads, exploration, gathering and bestiaries

All writes run in the acting player's transaction. The board serializes requests for that player.
Exploration also takes the scheduler slot before the player lock. Emit messages after commit.
The actor and the guards come from the authenticated route. The eight admin routes rely on its admin guard.

- The map and the node list begin as a read-only snapshot without locks. Only a new discovery or newly weathered
  nodes need a second attempt that writes. The pages for administrators and the bestiaries never write.
- Map reads can discover a starter town and its neighbors. Other zone descriptions stay hidden until discovery.
  A breadcrumb return skips the fare and ambushes. Paid travel uses the departing wild zone or the destination
  when leaving a town. Generate all road chances before choosing the first opponent.
- An exploration with wrong fields names a lockout first, as the original does. An encounter site that no longer
  exists is left for good, even if the answer is a refusal.
- The estimate applies the guild rate first. Exploration debits the gross offer and simulates the post-tax turns.
  The tutorial uses 100 turns and a single encounter at turn 50, preferring the Field Mouse without a selection draw.
  A refusal after combat preparation retains newly created skill allocations and any scheduler changes.
  Ordinary exploration draws the six event channels in traversal order. A successful exit or event closes its channel.
  The second pass chooses enemies, rooms, resources, caches and exits in turn order. Open caches after combat.
- Ambushes retain fractional stamina and mana, HP and the remaining potions. Stop on defeat and refund the unused
  simulation turns. The unused-turn rule has a separate specification. Knockouts start recovery and return home.
  A tracked family shifts the weights only if it is among the monsters of the drawn tier, and never those of a monster
  without a family. An exploration knows the families of its zone, a road all families of a monster.
  A monster that survives an exploration keeps its wounds. Its table has no unique rule, so the player's lock keeps
  it at one row per zone, and a monster without a scratch loses the row.
- Gathering lists weather matching rows before pagination. Mining weathering and the spend use the same snapshot.
  The existing-stack exemption applies only outside the stash. Plan the batch with the gather kernel, gross up
  its actual cost, and charge, grant and log once. Empty nodes are removed even when depletion refuses the action.
- The monster guide hides locked entries without kills. Reveal lore at 1, 10 and 25 kills.
  Boss victories count distinct defeated encounters, independently of survived rounds.
  Expedition entries use the four fixed theme rosters with the player's own kill counts.
- Admin reads project templates and connections. Teleport changes location only. Discover-all, teleport and spawns
  record their audit in the same transaction.

An activity log records fractional numbers to 16 significant digits. Keep the full precision in responses.
For the same player, a second request sees the balances and discoveries of the first. Recovery of a lost
commit uses the worker receipt. The transaction trials check this on a 2,500-turn exploration.

## Integration limits

The combat adapter resolves catalog identities for tactics, including spell and equipment data. Enemy pool membership,
levels, stats and encounter weights come from rows. Unknown catalog identities fail the action. Stacked shop and guild
combat bonuses can round differently because the kernel combines them before rounding. Travel overflow uses the
fighter service's per-victory sessions and returns the last ID, while the original batches them at journey end.
The shared scheduler expires stale events and spawns new ones. Its due boss hook still needs a shared
resolver and a locked roster. A recent system spawn proves that the scheduler ran. Without a shared clock
for unsuccessful attempts, a tick that spawned nothing can still repeat its draw on the next request.
World collects tax, the point for each victory and contract counts. `onlinesettle` writes them as the last
step of the action. The live transaction is atomic across logging and grants, including
failures for which the original has separate transactions. The board serializes concurrent spends instead of a 409.

## Recorded differences

The travel and forage series match in full, and so do all steps of world in the overview, admin, unseeded, stale,
recovery, contracts, brews, pvp, casino, crafting and versions-missing series, with the weekly counts of a guild.
What still differs:

- Loot order: new items in ambush and cache updates follow the order of the grants. The original's fetchItemDTOs asks
  for them without an order, so PostgreSQL decides. Two recorded explorations of the questing series show it:
  granted Rat Tail, Rat Pelt, Spider Silk, Cut Resin, Cut Ruby but answered Rat Tail, Cut Ruby, Rat Pelt, Spider Silk,
  Cut Resin, and granted Rat Tail, Spider Silk but answered the other way round. That is neither the order of the
  grants nor of the IDs, so no rule can repeat it. Templates and quantities are the same. The comparison binds new IDs
  by their place in the list, so the same change of order also appears in its rows.
- Two requests of one player at the same node: the second waits for the first and then mines too. The original
  refuses it with 409 NODE_STATE_CHANGED (mine-node-race in the baglimits series). That is decided for all parts.
- Somebody else keeps writing to the turn bank: an action waits for the row and then succeeds. The original gives up
  after three tries with 409 TURN_STATE_CHANGED (mining, travel and exploration in the versions series).
- Order of live messages: an exploration hands over the chat line about a new zone before the achievements, as the
  original sends them. It arrives after them (discover-neighbors in the tavern series), because the app first reads who
  is in the zone, and what is for one player doesn't wait for that.
- Hit rolls: the journey fight that follows an exploration differs in the last digits of two hit rolls, because the
  original stores fractional numbers with 16 significant digits. World's logs do that too, the logs of battle don't yet.
- The tax series starts with two crafting actions that the server doesn't have yet. Their debits, materials, XP,
  achievements and contributions are missing in every later step, also in those of world.
