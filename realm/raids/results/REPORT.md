# Five characters, one fight and a clock

Draft. The part about the running game still lacks its evidence.

A guild expedition is a fight that nobody has to watch. Up to 64 members sign up, and every two or three minutes a round takes their equipment, templates and potions as they are at that moment. A round can kill, clear a room, pay everyone, end the attempt or end the expedition. **All of that is one saved step.** In the original a crash between a round and what follows from it leaves the expedition without a next step.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Decisions](../src/lib.rt) · [One round](../../raidfight/src/lib.rt) · [Shared record](../../app/src/raid_store.rt) · [Coordinator](../../app/src/expeditions.rt)

## Two kernels

The crate `raids` holds every decision outside combat: launch, sign-up, early start, commands of officers, choice of a target, deadlines, wipes, tokens, prices, the theme and the rooms. The crate `raidfight` resolves one round for a real party, or a whole room at once. Neither knows what a guild is. Both use the kernels that earlier studies proved, for damage, hit chances, healing, pools, equipment, templates and the order of the rooms. No existing kernel changed. The [contract](../CONTRACT.md) lists for each original function what was already covered.

Every formula and every decision is proved against its rule. The loop over members and enemies is composed from proved parts, and the comparison with the original covers the composition.

## The same rounds as the original

The comparisons run the pinned TypeScript with its database, clock and random draws replaced. Expected values never come from the native program.

| Recorded check | Coverage |
|---|---|
| [Decisions and rooms](raid_replay.json) | 15,404 rows: launch, sign-up, commands, clocks, wipes, tokens, prices, layouts |
| [Rounds](raidfight_replay.json) | 13,292 cases with 20,428 rounds, 49,249 members and 171,705 log lines |
| Changed answers | 1,050 single changed words, all noticed |
| Deliberate faults | 27 in each crate, each refused by the clause it breaks |

The rounds use all fifty actions, every kind of potion, every enemy pattern, summoned enemies, stacked effects, event rooms and rooms resolved at once, with characters of all levels.

**The comparison found two faults that every proof had passed.** The game logged a hit score of zero where the original never goes below one. It also kept the taunt of a member who had fallen before the round, which let the enemies attack somebody else. Both rules were missing from our contract. A third gap was in the comparison itself: it did not look at fields that a line of the log leaves empty, so 225 changed words went unnoticed. It now requires them to be zero.

## What the original does not do

We kept these and say so in the game where a player would notice.

- No enemy of an expedition has a list of drops, so rooms give no items.
- No item carries the name of a shop entry. Every purchase is refused at the last check, and the tokens stay.
- All four dungeons belong to the first tier, so the second and third can never be launched.
- The weekly wait stops a member from launching but not from joining.
- A round against the clock forgets a taunt, and the threat it gave stays. A room resolved at once keeps both.
- Below a quarter of its health a boss changes its pattern every round when a room is resolved at once, and only once when it is not.
- Several effects change nothing in an expedition, among them attack buffs, life leech and armour piercing.
- An early start needs one member. The clock needs five.

## What differs here

Members act in the order in which they signed up, where the original leaves the order to its database. The snapshot of equipment lasts as long as the room and does not run out after two hours. The original stores stamina and mana in whole-number columns after a round. We drop the fraction there, and we have not observed what its database does with one. Two refusals that the original answers with a server error are ordinary refusals. The dialogs of the original are boxes to tick, and its switch for automatic rounds is left out because it needs a script. The game keeps 200 ended expeditions, 10,000 rounds and 98,304 lines of their logs. If nobody is left in the guild when an expedition ends, the guild receives nothing.

## Limits

The proofs cover formulas and decisions. They do not cover request handling, files or pages. The totals of a long expedition are not compared with the original beyond single rooms.
