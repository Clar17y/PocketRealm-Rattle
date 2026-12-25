# The expedition shop refuses every purchase

Guild expeditions pay their members in tokens, and a shop offers 15 pieces of equipment for them. None can be bought. A purchase looks for an item template with the name of the piece, and none of the 15 names occurs anywhere else in the pinned source. When every other check has passed, the original answers with a server error: "expedition shop items must be seeded". The private game keeps this rule. Its shop page says so, and a refused purchase costs nothing.

*Draft. Guilds are not part of the game yet, so nobody can launch an expedition in it. The study of a finished release is still missing.*

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Decisions](../src/lib.rt) · [One round](../../raidfight/src/lib.rt) · [Shared record](../../app/src/raid_store.rt) · [Coordinator](../../app/src/expeditions.rt)

## A fight that nobody has to watch

Up to 64 members sign up, and every two or three minutes a round takes their templates and potions as they are at that moment. A round can kill, clear a room, pay everyone, end the attempt or end the expedition. **All of that is one saved step.** In the original a crash between a round and what follows from it leaves the expedition without a next step.

The crate `raids` holds every decision outside combat: launch, sign-up, early start, commands of officers, choice of a target, deadlines, wipes, tokens, prices, the theme and the rooms. The crate `raidfight` resolves one round for a real party, or a whole room at once. Neither knows what a guild is. Both use the kernels that earlier studies proved, for damage, hit chances, healing, pools, equipment, templates and the order of the rooms. No existing kernel changed. The [contract](../CONTRACT.md) lists for each original function what was already covered.

Every formula and every decision is proved against its rule. The loop over members and enemies is composed from proved parts, and the comparison with the original covers the composition. Whether the application calls the rules in the right place is not proved. The checks below observe it.

## What was compared

The comparisons run the pinned TypeScript with its database, clock and random draws replaced. Expected values never come from the native program.

| Recorded check | Coverage |
|---|---|
| [Decisions and rooms](raid_replay.json) | 15,404 rows: launch, sign-up, commands, clocks, wipes, tokens, prices and layouts |
| [Rounds](raidfight_replay.json) | 13,160 cases with 20,294 rounds, 48,934 members and 170,304 log lines |
| [Changed answers](raidfight_replay.json) | 1,149 single changed words, all noticed |
| [Running game](raid_restart.json) | Pages, refusals and the shop over HTTP, 4 launches finished after an interruption, and 25 sets of damaged or foreign files, all refused |

The rounds use all fifty actions, every kind of potion, every enemy pattern, summoned enemies, stacked effects, event rooms and rooms resolved at once, with characters of all levels.

We changed 54 single places in the two crates, 27 in each. The compiler refused every change at the rule we had named for it.

**The comparison found two faults that every proof had passed.** The game logged a hit score of zero where the original never goes below one. It also kept the taunt of a member who had fallen before the round, which let the enemies attack somebody else. Both rules were missing from our contract. A third gap was in the comparison itself: it did not look at fields that a line of the log leaves empty, so 225 changed words went unnoticed. It now requires them to be zero.

## Whole expeditions beside the original

A [second script](../../checks/raid-world.mjs) lets the original's own services play whole expeditions in memory: sign-ups, the timer, rounds, instant rooms, wipes, rewards and lockouts. A private build of the application, in which one guild is given, took the same orders over HTTP and was killed in the middle of many of them. After each step the script reads the game's files and holds every field of the shared record, every entry of the logs, and every member's turns, potions, tokens and lockouts against the original's tables.

64 expeditions agreed, among them victories, third wipes, desertions and recalls. The first difference was a fault of ours. The original stores only the rounds of an instant room and drops those of the rooms before it, and the game had kept them. It now does the same.

That build had no proofs, so none of this counts as a recorded result. The script becomes one when guilds are part of the game.

## What the original does not do

We kept these and say so in the game where a player would notice.

- No enemy of an expedition has a list of drops, so rooms give no items.
- All four dungeons belong to the first tier, so the second and third can never be launched.
- The weekly wait stops a member from launching but not from joining.
- Expeditions add experience to the guild without raising its level. The next experience from anything else does that.
- A round against the clock forgets a taunt, and the threat it gave stays. A room resolved at once keeps both.
- Below a quarter of its health a boss changes its pattern every round when a room is resolved at once, and only once when it is not.
- Several effects change nothing in an expedition, among them attack buffs, life leech and armour piercing.
- An early start needs one member. The clock needs five.

## What differs here

Members act in the order in which they signed up, where the original leaves the order to its database. The snapshot of equipment lasts as long as the room and does not run out after two hours. The original stores stamina and mana in whole-number columns after a round. We drop the fraction there, and we have not observed what its database does with one. Two refusals that the original answers with a server error are ordinary refusals. Somebody without a guild who tries to launch is refused for the same reason, with status 403 instead of 400. The dialogs of the original are boxes to tick, and its switch for automatic rounds is left out because it needs a script. The game keeps 200 ended expeditions, 10,000 rounds and 98,304 lines of their logs. If nobody is left in the guild when an expedition ends, the guild receives nothing.

## Limits

The proofs cover formulas and decisions. They do not cover request handling, files or pages. All fights and characters here are made up, and no database of the original ran.
