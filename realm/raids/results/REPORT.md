# The expedition shop refuses every purchase

Guild expeditions pay their members in tokens, and a shop offers 15 pieces of equipment for them. None can be bought. A purchase looks for an item template with the name of the piece, and none of the 15 names occurs anywhere else in the pinned source. When every other check has passed, the original answers with a server error: "expedition shop items must be seeded". The private game keeps this rule. Its shop page says so, and a refused purchase costs nothing.

*Draft. It describes a local build that has not been released or measured.*

[Player guide](../README.md) · [Guilds](../../guilds/results/REPORT.md) · [Contract](../CONTRACT.md) · [Decisions](../src/lib.rt) · [One round](../../raidfight/src/lib.rt) · [Shared record](../../app/src/raid_store.rt) · [Coordinator](../../app/src/expeditions.rt)

## A fight that nobody has to watch

Up to 64 members sign up, and every two or three minutes a round takes their templates and potions as they are at that moment. A round can kill, clear a room, pay everyone, end the attempt or end the expedition. **All of that is one saved step.** In the original a crash between a round and what follows from it leaves the expedition without a next step.

One step can concern everybody. When an expedition ends, the campaigns of all who signed up change, and their guild gets experience and an entry in its history. The game first writes the shared record of the expeditions, with the unfinished step and all those campaigns as they were. Then it writes each campaign, and at last the finished record. What the guild gains or pays travels in the campaign of one member, as [every guild act](../../guilds/results/REPORT.md) does. If the game stops on the way, the next start works out the same step again and finishes it. It accepts each file only as it was before or after the step.

The crate `raids` holds every decision outside combat: launch, sign-up, early start, orders of officers, choice of a target, deadlines, wipes, tokens, prices, the theme and the rooms. The crate `raidfight` resolves one round for a real party, or a whole room at once. Neither knows what a guild is. Both use the kernels that earlier studies proved, for damage, hit chances, healing, pools, equipment, templates and the order of the rooms. No existing kernel changed. The [contract](../CONTRACT.md) lists for each original function what was already covered.

The decisions outside combat are proved against their rules, and so are the amounts of damage, healing, pools and bonuses in a round. For an enemy attack the proofs cover the score of one member and the first highest score in a list. The comparison checks that scores follow party order and that the attack reaches the corresponding member. A step that was just played is never due again at the same moment, so a stopped clock pays nothing twice. The rest of a round is compared with the original but not proved: conditions, whom a member hits, how threat grows, when a taunt ends, the strongest potion, cures and the order of it all. Whether the application calls the rules in the right place is not proved either. The checks below observe it.

## What was compared

The comparisons run the pinned TypeScript with its database, clock and random draws replaced. Expected values never come from the native program. For single rounds we wrote the code around the original's resolver ourselves: what a member brings, the loop of a room resolved at once, and what is stored after a round. The whole expeditions below use the original's own services for this.

| Recorded check | Coverage |
|---|---|
| [Decisions and rooms](raid_replay.json) | 15,404 rows, of which 6,528 are amounts regained at rest and 3,042 are layouts. The others are launch, sign-up, orders, clocks, wipes, tokens and prices |
| [Rounds](raidfight_replay.json) | 13,160 cases with 20,294 rounds, 48,934 members and 170,304 log lines |
| [Changed answers](raidfight_replay.json) | 1,149 single changed words, all noticed |
| [Whole expeditions](raid_campaign.json) | 14 expeditions of two guilds, 10 of them until their end, with 268 rounds in all, compared 354 times with the tables of the original services |
| [Members on the move](raid_campaign.json) | 12 times somebody left, joined or got another rank, or a guild was disbanded |
| [Refused orders](raid_campaign.json) | 256 orders for 23 reasons, the same as in the original |
| [Interrupted orders](raid_campaign.json) | 41 starts from before, between and after the files of a decision |
| [Changed records](raid_campaign.json) | 750 single changed bits, all noticed |
| [Combat kits](raid_campaign.json) | 5 invalid kit flags, all rejected |
| [Action names](raid_campaign.json) | 343 action labels given their usual names before comparison |
| [Private games](raid_restart.json) | Pages, pictures, refusals and the shop, and 5 interrupted decisions, the last one a recall |
| [Locked orders](raid_restart.json) | 14 orders outside a running expedition, all refused to its members |
| [Damaged files](raid_restart.json) | 33 sets of damaged or foreign files, all refused |

The rounds use all fifty actions, every kind of potion, every enemy pattern, summoned enemies, stacked effects, event rooms and rooms resolved at once, with skills of 1, 30, about 90 and 100 and eight sets of attributes.

We changed 55 single places in the two crates, 27 in `raids` and 28 in `raidfight`. The compiler refused every change at the rule we had named for it.

**The comparison found two faults that every proof had passed.** The game logged a hit score of zero where the original never goes below one. It also kept the taunt of a member who had fallen before the round, which let the enemies attack somebody else. Both rules were missing from our contract. A third gap was in the comparison itself: it did not look at fields that a line of the log leaves empty, so 225 changed words went unnoticed. It now requires them to be zero.

## Whole expeditions beside the original

A [second script](../../checks/raid-world.mjs) lets the original's own services play whole expeditions in memory: sign-ups, the timer, rounds, instant rooms, wipes, rewards and lockouts. The [campaign](../../checks/raid_campaign.py) gives the native game the same orders over HTTP and stops it in the middle of many of them. After each order it reads the game's files. It holds every field of the shared record, every entry of the logs, and every member's turns, potions, tokens and waiting times against the original's tables.

Two guilds play at the same time. 2 ended with a victory, 3 with a third wipe, 2 because an officer called them back and 3 for lack of members. Members leave, change guilds and get other ranks on the way. Somebody who joins the other guild fights on and can be on two expeditions at once.

The first difference that this comparison showed was a fault of ours. The original stores only the rounds of an instant room and drops those of the rooms before it, and the game had kept them. It now does the same.

The original looks up action names in the first fighter’s list. If a later fighter uses an action missing from that list, the log can say “power strike” where the game says “Power Strike”. The comparison gives those labels their usual names before comparing the log and counts each change in `keys`. It also changes a combat kit flag from 1 to 3 to check that the reader rejects it.

The campaign also asks for what is not allowed, and compares the reason. After the last expedition it changes single bits of the finished record. The comparison noticed each of them.

The restart campaign tries an old launch confirmation after its owner changes guilds. Neither treasury changes. It also tries all 15 purchases with enough tokens outside town. Each returns HTTP 400, as in the original, and costs nothing.

A running expedition keeps its members from fights, rooms, journeys, gathering, crafting, forging, training and the Arena. The original asks for this in each of these services, except for rooms. A check of the running game restarts it during an expedition, sends every such order for one member and finds all of them refused. The others can still attack this member, and a friend can still ask for a spar.

## What the original does not do

We kept these and say so in the game where a player would notice.

- No enemy of an expedition has a list of drops, so rooms give no items.
- All four dungeons belong to the first tier, so the second and third can never be launched.
- The weekly wait stops a member from launching but not from joining.
- Expeditions add experience to the guild without raising its level. The next experience from anything else does that.
- A round against the clock forgets a taunt, and the threat it gave stays. A room resolved at once keeps both.
- Below a quarter of its health a boss changes its pattern every round when a room is resolved at once, and only once when it is not.
- Several effects change nothing in an expedition, among them attack buffs, life leech and armour piercing. Regeneration costs its 30 mana and heals nobody.
- Evasion raises a member's stamina at sign-up but not in the rooms. There the original looks for a skill of that name, and no such skill exists.
- An early start needs one member. The clock needs five.
- A member of a running expedition can still fight a world boss.

## What differs here

The original stops members of a running expedition from entering the rooms of a site only on its page. Here the order itself is refused, but a fight that was already open can be finished. Its members read above their characters' pages that they are on an expedition. The original shows this on the screens of the locked actions, and to the whole guild. Members act in the order in which they signed up, where the original leaves the order to its database. The snapshot of equipment lasts as long as the room and does not run out after two hours. The original stores stamina and mana in whole-number columns after a round. We drop the fraction there, and we have not observed what its database does with one. Two refusals that the original answers with a server error are ordinary refusals. Somebody who signs up for the expedition of another guild is refused for the same reason, with status 403 instead of 400. The dialogs of the original are boxes to tick, and its switch for automatic rounds is left out because it needs a script. The game keeps 200 ended expeditions, 10,000 rounds and 98,304 lines of their logs. If nobody is left in the guild when an expedition ends, the guild receives nothing.

A save file has a limit, and the original has none. A full save refuses a launch and a sign-up, but it never stops the others. The steps of an expedition may use two KiB more, and so may a defeat or a victory at a [world boss](../../encounters/README.md), because a member can fight there during an expedition. Together they add less, as a test computes from the fields of a save. What the guild gains needs a member's save that can be read and has room. Without one the expedition goes on and the guild gets nothing. At a world boss, the game tries the fighters of each guild in sign-up order until one can carry its ten experience. If none can, the terminal reports it. The game refuses a change to automatic sign-up if there is no room for the contract entry.

A launch confirmation belongs to the guild on its page. On restart a pending launch or sign-up must still meet the original rules for that guild at the time of the order. A place needs a matching payment count and a theme must belong to its tier. The 200 most recent finishes stay in launch order, so even a long expedition that ends today keeps its 18 hour pause.

An officer’s order applies only to the status, attempt, room and round shown. A standing participant can still use either target form in a later round of that room and attempt, even after leaving the guild. A room clear forgets the enemy and keeps the chosen ally.

## Limits

The proofs cover the rules named above. They do not cover a whole round, request handling, files or pages. All fights and characters here are made up, and no database of the original ran.

A step that ends an expedition writes one file for each member who signed up, one after the other, and each must reach the disk before the next. Nobody else is served until that is done. The [benchmark](../../checks/raid_bench.py) measures this for 5, 16 and 64 members with a shared record that is as full as it can get. Its timings have not been recorded.
