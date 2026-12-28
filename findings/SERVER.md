# Appendix D: the online server

**The original's website runs unchanged on a server written in Rattle, on the original's own database tables. A browser played the same 87<!--=website_steps--> steps on both servers, and both passed the same 80<!--=website_checks--> checks of prices, rewards and balances. The Rattle server calls most of the machine-checked rules of the local game. What surrounds them, namely the database commands, the threads, the network and the order of saving, is tested and for the most part not proved. The proofs and the recordings missed faults that an evening in real browsers and random players found. Nobody has put the server online yet.**

The [overall report](README.md) describes the local game. The server is a second program. Its [own report](../online/server/REPORT.md) lists every check and every named difference, and a [guide](../realm/online/HOSTING.md) says how to host it.

## Can the original's website run on it?

Yes, in our tests. One program and one PostgreSQL database take the place of the original's web server, its worker threads and its Redis store.

- **What it answers.** It serves 246<!--=online_routes--> of the original's 278<!--=routes--> addresses, with the original's sign-in tokens, live messages and letters. The [other 32<!--=excluded_routes-->](../online/server/REPORT.md#limits-outside-those-observations) answer `404`: 30<!--=unserved_discord--> belong to Discord, one to the payment service, and one lists purchases for administrators. The website asks for none of them. There is no Discord bot, no payment and no push message.
- **Whose data.** The original's 87<!--=original_tables--> tables stay as they are. What the original kept in Redis stands in [private tables](../realm/online/app/src/sql/receipts.sql) beside them, and two of the original's tables get one more index each. So a host can [return to the original server](../realm/online/HOSTING.md#return-to-the-original), but the two must never run at the same time.
- **Many players at once.** Each action is one transaction that locks what it changes. Actions of the same player [wait for each other](../realm/online/works/CONTRACT.md), those of others go on.
- **A connection that breaks while saving.** Each action that changes something leaves a receipt in the same transaction. If the database's answer gets lost, the server [looks for the receipt](../realm/online/desk/CONTRACT.md) instead of guessing.
- **Time without visitors.** Boss rounds, expeditions, roulette, events and the weekly crowns [go on by the server's own clock](../realm/online/README.md#periodic-work), also after a restart.

**Step by step.** The run with the 87<!--=website_steps--> steps used [an earlier build](../online/server/results/website-sample.json) that had skipped the proofs.

**For an evening.** Twelve players and an administrator then played for 55<!--=evening_minutes--> minutes in real browsers. A program pressed the buttons, no real people took part. They sent 62,216<!--=evening_requests--> requests, and 5,755<!--=evening_changes--> of them changed something. Meanwhile we restarted the server three times, paused the database twice and broke the connections of some players. After each part we compared the pages with the tables. In these comparisons we found nothing lost, no request that counted twice and nothing that the wrong player got. This was a build from before [the repairs below](#what-the-proofs-and-the-recordings-missed). The [numbers of the evening](../online/server/REPORT.md#an-evening-in-the-browser) are published, its logs are not. Later the same twelve players played another 62<!--=evening_two_minutes--> minutes on the released program, with 55,510<!--=evening_two_requests--> requests, two restarts and one pause of the database. Again we found nothing lost, doubled or given to the wrong player. The logs of that evening are unpublished, too.

## What is proved, and what is only tested?

The server has 59<!--=server_crates--> packages with 38,969<!--=server_code_lines--> lines of Rattle and 75<!--=server_clauses--> [clauses](README.md#1-what-the-compiler-guarantees-and-what-it-does-not) of its own, which are statements that the compiler checks. For the rules of the game it calls 50<!--=server_rule_crates--> of the local game's 75<!--=game_crates--> rule packages. They hold 1,850<!--=server_rule_clauses--> clauses.

| Part | What stands behind it |
|---|---|
| Rules of the game in the packages that it calls: costs, hits, rewards, limits | Proved one by one, as in [the local game](README.md#1-what-the-compiler-guarantees-and-what-it-does-not). |
| The gear in fights with monsters and between heroes | The two packages for these fights are [built once more](../realm/online/shared/hand/CONTRACT.md), with four functions replaced that did not fit the online game. Their statements and proofs stay the same. The four new functions have tests and no clause. |
| What the other packages decide in the local game, for example [rankings](../realm/online/parts/awards/src/leaderboard.rt), [salvage](../realm/online/parts/goods/src/salvage.rt) and [chat](../realm/online/parts/people/src/chat.rt) | Done again by the server's own code or by the database, with few clauses. The proofs of the local game say nothing about it. |
| Which waiting action starts next | [Proved](../realm/online/desk/src/lib.rt): the first one that shares no player with a running or an older waiting action. |
| What happens after a failure | [Proved](../realm/online/desk/src/lib.rt), as long as the database answers truly: a player hears "saved" only if it is saved, and an action starts again only if nothing of it is. |
| Single calculations, such as the time that gives turns, the room in a bag and the limits of a letter | Proved, one function at a time. |
| Reading requests, guild pages, world events and more | No clause. 35<!--=server_bare_crates--> packages with 11,388<!--=server_bare_lines--> lines have none. |
| Database commands, locks, threads, live delivery, the clock | Outside every clause. Tried with a real PostgreSQL. |
| The client for PostgreSQL and encrypted connections | Written by others: [73<!--=foreign_files--> files](../realm/foreign/openrattle/README.md) with 32,101<!--=foreign_lines--> lines. Their own proofs are switched off in our build. Two independent automated reviews reported no backdoor, and no person read every line. |
| Agreement with the original | Compared on recordings and with random players, never proved. |

Of the server's own lines 36,755<!--=server_unproved_lines--> are in the [safety-checked dialect](README.md#1-what-the-compiler-guarantees-and-what-it-does-not) that the application of the local game uses too. There the compiler checks the stated conditions of every rule that is called, but not that the result is right or that the work ends.

In the last full check 38<!--=server_test_targets--> test programs passed, and both server programs were byte for byte the ones that the proof tool had accepted, without an unproved assumption.

## What did each check find?

| Check | What it found | Where it stands |
|---|---|---|
| Proofs and unit tests | We have no record of a fault that they found in a finished part of the server. Nobody counted what they stopped while a part was being written. Most of the server states nothing that a proof could refuse. | [Clauses by package](AREAS.md) |
| Recorded suites: the [recorded original](../online/reference/README.md) as the judge | [Lists in the wrong order](https://github.com/Clar17y/PocketRealm-Rattle/commit/fdb6652e88ce732e508118e9e2ba00e8a557b9a3), [missing fields](https://github.com/Clar17y/PocketRealm-Rattle/commit/c00d4189b513e73ef17dc843a24faea77838f16c), and administrators' orders that [answered `404`](https://github.com/Clar17y/PocketRealm-Rattle/commit/72a18b9a40ddb422fdbf0238ede0edba24d8679f). They also showed that the original's database driver [keeps only 16<!--=stored_digits--> significant digits](https://github.com/Clar17y/PocketRealm-Rattle/commit/3de0cb0d6c4485bbd8091ce3a510fa2625d7a5a2) of a number in the history of a fight. | [Fights](../realm/online/parts/battle/CONTRACT.md) |
| Independent automated readers of the code | Faults that cost players a victory, blocked a whole season or kept everybody else out, see below. | The trials named below, and [one of the repairs](https://github.com/Clar17y/PocketRealm-Rattle/commit/4cac7bb2eb5a36461672ecbd1771952358da28be) |
| Storms: up to 200<!--=storm_players_many--> simulated players act at once while the server is killed twice | In one run 54<!--=storm_busy_explorations--> explorations and 32<!--=storm_busy_bets--> bets were refused as "busy". At that time all explorations shared one queue, and all bets another. The checks of the database found nothing wrong. The same run passed when it was repeated, and again after both queues had been changed. | [Storm record](../realm/online/trial/STORM.md) |
| Deliberate faults | Nothing wrong in the server, which is not their purpose. They show that the checks notice: 75<!--=server_proof_faults--> changes were refused at the named clause, and 25<!--=server_runtime_faults--> faults in the running server or its data were seen. | [Server report](../online/server/REPORT.md#trials-and-faults) |
| The original's website, step by step in a real browser | [Eight addresses](https://github.com/Clar17y/PocketRealm-Rattle/commit/bb1f93db4f543e8a480fb6b21394eefef6e51dda) that the website asks for were missing, and so were the letters for a new or forgotten password. Some answers had their fields in another order. | [Recordings of the eight](../online/reference/verification/README.md), [letters](../realm/online/mail/CONTRACT.md), [order of fields](../realm/online/trial/order.py) |
| An evening in real browsers | Two kinds of fights that ended with an error, see below. It also showed [what each server does worse](#what-did-each-server-do-worse) when something goes wrong around it. | [Server report](../online/server/REPORT.md#what-each-method-found) |
| Random players | About twenty faults. Most were small: a word in a log, the order of a list, which of two refusals comes first. One ended every fight of a hero with certain gear, see below. | About half of them in the [server report](../online/server/REPORT.md#what-each-method-found) |
| The original's own unit tests, compared with our source by automated readers | 54<!--=unit_differences--> small differences that every other check had missed, see below. | [List with reasons](../online/original_tests/README.md) |
| Following the hosting guide step by step on an empty database | The guide missed steps. With the rights that it listed, [the first start always stopped](https://github.com/Clar17y/PocketRealm-Rattle/commit/cfb4329bcd4f49b28df3adaaa780298adda000ee). The original's migration tool [accepts any certificate](../realm/online/HOSTING.md#roles-and-tables) unless it is told not to. | [Guide](../realm/online/HOSTING.md) |

**What the readers found.** Each of these has a trial of its own today:

- Whoever defeated a monster that had healed a little since the last fight got an error, and [the victory was lost](../realm/online/trial/battle.py). The recordings could not show it. Their clock stands still, so nothing heals.
- A piece of gear that had rolled the same bonus twice [ended every fight of its wearer](../realm/online/trial/gear.py) with an error.
- A season with some hundred characters [could never be merged](../realm/online/trial/office.py) into the permanent world, because all of them had to fit into one transaction with a time limit.
- All expeditions that were due were played in one transaction, and so were all world bosses. [If one failed](../realm/online/trial/rounds.py), none was saved.
- One signed-in player, or one address without an account, [could keep everybody else out](../realm/online/trial/door.py).
- An administrator who had lost the role [kept it](../realm/online/trial/check.py) until the token ran out.
- Enemies stood in the wrong order as soon as a room held an elite one. No recording had such a room, so [the suite `ranks`](../online/reference/cases/ranks.mjs) was made for it.

Before the release independent automated readers went through the last changes once more. They found no fault of the program, but gaps and unclear sentences in the texts, and a test that could not fail for the fault it names. All of that is repaired.

**The original's own tests.** The original has 2,402<!--=unit_tests_read--> unit tests for the parts that this server covers. They call the original's functions directly, so they can't run against another server. Automated readers compared each of them with our source, [only by reading](../online/original_tests/README.md). For 2,024<!--=unit_tests_same--> tests our server does what they expect. Most of the others expect something that a contract already names as different, or test a part that this server doesn't need. But some led to 54<!--=unit_differences--> small differences that nobody had noticed, although the server had passed every proof, every recording and 180<!--=walks_all--> random walks. 30<!--=unit_differences_better--> of them are better in the original. A player can meet 15<!--=unit_differences_played--> in normal play. The rest need unusual rows in the database, a statement that the database refuses or an odd request, or they show only in the host's logs and statistics.

**How random players work.** A random player is a program. The dice and the original's last answer decide what it asks for next. We [recorded 180<!--=walks_all--> such walks](../online/server/REPORT.md#random-steps) with the original, 49,529<!--=walks_steps--> steps in all, and sent the same requests to our server after its repair. In 95<!--=walks_equal--> walks every step was the same. In the others 717<!--=walks_differing--> steps differed. They showed one more fault, an extra field in the saved record of a wound, and it is repaired now. For every other difference a contract of the server names the reason. For the guilds alone we made 38<!--=walks_guilds--> more walks. Three of them had no difference, and the others differed for reasons of the same kinds.

The [published recordings](../online/reference/README.md#random-walks) hold 10<!--=walks_published--> of all these walks. We chose them because they have no difference, so they do not show how often a walk differs. One of them follows a fixed list and throws no dice. Beside them stand 4<!--=found_suites--> suites with the shortest steps to faults that are repaired. The other recordings and all logs of the walks are unpublished.

**What a storm can miss.** Later a storm with only 40<!--=storm_players--> players failed again: two of 1,740<!--=storm_failed_requests--> requests, both for the page of an expedition, were refused as busy. The [same storm repeated](../online/server/REPORT.md#trials-and-faults) passed. Both answers came after a little more than three seconds. That fits the time limit for a lock on a round that somebody else is playing. [Since this repair](https://github.com/Clar17y/PocketRealm-Rattle/commit/e8a8c4b7a365665116aac76ccc8c424924cf333f) such a page shows what is saved instead. In the last full check both storms passed: 40<!--=storm_players--> players sent 2,980<!--=storm_requests--> requests and 200<!--=storm_players_many--> players 9,848<!--=storm_requests_many-->. None was refused as busy. A storm that passes says little about such rare refusals.

### What the proofs and the recordings missed

A version with all the faults of this section had passed every proof and all 57<!--=suites_before_walks--> suites of recordings. Then came the evening and the random players, and after them about two dozen repairs. Most were for small things. Three faults had more weight, because they made fights impossible. Boss rounds and expeditions were not affected.

- **A reward that carries bonuses.** A random player wore one. Nineteen pieces of gear are rewards for five thousand kills. The rule of the forge says which pieces can carry rolled bonuses, and it leaves these out. The proof holds the code to that. In the local game it is right, because a new roll needs a second copy and [nobody can get one](../realm/gifts/CONTRACT.md). Online it is wrong. A season can bring the second copy, and an administrator can give such a piece away with bonuses. The fights looked up each worn piece through this rule. So [the fights of the wearer](https://github.com/Clar17y/PocketRealm-Rattle/commit/ac66d5c80ec37e98d7e49c44471997210708d4eb) ended with an error, and so did an attack on the wearer in the Arena.
- **A weapon above the hero's skill.** The evening had one. The original asks for the skill [when the weapon is put on](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/equipmentService.ts#L186). The local game asks in every fight, which nobody notices as long as a skill only grows. But an administrator can lower it. Then [the fights with this weapon](https://github.com/Clar17y/PocketRealm-Rattle/commit/4122b713785d546e3b5e0bb7ec1e4924d7c4ef7a) ended with an error, also for whoever challenged this hero. No clause and no recording spoke of this case.
- **A site with monsters of two zones.** The evening had this one, too. Our code looked for each monster of a site in the zone of that site. That is right for every site that a player finds. An administrator can fill a site with a whole family, and some families live in several zones. [Such a site could not be fought](https://github.com/Clar17y/PocketRealm-Rattle/commit/a0e07c0ef50d355c888fe40e0b1791d1469ca804). Nobody had thought of recording one.

**What we learn from it.** A proof shows that the code does what the statement says. It does not show that the statement is true of the game. In the first case the wrong assumption stood in the proved statement itself, so the proof confirmed it. A recording holds what somebody thought of, and nobody had thought of these three cases. A random player needs no such idea, because the original itself judges every step. It has a limit, too: it reaches only what its moves reach. A database that stands still and a wheel that nobody watches are not among them. The evening had both.

### What did each server do worse?

We played the evening on both servers and tried single accidents on both, such as two officers who press the same button. On the original the evening was shorter, with 16<!--=evening_minutes_original--> minutes. So the table shows what can happen, not how often. Where a cell has no link, the evidence stands only in our unpublished logs.

| What happens | Original | Rattle server |
|---|---|---|
| The database stands still for ten seconds while people play | In one of two evenings the server ended itself. [Nothing catches the error](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts#L310) when somebody changes the zone or loads the page at that moment. Where the game was hosted, [the host starts it again](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/instrument.ts#L53). | It went on. Six reading requests got an error, the others were answered late. |
| Nobody looks at the roulette wheel in the ten seconds after a round | [The stakes are never paid](../realm/online/parts/office/CONTRACT.md#the-wheel). This happened to two of ten rounds. | The clock pays every round. All thirty-nine were paid. |
| Two officers buy the same guild upgrade at once | Both pay for one upgrade. | One pays, and the other reads that it is active. |
| Somebody wins against a person in the Arena | The victory is saved, but the player [reads an error](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L257). | The player sees the fight. |
| A fight in one of the three cases above | It takes place. | It ended with an error. This is repaired. |
| Small things: a word in a log, the order of a list, which of two refusals comes first | The original is the measure. | About twenty were different. They are repaired. |
| A hero has spent more than 160<!--=attribute_limit--> attribute points, which only an administrator can bring about | The hero plays on. | The administrator's order is refused. A hero who comes with so many from a database of the original [gets an error in the zones, in rooms and against players](../realm/online/parts/hero/CONTRACT.md#recording-differences-on-the-integrated-server). The check before the move names such heroes. This stays. |
| Somebody clicks twice on one button | The website locks a button until the answer comes. In single trials this stopped the second click on more buttons than on our server. | The answer comes sooner, so the second click [counts on more buttons](../realm/online/app/CONTRACT.md). This stays. During the evenings 19<!--=second_clicks_counted_server--> of 282<!--=second_clicks_server--> second clicks counted on ours and 17<!--=second_clicks_counted_original--> of 98<!--=second_clicks_original--> on the original. |
| The answer to a click is lost on its way | The browser sends the click again, and both can count. | The same. The website gives its requests no number, so no server can recognise the second one. |

## Where does it differ from the original?

The comparison sends the recorded requests to our server and compares answers, changed rows and live messages with those of the original. In the last full check 5,637<!--=server_steps_equal--> of 5,715<!--=server_steps--> steps were the same. All others are named: the [list](../online/server/differences.json) has 1,016<!--=server_fields--> fields at 78<!--=server_steps_changed--> steps, each with its reason. At four places chance decides which of two right orders comes, so a run can have one of these steps more or less. Any other difference fails the check.

**Changed on purpose:**

- **It waits instead of giving up.** In 26<!--=server_waits--> of these steps another program kept changing a player's turns. The original refused the action. The server [waits until it is its turn](../realm/online/parts/battle/CONTRACT.md#rooms) and does what was asked.
- **Two requests at the same moment count one after the other.** The original [can be paid twice for one room, or let a guild spend more than it owns](../online/reference/FINDINGS.md#concurrency).
- **What was saved is reported as saved.** The original answers [with an error](../online/reference/FINDINGS.md#writes-despite-failure) after a victory in the Arena and after a guild has chosen its specialization, although both are stored.
- **Every round of roulette is paid**, [also when nobody watches](../realm/online/parts/office/CONTRACT.md#the-wheel).
- **Seasons do not depend on visitors.** The ranks at the end of a season [are stored](../realm/online/parts/office/CONTRACT.md#comparison-limits) even if nobody had opened a ranking. The zones, recipes and bosses of a new season show at once, in the original sometimes only a day later.
- **Guild bonuses end with the membership.** In the original somebody who has left keeps them [for up to 90<!--=guild_bonus_seconds--> seconds](../realm/online/shared/tax/CONTRACT.md#bonuses-and-roles).
- **News of a zone reach only who is there.** The original [also sends them](../realm/online/parts/people/CONTRACT.md#recording-differences) to pages whose player has left.
- **The log of an expedition names each action.** The original [takes all names from the first fighter](../realm/online/parts/rounds/CONTRACT.md#boundaries-and-known-differences).
- **Searches take `%`, `_` and `\` as plain characters**, for [items](../realm/online/parts/goods/CONTRACT.md#checks-and-comparison-boundaries) and [guilds](../realm/online/parts/hall/CONTRACT.md#differences-from-the-recordings).
- **An answer never shows an item of somebody else.** The original [has a gap there](../realm/online/parts/goods/CONTRACT.md#inventory-and-trade).
- **Some requests get another answer.** Practice [needs a hero with health](../realm/online/parts/battle/CONTRACT.md#plans-and-practice). An unknown address for administrators [answers `404` to everybody](../realm/online/app/CONTRACT.md). An absurdly high page number gives an empty page, in the original an error.
- **A broken entry in Redis stops nothing**, because there is no Redis.

**Left to chance on both.** Where a list has no order, or two rows carry the same time, [the database decides](../realm/online/app/CONTRACT.md). This holds for a bag, for the members of a guild and for [the fighters of a boss round](../realm/online/parts/rounds/CONTRACT.md#boundaries-and-known-differences), and so also for who gets which loot.

**Kept on purpose**, because the comparison needs the same answers:

- Whoever sends a gift with a letter pays the postage, and [the gift is ignored](../online/reference/FINDINGS.md#mail-and-sparring).
- **A long-lived sign-in token also works as a short-lived one, for 30<!--=refresh_token_days--> days, even after a logout or a new password.** A link for a new password stays valid for up to an hour after a change of the address or the password. Whoever hosts the server [should know both](../realm/online/HOSTING.md#weaknesses-kept-from-the-original).
- A fight by hand is lost if the turns do not suffice after the last blow. [The original](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteManualCombat.ts#L516) ends the fight before it asks for them.
- While a guild has an expedition, [the website](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/useGameController.ts#L893) lets none of its members travel or explore, also those who stay at home.

**Limits of its own.** One process serves one world. A boss round takes at most 64<!--=boss_fighters--> fighters. A ranking can be 60<!--=ranking_seconds--> seconds old. Answers are not compressed. If the process dies, letters that were waiting to be sent are lost. The [server report](../online/server/REPORT.md#limits-outside-those-observations) has the rest.

## How many people can play at once?

On every size of machine that we tried, the Rattle server bore more people than the original. Both servers ran one after the other on the same computer and the same system, with the same data, and got the same requests.

| Machine for the server | Original | Rattle server |
|---|---:|---:|
| Half a processor, 512<!--=small_machine_mb--> MB | 100<!--=people_original_half--> | 1,200<!--=people_server_half--> or more |
| One processor, 2<!--=larger_machine_gb--> GB | 400<!--=people_original_one--> | 2,400<!--=people_server_one--> or more |
| The whole computer | 1,500<!--=people_original_whole--> | 3,000<!--=people_server_whole--> or more |

The table shows the largest crowd for which almost every request was answered, and nineteen of twenty within half a second, in both of two runs. "Or more" means that nobody tried a larger one. The [measurement](../online/reference/measurements/README.md#how-many-people-a-server-can-bear) tried only a few sizes. The next larger crowds, with 200<!--=people_failed_half-->, 800<!--=people_failed_one--> and 2,000<!--=people_failed_whole--> people, were too much for the original. So its true limits lie between these numbers and those in the table.

- **It compares two servers on one computer and promises nothing for another.** Everybody clicked about every five seconds. [That pace is an assumption](../online/reference/measurements/README.md#what-the-people-do), and nobody has measured it with real players.
- **Part of the difference comes from another design and not from the language.** The original gives journeys and explorations to at most four worker threads. It [refuses them](../online/reference/measurements/README.md#repeat-the-comparison) when more than 64<!--=waiting_limit--> wait or when one has waited for two seconds. On the two smaller machines every request that failed in the next larger crowd was such a refusal. The Rattle server lets up to 2,048<!--=waiting_limit_server--> actions wait instead, and it needs no Redis. Nobody has measured how much of the difference comes from what.
- **We did not measure the original on Alpine Linux for this table.** It [had been hosted on Debian](../online/reference/measurements/README.md#the-system-under-the-servers), and Ubuntu, which we used for both servers, has the same C library. Our recordings of the original come from Alpine, which has another one. There the original is much slower, so the comparison would have been unfair to it. With 500<!--=alpine_people--> people on the whole computer, nineteen of twenty answers came within 2,128<!--=alpine_ms--> ms on Alpine and within 55<!--=ubuntu_ms--> ms on Ubuntu. On Alpine it also refused up to 10<!--=alpine_failed_percent-->% of the requests, on Ubuntu 0<!--=ubuntu_failed_percent-->%. A likely cause is how Alpine's library hands out memory: all threads of a program share one lock for it. The samples that point to this lock are unpublished.
- For 100<!--=people_original_half--> people on half a processor, half of the answers came from the Rattle server within 3.4<!--=crowd_ms_server--> ms and from the original within 6.4<!--=crowd_ms_original--> ms. The Rattle server needed 3<!--=crowd_cpu_server-->% of one processor and 11<!--=crowd_mib_server--> MiB for them, the original with its Redis 27<!--=crowd_cpu_original-->% and 149<!--=crowd_mib_original--> MiB.
- PostgreSQL, Redis and the simulated people always had the whole computer. The Rattle server got [more connections](../realm/online/HOSTING.md#how-big-a-machine) than it takes without a setting. We measured its version for the laboratory, built from [these sources](https://github.com/Clar17y/PocketRealm-Rattle/commit/d5ff6c615c3f454e72ea28fcbad5265699b6005b). It runs no periodic jobs, while the original ran its own. Nobody has measured [what these jobs cost](../online/reference/measurements/README.md#what-still-differs).
- The distance to the database matters. A boss round with 40<!--=boss_round_fighters--> fighters sends [300<!--=boss_round_statements--> database commands](../realm/online/HOSTING.md#database-distance) one after the other.
- Large rankings take time. In the [last full check](../online/server/REPORT.md#trials-and-faults) the first summary took 17.1<!--=ranking_ms_small--> ms with 1,000<!--=ranking_characters_small--> characters and 237.5<!--=ranking_ms_large--> ms with 20,000<!--=ranking_characters_large-->. The weekly evaluation of 20,000<!--=ranking_week_characters--> characters took up to 5.052<!--=ranking_week_s--> seconds, and longer while somebody kept asking for rankings. The server [keeps a finished ranking](../realm/online/parts/awards/CONTRACT.md#kept-rankings) for a while, so that not every visitor causes this work.

### Where the Rattle server is slower

In [another measurement](../online/reference/measurements/README.md#how-much-work-a-server-gets-done) 1,000<!--=hurry_players--> players never paused. Each sent the next request as soon as the last one was answered. The Rattle server did more work: 1,058<!--=hurry_answers_s_server--> good answers per second, where the original gave 427<!--=hurry_answers_s_original--> and refused 15<!--=hurry_failed_percent_original-->% of the requests. But a typical answer of the Rattle server took 600<!--=hurry_ms_server--> ms and one of the original 211<!--=hurry_ms_original--> ms. We also compared the time within which nineteen of twenty answers came. It was longer on the Rattle server for 5<!--=hurry_routes_slower_disk--> of 10<!--=hurry_routes--> kinds of requests, and for 9<!--=hurry_routes_slower_memory--> of them when the database kept its data in memory. With a hundred players or fewer the typical answer of the Rattle server was the quicker one. We think that the reason for the long waits is the single queue in which all requests to the Rattle server stand, so that a short one waits behind long ones. [No measurement tests that](../online/reference/measurements/README.md#where-the-rattle-server-is-slower). In this test PostgreSQL also had more work with each request of the Rattle server.

## What did it cost?

| Written for the server | Lines |
|---|---:|
| The server itself, without tests | 38,969<!--=server_code_lines--> |
| Its tests in Rattle | 3,771<!--=server_test_lines--> |
| Its rules, and proofs that were written out | 153<!--=server_spec_lines--> and 181<!--=server_proof_lines--> |
| Trials, comparison and release check in Python | 15,982<!--=server_driver_lines--> |
| [Libraries](../online/base/REPORT.md) for it, most of them released before | 3,787<!--=online_code_lines-->, with 902<!--=online_spec_lines--> of rules and 1,749<!--=online_proof_lines--> of proofs |
| Taken over from others: the database client with its encryption | 32,101<!--=foreign_lines--> |

The server is nearly as large as the application of the local game with its 40,350<!--=app_code_lines--> lines, although it has no pages.

**Time.** The first commit in [the server's folder](https://github.com/Clar17y/PocketRealm-Rattle/commits/main/realm/online) is from `2026-12-26 16:36` UTC, the last one before its release from `2026-12-28 12:36`. That is elapsed time with several automated workers side by side. The recordings of the original and most libraries existed before. Nobody measured the effort.

**Machine.** One proof [can take](../scripts/verify-server.sh) 12<!--=proof_threads--> threads and 20<!--=proof_gib--> GiB of memory. A build with all proofs and tests from an empty folder [took](../online/server/REPORT.md#what-the-checks-establish) 40<!--=build_minutes--> minutes on an earlier commit. That commit went through the complete check from nothing, with all trials, the replay and the deliberate faults, in a little more than two hours. A build of it in another folder gave the same two programs, byte for byte. The logs of both builds are unpublished. The released program has 10.0<!--=program_mib--> MiB.

## What remains unproved, untested or outside?

- **Unproved:** that an action takes every lock it needs, that its database commands do what the rule has decided, that the threads never block each other for good, and that a live message reaches the right person. Trials cover chosen cases of each. Also that a proved statement fits the online game, as the first case above shows.
- **Trusted without proof:** the database client of others. An error in it could break any of the guarantees above.
- **Never tried:** real people, real telephones, browsers other than Edge, more than thirteen players in browsers at once, expeditions above the first tier in a browser, an encrypted connection to a browser, a rented machine and the services Render, Neon and Vercel, a real mail service, and a world with the data of years.
- **Not compared:** writes that cancel each other within one step, and whatever happens after the lab has stopped looking. The replay runs [without the clock jobs](../online/server/REPORT.md#what-the-checks-establish), which have trials of their own.
- **Outside:** the Discord bot, payments and push messages.
