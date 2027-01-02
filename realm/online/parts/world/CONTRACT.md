# Roads, exploration, gathering and bestiaries

All writes run in the acting player's transaction. The board serializes requests for that player.
Explorations of different players share no board key. Emit messages after commit.
The actor and the guards come from the authenticated route. The eight admin routes rely on its admin guard.

- The map and node list start with a read-only snapshot. They retry as writes to record discoveries or node decay.
  If the player has no current zone, the map can set both current and home zones to a starter town on retry.
  The pages for administrators and the bestiaries never write.
- Map reads can discover a starter town and its neighbors. Other zone descriptions stay hidden until discovery.
  A breadcrumb return skips the fare and ambushes. Paid travel uses the departing wild
  zone for fare and ambushes. Leaving town uses the destination fare and skips ambushes.
  Generate all road chances before choosing the first opponent. The chance is a [shared number](../../shared/numbers/CONTRACT.md).
- If a session outlives its player, exploration and mining return 404. Travel returns 500, as in the original.
- An exploration with wrong fields names a lockout first, as the original does. An encounter site that no longer
  exists is left for good, even if the answer is a refusal.
- The estimate applies the guild rate first. Ordinary exploration charges the offer and simulates the post-tax turns.
  The tutorial charges and simulates 100 turns even with tax. Its only ambush comes on turn 50.
  It picks the `Field Mouse` if present and skips the selection draw.
  A refusal after combat preparation retains newly created skill allocations and any scheduler changes.
  Ordinary exploration draws four to six channels per turn in traversal order. The chances of the first four and the
  price of gathering are [shared numbers](../../NUMBERS.md#what-exploring-finds). A zero exit chance skips the exit draw.
  A successful exit or event closes its channel.
  The second pass chooses enemies, rooms, resources, caches and exits in turn order. Open caches after combat.
  A draw chooses among the zone's families in the order in which `zone_mob_families` stores them. The original names no
  order there, and PostgreSQL gives it this one. The trial `families` shows it for encounter sites. An event
  about a family and the administrator's list of a zone follow the same order without a trial of their own. The cut
  gems of a cache stand in the stored order of their recipes. Each of these recipes has to give something that stacks, or a
  trip that finds a cache fails as a whole.
  Roll cache equipment rarity with the character's Luck attribute. Mining uses the luck of the gear for gems, and as much of the
  attribute as a [shared number](../../NUMBERS.md#what-attributes-give) says.
  The [bonuses of that rarity](../../GEAR.md) follow. The original [forgets them](../../REPAIRS.md#gear-from-hidden-caches-has-its-bonuses).
- Ambushes retain fractional stamina and mana, HP and the remaining potions. Stop on defeat and refund the unused
  simulation turns. The unused-turn rule has a separate specification. Knockouts start recovery and send
  players home. Without a home they go to a starter zone in any season. If none exists, the action fails.
  A tracked family shifts the weights only if it is among the monsters of the drawn tier, and never those of a monster
  without a family. Ambushes use the last family read per monster, if any. Exploration considers only local families.
  Roads consider all memberships. Negative XP counts as zero before prefix and elite bonuses.
  A journey saves its ambush logs in fight order with one insert and no returned rows.
  Each fight costs zero additional turns. Exploration still returns each fight's log ID in its event.
  Under the player lock, exploration saves wounds by player, monster template and zone.
  It updates one matching row or inserts one. Full health removes all matches.
- A trip or a paid road can end with a [scene](../../ROADS.md). Draw for it after everything else, so that the same dice give
  the same trip with and without it. Ask for it last of all reads, in the same transaction. A scene with an unknown field or value
  is left out and named in the log. At a chance of 0 or without the three tables nothing is drawn or asked.
- A choice reads and checks everything before its first write, because a cleared site reference is saved even with a refusal.
- An exploration names what it will ask as early as it can, the first questions behind the lock of the player. All its fights
  share one [`Hunt`](../../shared/fighters/CONTRACT.md), and what they change is saved once after the last one. The guild
  comes last.
- Gathering lists apply decay before pagination. Mining uses one transaction and timestamp for decay and payment.
  The existing-stack exemption applies only outside the stash. Plan the batch with the gather kernel, gross up
  its actual cost, and charge, grant and log once. Empty nodes are removed even when depletion refuses the action.
- The guide lists locked monsters with no kills but masks their names, stats, descriptions, drops and prefixes.
  It reveals appearance at one kill, behaviour at 10 and lore at 25.
  Boss victories count distinct defeated encounters, independently of survived rounds.
  Expedition entries use the four fixed theme rosters with the player's own kill counts.
- Admin reads project templates and connections. Teleport changes location only. Discover-all, teleport and spawns
  record their audit in the same transaction.

An activity log records fractional numbers to 16 significant digits. Keep the full precision in responses.
Within one process, the player's next request sees the balances and discoveries the first
committed. Recovery of a lost commit uses the worker receipt. The transaction trials check this on a 2,500-turn exploration.

## Integration limits

`tactics` looks up spells by monster roster ID. The adapter passes equipment totals and the weapon skill.
Rows supply the enemy pool, levels, stats and weights. The action fails if the chosen monster has no roster match.
The guild's defence counts only on a road, the defence scroll of the shop only in an exploration and rounded down.
A damage scroll is used up without an effect on the strikes. All three are as in the original.
Unlike the original, the kernel applies the `Iron Skin Scroll` armour multiplier to magic defence too.
With 10 armour, magic defence rises from 6 to 7 after rounding.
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
in-memory timers. Separate `BossClock` jobs lock the participants and resolve due boss rounds.

World collects tax, the point for each victory and contract counts. `onlinesettle` writes them as the last
step of the action. The live transaction is atomic across logging and grants, including
failures for which the original has separate transactions. The board serializes concurrent spends instead of a 409.

## Recorded differences

Travel, forage, journey and tax match in full. World routes also match in inventory, overview, admin, unseeded,
stale, recovery, contracts, brews, pvp, casino, crafting, questing and versions-missing.
Combat updates list new items in grant order. Mining keeps database order. The original's `fetchItemDTOs` query
has no `ORDER BY`, so the comparison ignores the order of new and changed items.

- In baglimits, both requests in mine-node-race mine the same node in sequence. The original refuses one with
  409 NODE_STATE_CHANGED. The inventory also shows one fewer occupied slot because both earlier requests
  in use-hp-race consumed potions, emptying the stack.
- In versions, mining, travel and exploration wait for competing writes to the turn bank and then succeed.
  The original gives up after three tries with 409 TURN_STATE_CHANGED.
- In tavern, discover-neighbors sends the chat line about a new zone before the achievements. It arrives
  after them because the app checks zone membership asynchronously and sends individual messages immediately.
- Filter order, not in a recording: the gathering page sorts the names of zones and resource kinds by their bytes, the
  original by language (`localeCompare`). A lowercase or accented initial can change a name's position.
  All names in the game's seed come in the same order both ways. Two zones with one name, as a season brings them, can
  change places.
- `GET /bestiary` ends after 200 monsters in the order of their zone IDs, as in the original. The zones of a season have
  random IDs, so chance decides whose monsters are missing.
