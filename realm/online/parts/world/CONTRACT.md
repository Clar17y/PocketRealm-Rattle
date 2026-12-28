# Roads, exploration, gathering and bestiaries

All writes run in the acting player's transaction. The board serializes requests for that player.
Explorations of different players share no board key. Emit messages after commit.
The actor and the guards come from the authenticated route. The eight admin routes rely on its admin guard.

- The map and the node list begin as a read-only snapshot without locks. Only a new discovery or newly weathered
  nodes need a second attempt that writes. The pages for administrators and the bestiaries never write.
- Map reads can discover a starter town and its neighbors. Other zone descriptions stay hidden until discovery.
  A breadcrumb return skips the fare and ambushes. Paid travel uses the departing wild zone or the destination
  when leaving a town. Generate all road chances before choosing the first opponent.
- A session can outlive its player. An exploration and mining then answer 404 and a journey answers 500, as in the original.
- An exploration with wrong fields names a lockout first, as the original does. An encounter site that no longer
  exists is left for good, even if the answer is a refusal.
- The estimate applies the guild rate first. Exploration debits the gross offer and simulates the post-tax turns.
  The tutorial uses 100 turns and a single encounter at turn 50, preferring the Field Mouse without a selection draw.
  A refusal after combat preparation retains newly created skill allocations and any scheduler changes.
  Ordinary exploration draws the six event channels in traversal order. A successful exit or event closes its channel.
  The second pass chooses enemies, rooms, resources, caches and exits in turn order. Open caches after combat.
  Roll cache equipment rarity with the character's Luck attribute. Mining still uses equipment luck for gems.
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
levels, stats and encounter weights come from rows. Unknown catalog identities fail the action.
The guild's defence counts only on a road, the defence scroll of the shop only in an exploration and rounded down.
A damage scroll is used up without an effect on the strikes. All three are as in the original. The fight kernel has one
factor for both defences, so while a defence scroll lasts a spell of a monster meets up to a tenth too much magic defence.
The road returns one session ID for all overflow from its fights. The loot service also stores each fight's
overflow separately, as in the original. The road keeps those individual session IDs out of the response.

Exploration checks for expiry and a due clock without locking. Only when work is due or a discovery roll
selects an event or boss does it try the transaction slot, without waiting. A winner holds it through commit.
A busy clock skips that check. The trip uses the active rows visible when it reads them, so an event awaiting
expiry may still apply and a concurrent spawn may be absent. The next check can catch up. A lost discovery
adds no event, announcement or discovery entry to the answer, just as when the cap is full. The trip continues
and pays normally. There is no deferred discovery.

A recent system spawn also suppresses another attempt when the private clocks are absent.
The clocks block retries for one minute after a scheduler run and
12 hours after choosing a boss zone, even if nothing spawned. They survive a restart, unlike the original's
in-memory timers. Rounds supplies the locked roster and the callback for due boss rounds.

World collects tax, the point for each victory and contract counts. `onlinesettle` writes them as the last
step of the action. The live transaction is atomic across logging and grants, including
failures for which the original has separate transactions. The board serializes concurrent spends instead of a 409.

## Recorded differences

Travel, forage, journey and tax match in full. World routes also match in inventory, overview, admin, unseeded,
stale, recovery, contracts, brews, pvp, casino, crafting, questing and versions-missing.
New items come in the order of their grant. The original's fetchItemDTOs query has no ORDER BY, so the
comparison ignores the order of the new and the changed items in a reply.

- In baglimits, both requests in mine-node-race mine the same node in sequence. The original refuses one with
  409 NODE_STATE_CHANGED. The inventory also shows one fewer occupied slot because both earlier requests
  in use-hp-race consumed potions, emptying the stack.
- In versions, mining, travel and exploration wait for competing writes to the turn bank and then succeed.
  The original gives up after three tries with 409 TURN_STATE_CHANGED.
- In tavern, discover-neighbors sends the chat line about a new zone before the achievements. It arrives
  after them because the app checks zone membership asynchronously and sends individual messages immediately.
- Filter order, not in a recording: the gathering page sorts the names of zones and resource kinds by their bytes, the
  original by language (`localeCompare`). A name with a small or accented first letter would stand elsewhere there.
  All names in the game's seed come in the same order both ways. Two zones with one name, as a season brings them, can
  change places.
- `GET /bestiary` ends after 200 monsters in the order of their zone IDs, as in the original. The zones of a season have
  random IDs, so chance decides whose monsters are missing.
