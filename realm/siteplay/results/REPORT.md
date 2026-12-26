# A room fight that can stop after any round

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Rules](../src/lib.rt) · [One round](../src/round.rt) · [Saved record](../../app/src/site_log.rt) · [Actions](../../app/src/site_fight.rt)

## The save holds decisions, not results

The original keeps a fight by hand in Redis: health, pools, effects, enemies and logs after every round. The native save keeps what the character brought into the room and, for each round, the template step and the chosen target. Loading the game plays these decisions again with the same random words, so no saved result can disagree with its fight.

A damaged save is refused wherever a number contradicts the rest: the enemies of the room, the state of the site, the size of the chest bonus, the experience, the times and the number of revisions. Some numbers have nothing to contradict them, such as the health, the potions and the targets a fight began with. Changing one of those describes another fight that was possible, and the game opens it. Once a site is gone, its last report can only be checked against itself.

World events are a decision of the game, so they are saved too. A fight keeps the events of its first moment, at most three, and a loaded save builds its enemies from them again. The game accepts only events that can exist together in that zone.

The random words of a fight by hand are set aside when it starts. Other actions in between, such as a new quest, draw from later words. Abandoning a fight does not bring the same luck back.

Everything behind the new record is a complete save in the older format, with the older state of each site. The older checks still run on it unchanged. Then the new record replaces the state of the sites it has changed.

## Long fights

An automatic room stops after 100 rounds, a fight by hand after 1,000. The shared wear rules are proved for up to 500 hits at once, which five enemies land in about 120 rounds. An early version of this area refused the last round of such a fight, every time. Wear is now charged in portions of at most 500 hits. Each hit costs 0.03 durability, so the sum is the same as the original's single charge. A test plays a fight to round 1,000 while the player throws away the equipment and the potions it started with.

Each request loads the save, and that plays the open fight and the last reported one again from their first round, also for a page that shows neither. The fight and its report also list every round, so these two pages grow with the fight. The times for fights of up to 1,000 rounds are [below](#measured-cost).

## A world boss in the middle of a room

A character who has signed up for a world boss can be knocked out while a room is open. The original asks about recovery only when a room starts. The comparison ran its next round with such a character, and it was played as usual. Here the room waits at its round, its page shows the way to camp, and abandoning it stays possible. The [campaign of the Arena](../../checks/pvp_restart.py) plays this with a real boss and goes on with the same room after the recovery.

## What "by hand" means in the original

The button promises control over each round, but the route accepts only the action `template`. A click plays the next step of the active template. The player's choices are the target and the template. The native game keeps that.

## Compared with the original

The [comparison](../../checks/siteplay_replay.mjs) runs the pinned round resolver, both room services and their progress and lockout code with recording stand-ins for the database, Redis and the clock. It feeds the same draws to the native rules. For ten more requests, five about the 84 hours and five about the reserved random words, the driver itself states the expected answer.

| Recorded check | Coverage |
|---|---|
| [Equal answers](siteplay_replay.json) | 9,851, and 12 malformed requests that the native rules refuse |
| Rounds | 43,201, each with action, target, hits, damage, effects, potions, exact pools and draws |
| Enemies | 3,531 combinations of creature, trait and role |
| World events | 642 rooms, 229 of them with enemies that an event changes |
| Actions and enemy moves | all 50 actions, 53 enemy move labels, every condition met and unmet |
| Settled rooms | 4,795, with 71 in which enemies left during the fight |
| Altered copies | 21, all noticed by the comparison itself |
| [Played over HTTP](siteplay_restart.json) | 16 fights by hand with 121 rounds, each of these rounds in a new process, and 534 counted starts of the game, including some that it refused. Further refused starts and those around a kill are not counted |
| Killed during a round | At least once while the new file was written and at least once after it had replaced the old one |
| Damaged saves | 1,131 cut or changed saves refused, 59 changes that describe another possible fight opened and played on |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

Automatic rooms without a template also agree with the older native room rules.

The exact clauses cover the refusal order, price, lock, expiry, slot choice, target choice, hit chance, damage steps, defence, life leech, costs, refill, wear, the enemy pattern, the choice and the power of every enemy move, the end of a room and the reserved words. How these steps are put together into a round, the potion table and the names of effects are established by the comparison and tests, not by proof.

All 33 new deliberate faults were refused, 19 of them with a printed counterexample. For the other 14 the checker names the broken rule. Each was refused for the rule named beforehand, and a rewrite with the same meaning passed.

## Played over HTTP

The [campaign](../../checks/siteplay_restart.py) uses the forms a browser would send. Each round counted above runs in a new process, and page, file and turns have to agree before and after. Every third answer is lost on the way, and each round's old form is sent a second time.

In further trials the process is killed while the new file is being written, or right after it has replaced the old one. The next start uses the folder exactly as it was left. It finds the old or the new state, and a lost round played again gives the same file as an undisturbed one.

The random words are fixed, so every run plays the same fights. In the first 5 fights the character cleared 4 sites and was knocked out in 1.

Sites with two rooms are played by hand, automatically and in both mixtures. Only the automatic rooms count for the chest. A save from before this version with one of two rooms cleared opens unchanged and goes on with its second room.

A fight that starts under two world events keeps its stronger enemies after both events are over, also after a restart. Events that begin during a fight leave its enemies alone.

In the middle of a second room the campaign damages the save. It cuts the new record at each number and writes up to six wrong values in its place.

## Surprises in the original, kept

- A potion that cannot help is replaced by the step's other action. The round then pays twice and regenerates twice. If the replacement is Defend, it does not protect.
- Losing an automatic room keeps the enemies already beaten. Losing by hand brings back the ones beaten in that fight.
- The last enemy and the player can fall in the same round. By hand that pays the reward and also counts as a knockout. An automatic room is a plain victory.
- A shortage of turns is noticed only when a fight by hand ends.
- Resolving automatically or abandoning in the middle of a losing fight is a free way out.
- Potions are counted once, when the fight starts. Switching to a template with potions later brings none.
- Several talent effects do nothing in rooms. The guide names them.
- The screen says that decayed rooms lose the automatic bonus. The code never reads that flag.

## Different here, on purpose

- One fight by hand per character. The original route can hold several.
- A fight by hand ends as a defeat after 1,000 rounds and can use 255 different template steps. The original has no such limits.
- A refused start and a fight lost for missing turns leave no lock behind. The original can leave the player locked.
- After a knockout by a world boss the next round has to wait for the recovery. The original plays it.

## Measured cost

The Arena and the fights in sites were released together. They share one program, one build and one full check.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/482ceffbdf25785cfbc2c8ff68cedaa08b27af04) and its tests took 740.21 seconds with the existing compiler and cache and reached 13,367,072 KiB. Other builds shared the machine at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/9fd02f8a83dea8df16674a31368e4bc48f7025d9) took 20.34 seconds, mostly from the cache, and gave the same binary. All 999 tests across 61 targets passed, including 403 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 3,518,904-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1006 inputs and the three records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 53 parts and ran up to 4 at once. They finished in 3,299.54 seconds. Added together, the parts ran for 13,133.29 seconds. The largest process reached 2,509,420 KiB. Together they rejected all 642 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. An earlier run, on the [revision before](https://github.com/Clar17y/PocketRealm-Rattle/tree/205f31045ee03ec0cbdc988f713336942b92abbf), refused the same faults but stopped at a stored result of the room campaign that was out of date. The comparison of the binaries, the use of the cache, the other builds, the earlier run, the build used for the timings and their conditions, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/siteplay_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| First page after a start, 1 round before it (ms) | 20 | 1.3829 | 1.7048 | 1.4371 | 1.6386 |
| First page after a start, 10 rounds before it (ms) | 20 | 1.7552 | 2.5102 | 1.7884 | 1.9024 |
| First page after a start, 100 rounds before it (ms) | 20 | 5.2486 | 6.1911 | 4.9756 | 5.4909 |
| First page after a start, 998 rounds before it (ms) | 20 | 39.1287 | 45.2019 | 38.8844 | 40.7642 |
| Same page again, 1 round before it (ms) | 20 | 1.2789 | 1.4509 | 1.3370 | 1.5620 |
| Same page again, 10 rounds before it (ms) | 20 | 1.6440 | 2.3795 | 1.6036 | 1.7691 |
| Same page again, 100 rounds before it (ms) | 20 | 5.0053 | 5.5375 | 4.9736 | 5.6145 |
| Same page again, 998 rounds before it (ms) | 20 | 38.4331 | 39.2936 | 38.1707 | 49.0176 |
| Start page, 1 round before it (ms) | 20 | 1.8998 | 2.1993 | 1.8408 | 1.9625 |
| Start page, 10 rounds before it (ms) | 20 | 1.8729 | 2.4410 | 1.8069 | 2.0357 |
| Start page, 100 rounds before it (ms) | 20 | 1.9080 | 2.2255 | 1.9039 | 2.1501 |
| Start page, 998 rounds before it (ms) | 20 | 2.2296 | 2.7794 | 2.1979 | 2.5063 |
| Next round, 1 round before it (ms) | 20 | 3.3023 | 4.0130 | 3.1297 | 3.3233 |
| Next round, 10 rounds before it (ms) | 20 | 3.3421 | 3.5419 | 3.1309 | 3.3201 |
| Next round, 100 rounds before it (ms) | 20 | 3.7447 | 4.1271 | 3.4588 | 3.7298 |
| Next round, 998 rounds before it (ms) | 20 | 4.9687 | 5.1832 | 4.8113 | 5.1530 |
| Room fought at once (ms) | 20 | 3.5135 | 3.7628 | 3.4654 | 4.1069 |
| Its report of 100 rounds (ms) | 20 | 4.9557 | 5.2765 | 4.9572 | 6.9677 |
| Start page after 100 rounds (ms) | 20 | 1.8685 | 2.2482 | 1.9835 | 2.4243 |
| Last round by hand (ms) | 20 | 5.5185 | 5.8592 | 5.4278 | 5.8113 |
| Its report of 1,000 rounds (ms) | 20 | 37.0060 | 41.2405 | 40.2203 | 41.8765 |
| Start page after 1,000 rounds (ms) | 20 | 2.1561 | 2.4034 | 2.2956 | 2.9380 |

We took these times with a build of the revision before, which gave the same binary. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. A character who only defends has 1, 10, 100 or 998 rounds behind it. In each run the game starts 20 times with each of these saves, opens the fight twice and the start page once and plays one more round. The last six rows time the two longest fights, each with its report and the start page: the same room fought at once, which stops after 100 rounds, and round 1,000 by hand. These are local requests, one after another. They say nothing about a public server.

## Limits

The comparison calls the original services with stand-ins. It does not run their database, Redis or web page. Two recovery checks run side by side in the original, so which refusal wins there is a race. The native order is fixed. The deliberate faults change one rule at a time and do not cover mistakes in several places at once.

If a fight by hand is lost because turns are missing, its report in this build lists the potions used in the fight as consumed, although they are still in the bag. The release with the guilds corrects the report.
