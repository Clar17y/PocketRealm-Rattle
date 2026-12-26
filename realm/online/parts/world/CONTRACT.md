# Roads, exploration, gathering and bestiaries

All writes run in the acting player's transaction. The board serializes requests for that player.
Exploration also takes the scheduler slot before the player lock. Emit messages after commit.
The actor and the guards come from the authenticated route. The eight admin routes rely on its admin guard.

- Map reads can discover a starter town and its neighbors. Other zone descriptions stay hidden until discovery.
  A breadcrumb return skips the fare and ambushes. Paid travel uses the departing wild zone or the destination
  when leaving a town. Generate all road chances before choosing the first opponent.
- The estimate applies the guild rate first. Exploration debits the gross offer and simulates the post-tax turns.
  The tutorial uses 100 turns and a single encounter at turn 50, preferring the Field Mouse without a selection draw.
  A refusal after combat preparation retains newly created skill allocations and any scheduler changes.
  Ordinary exploration draws the six event channels in traversal order. A successful exit or event closes its channel.
  The second pass chooses enemies, rooms, resources, caches and exits in turn order. Open caches after combat.
- Ambushes retain fractional stamina and mana, HP and the remaining potions. Stop on defeat and refund the unused
  simulation turns. The unused-turn rule has a separate specification. Knockouts start recovery and return home.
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
World collects tax, kill XP and contract counts for final settlement. Until the shared settlement service
is available, tax takes the guild lock at the end of the action. Gathering and exploration count their
contracts under that lock. Victory still credits its own XP and kill contracts internally. The live transaction is atomic across logging and grants, including
failures for which the original has separate transactions. The board serializes concurrent spends instead of a 409.

## Recorded differences

The travel and forage series match in full. Exploration stores full combat journals in combat records only.
The journey fight that follows exploration differs in the last decimal place of two hit rolls in battle history.
The battle service writes its own journal without the precision conversion used for world activity logs.

New items in ambush and cache updates follow grant order. The original fetchItemDTOs query has no order.
In the second and third questing explorations the recorded order differs, including a cache gem before two
earlier combat drops. Both sets of template IDs and quantities match. The comparison binds the new item IDs
by array position, so the same permutations appear in its row comparisons.

The tax series starts with two missing crafting actions. Their debits, materials, XP, achievements and
contributions affect later travel, mining and exploration. Questing also includes battle room prefix and
journal differences and unavailable Arena and crafting routes. These differences describe the integrated
server used for this comparison and need checking again as the other parts arrive.
