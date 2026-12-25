# The boss round that starts with nobody online

Three supplied hunters had signed up against the Alpha Wolf, and nobody sent the game another request. The round started by itself within five seconds of its deadline. It also started in time while another player's unfinished request kept the server busy. A sign-up that arrived completely only after the round was refused and cost nothing. The [stress test](../../checks/boss_stress.py) plays these three rounds on the real clock and compares every saved file with the result of the original code.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Clock and sign-up](../src/lib.rt) · [Fight](../../bossfight/src/lib.rt) · [Rewards](../../bossloot/src/lib.rt) · [Shared record](../../app/src/bosses.rt) · [Page](../../app/src/boss_page.rt) · [Build record](build.json)

## What a fight costs

In our first [test game](../../checks/boss_restart.py), three supplied hunters with starter gear meet the Alpha Wolf. One fights with a sword at skill level 45, one with a bow at level 30, and a beginner has turns for only one round. Together they needed 37 rounds to bring down the Alpha Wolf, and 195 minutes passed between its arrival and the last blow. The archer fought in every round and paid 7,400 turns. All three received trophies.

The boss's maximum health is 300 for each player in the round in Deep Forest and 600 in Whispering Plains and Ancient Grove. A new Alpha Wolf is listed with 650 health, but against a single hunter in Deep Forest it fights with 300. It keeps its share of health when the number of players changes. The original divides before it multiplies, and in binary arithmetic that decides some halves: 55 of 600 health become 27 when the second player leaves, although half of 55 rounds to 28. A boss with very little health can even start a round at zero. The players still act, the boss does nothing, and the fight is won.

The Ancient Spirit heals 5% of its maximum health in every fourth round. In our fights that began with one, two, three and eight supplied players, the first heal undid all the damage they had done. A weak party can sign up again and again and never win.

The size of a player's contribution changes only the experience. Trophies, other items and the chance of a recipe are the same for everyone who took part in any round. A taunt draws the boss's attention for one round, although the action's own data says two, because only the threat it added is stored between rounds. We kept all of this.

## One decision, several files

A round with eight players can change eight characters and the shared fight. If the computer stopped in between, some players would have paid and others not. The game therefore first saves its decision in `encounters.save`, together with every character file it read. Then it writes the characters one by one, and the new state of the fight last. The next start calculates the result again from the saved decision and writes whatever is missing. The random numbers come from a seed in the same file, so the second calculation gives the same result.

In every test game with a single fight, we recreated the files that a stop would leave before, between and after these writes of each decision that changes a character, 357 times in all. Each time, the next start finished with exactly the expected files. The stress test also kills a running game at random moments, while eight players sign up at the same time, during a single sign-up and while a round is being resolved. It goes on until at least 36 kills have hit the gap between two files. An answered sign-up was never lost and no round happened twice. These tests stop the game, not the computer. We did not test a power failure. We did not test an update at such a moment either. A newer version can work out a different save from the same decision. If a character was already written and the newer version works out a different file for it, the game refuses to start. Otherwise it finishes the decision with its own result. If the game was stopped by force, start the old version once more before you update, so that it finishes what it began.

Every character file names the last boss decision that changed it. An older copy from before that decision therefore does not fit the shared record. We tried 2,827 sets of damaged or mismatched files, and the game refused to start with each of them. No file was repaired, ignored or overwritten. The files have no checksum, though. A copy from after the last boss decision is accepted, and so is a changed value that still makes sense, such as more gold.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Clock, sign-up and outcome](encounter_replay.json) | 583 rows including 90 refusals, 31 negative controls |
| [Rounds](bossfight_replay.json) | 189 rounds with 4,042 turns of members, all 50 template actions, 24 refusals, 15 negative controls |
| [Rewards](bossloot_replay.json) | 1,024 fights with 5,573 members, 46 recipes learned, 16 refusals, 14 negative controls |
| [Private parties](boss_restart.json) | 15 parties, 124 saved decisions with 84 rounds and 3 victories |
| [Interrupted saves](boss_restart.json) | 357 stops before, between and after the files of a decision |
| [Damaged files](boss_restart.json) | 2,827 sets of files in 13 groups, all refused |
| [Many at once](boss_stress.json) | 26 storms of requests from 8 players and at least 36 forced stops between two files |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

[The rules for the clock, sign-up and outcome](../../checks/encounter_replay.mjs), the [round](../../checks/bossfight_replay.mjs) and the [rewards](../../checks/bossloot_replay.mjs) are compared with the original one by one. Eight players with different weapons, talents and templates then fight through the real server.

For that, the [reference program](../../checks/boss-world.mjs) runs the original's own sign-up route and its registration, round, reward and scheduler services on rows in memory. A test script turns each of the original's answers into the files that the game should save and compares them after each request and restart. It also checks what each player sees. Five pairs of games differ only in something that concerns somebody else, such as another player's loot. A player whom it does not concern sees the same pages in both games.

The native game differs from the original on purpose in these points:

- A player who was knocked out elsewhere after signing up stays knocked out when the party loses. The original could leave that player recovering with health above zero.
- The original's database columns for stamina, mana and threat hold whole numbers, but its round code produces fractions such as 5.15 mana. We keep the fractions. We did not test what the original's database does with them.
- Each game draws from its own saved seed, in the original's order. The original can choose between two recipes of the same level by their random IDs. We use the order of the original's seed data.
- Players who took no part are told that they can't see health and threat. The original sends them zeros.
- A round waits while a fighter's save has no room for its result. The page says so, and the game tries again every minute. If only the automatic sign-up does not fit, the round goes ahead and that player is left out of the next one. The original stores its characters in a database without such a limit.
- Rounds and sign-ups also wait while the computer's clock is behind the last saved change to the fight or to one of its players. The original does not check this.
- The game keeps the last 100 fights, 1,000 rounds of each and the details of the latest rounds. The original keeps everything.

Guild experience, chat and push messages, the list of world events, the boss pages of the bestiary, the ranking by boss damage and the trophy exchange are not part of this release. The original also reports each sign-up to its quests and guild contracts, but only guild contracts ask for boss rounds.

Agents also played earlier builds of this release through its pages, the way a person would. These play tests are not among the recorded checks. A group of four took over a campaign from the previous release and explored until three of them knew Whispering Plains. The Alpha Wolf appeared there by itself after two waits of twelve hours. With worn-out weapons they fought 42 rounds before the boss beat them all. With new training weapons they won in round 142 and received their trophies. The Ancient Spirit was too strong for them. It healed all the damage they had done and beat them in round 29. The agents also killed the game 100 times in copies of this campaign, during an ordinary round, the winning round and a sign-up. After each restart nothing had been paid or granted twice.

Another agent played alone up to level 18. By then the save of its character was full, and the game refused even the way back to town. Expired sites took up about 70% of the 64 KiB. The original deletes such a site as soon as somebody looks at it. Now a save that would pass the limit loses the sites and gathering spots that time has emptied. With the next journey, the same save went from 65,534 to 12,741 bytes, and the player could travel again. The pages still list expired sites until then. In a later play test a save filled up all the same. Gathering spots that time had emptied stayed in it if their stored amount was above 80 units, as it often is outside Forest Edge. Now they go as well.

## Proof coverage

The compiler checks the named rules against the [frozen formulas](../specs/Lib.antt). They cover the deadlines, both cooldowns, the order of refusals at sign-up, renewal, the outcome, the boss's health and the number of trophies. In the [fight](../../bossfight/specs/Lib.antt) they cover the boss's four moves, the hit roll and damage of both sides, and how stamina and mana recover. In the [rewards](../../bossloot/specs/Lib.antt) they cover the score, the share and its limits, and the experience.

The frozen rule for the 200 turns is proved as well, but the game does not use that function. It charges a sign-up like every other action, and only the tests above check the amount. The function that plays a whole round has no proved rule either. Who acts, heals and is attacked, and in which order, rests on the comparison with the original. So do the choice of loot and recipes and the list of zones with a boss. Saving, restarting and the pages rest on the tests above. All 50 new deliberate faults were refused, 25 of them with at least one concrete example from the proof tool.

## Measured cost

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/25ed4ec00cbf71298048cc3388af52ecf40d145b) and its tests took 1,220.57 seconds with the existing compiler and cache and reached 8,061,052 KiB. Other builds were running on the same computer. An earlier build had failed because one test, a whole fight with all its saves, took longer than its 60 seconds, so each test now has 240. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/119d6f4473732625a657a7c8537f5fbcdf2e7d3f) took 200.84 seconds, mostly from the cache, and gave the same binary. All 752 tests across 54 targets passed, including 273 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 2,746,504-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 864 inputs and the records of all six comparisons and game runs above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 46 parts and ran up to 3 at once. They finished in 3,660.42 seconds. Added together, the parts ran for 10,916.06 seconds. The largest process reached 1,606,444 KiB. Together they rejected all 412 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The comparison of the two binaries, the use of the cache, the limit of 3 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/boss_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Page with ten rounds, 1 fighter (ms) | 20 | 0.4462 | 0.5148 | 0.4695 | 0.5109 |
| Page with ten rounds, 8 fighters (ms) | 160 | 0.4910 | 0.6931 | 0.4405 | 0.6286 |
| Page with ten rounds, 32 fighters (ms) | 640 | 0.6872 | 1.0273 | 0.6735 | 0.8968 |
| Paid sign-up, 1 fighter (ms) | 20 | 10.9343 | 12.8509 | 8.5945 | 9.5100 |
| Paid sign-up, 8 fighters (ms) | 160 | 10.9224 | 14.5807 | 9.2523 | 10.1815 |
| Paid sign-up, 32 fighters (ms) | 640 | 10.1232 | 179.0579 | 9.8362 | 11.5739 |
| Start that plays a round, 1 fighter (ms) | 20 | 12.9431 | 14.4780 | 10.3961 | 10.6096 |
| Start that plays a round, 8 fighters (ms) | 20 | 37.7993 | 47.1087 | 32.0932 | 33.7710 |
| Start that plays a round, 32 fighters (ms) | 20 | 148.2952 | 423.5408 | 103.8784 | 107.1343 |
| Start with nothing due, 1 fighter (ms) | 20 | 2.1471 | 2.3451 | 2.1493 | 2.3442 |
| Start with nothing due, 8 fighters (ms) | 20 | 2.9452 | 3.3389 | 2.7742 | 2.8463 |
| Start with nothing due, 32 fighters (ms) | 20 | 4.8559 | 5.5099 | 5.0272 | 5.2663 |

In each run, each of the 20 samples starts a fresh private game with ten finished rounds. Every fighter opens the boss page and signs up for the next round. Then the game starts a little later with that round due, and once more with nothing due. Both starts are measured from launching the program until it has printed its address and been stopped again. The party with one fighter has a second member who only watches. These are local requests, one after another. They say nothing about a public server. The first run began right after other work on the computer had ended. Some of its sign-ups and starts with 32 fighters took much longer than in the second run.
