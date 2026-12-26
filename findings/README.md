# What the port of PocketRealm to Rattle has shown so far

**A large part of the game now runs as one native program whose game rules are machine-checked. The mistakes that reached a finished build were found by other means: comparison with the original, test games, review and play.**

PocketRealm is a role-playing game for the browser, written in TypeScript with a database behind it. Rattle is a programming language whose compiler refuses to build a function unless it can prove the statements written next to it. This project rebuilds the game in Rattle, area by area, and checks each area against [one fixed revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) of the original.

After 33<!--=releases--> releases the program has playable features in 26<!--=areas_playable--> of the original's 27<!--=areas--> screen areas, for one player or a small invited group on one computer. Releases were compared with the original, attacked with deliberate faults, played over HTTP and, later, reviewed by a reader who had not written the code. Each of those methods caught errors that the others had missed. There is no fair speed comparison of the whole game with the original, and nobody measured the effort the port took.

The latest release covered here is World bosses. The sources already contain the next one, with accounts, a casino, a trophy exchange and zone events. Its builds, timings and full check are not recorded yet, so it counts in the figures about sources and in none about releases. In these sources the rule packages carry 1,916<!--=game_clauses--> statements that the compiler has to prove. The application around them has 27,772<!--=app_code_lines--> lines without its tests. They answer requests, build pages and decide which rule to call and what to save, and they carry 0<!--=app_clauses-->.

[Every release and package, from the records](AREAS.md) · [What was found in the original game](ORIGINAL.md) · [Which method found what, and where reports and records differ](METHODS.md) · [Play the game](../realm/README.md) · [Progress by screen](../realm/PROGRESS.md)

Every number written in digits comes from the build and timing records, from the sources or from the page that measured it. [One script](figures.py) collects them. A [test](test_figures.py) fails when a number here has no source or no longer matches it. New releases and packages are found without a change to the script.

```sh
python3 -B findings/figures.py
python3 -B -m unittest discover -s findings
```

## 1. What the compiler guarantees, and what it does not

A **clause** is a named statement after a function, such as "a refused spend leaves the balance unchanged". The compiler proves each clause for every input that meets the function's stated conditions. It also proves that the function always returns, that no addition or multiplication overflows and that no list is read outside its bounds. The reports state that no release enabled an unproved assumption. All of this rests on the [compiler's own stated trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

| Part of the repository | Packages | Clauses | Code lines | Rule lines | Proof lines | Test lines |
|---|---:|---:|---:|---:|---:|---:|
| Rule packages of the game (`realm/`) | 63<!--=game_crates--> | 1,916<!--=game_clauses--> | 26,134<!--=game_code_lines--> | 2,974<!--=game_spec_lines--> | 829<!--=game_proof_lines--> | 14,903<!--=game_test_lines--> |
| The application (`realm/app`) | 1<!--=app_crates--> | 0<!--=app_clauses--> | 27,772<!--=app_code_lines--> | 0<!--=app_spec_lines--> | 12<!--=app_proof_lines--> | 16,848<!--=app_test_lines--> |
| Earlier studies of single engine rules | 48<!--=engine_crates--> | 1,893<!--=engine_clauses--> | 13,916<!--=engine_code_lines--> | 4,254<!--=engine_spec_lines--> | 915<!--=engine_proof_lines--> | 18,796<!--=engine_test_lines--> |

Rule lines define what a clause refers to. Proof lines are steps that the compiler did not find by itself. [Appendix A](AREAS.md#game-packages-under-realm) gives the count for each package. Two of the game packages have no clause at all: the [HTTP reader](../realm/http/src/lib.rt) and the [file storage](../realm/save/src/lib.rt).

The application is different. Its root file selects a dialect of Rattle that the [first release report](../realm/results/REPORT.md#what-is-proved) describes as safety-checked only: no proof of correct results or of termination. It must still prove the stated conditions of every rule it calls. It states no clause of its own.

A clause says that a function matches a rule that the authors wrote down. It does not say that this rule is the original game's rule. That link comes only from comparisons. One early study proved [a potion rule](../boss/results/REPORT.md) and then failed 183<!--=potion_rounds--> rounds against the game. Another proved [a power calculation](../accuracy/results/REPORT.md) that changed 24<!--=hit_chances--> hit chances.

**Parts with no clause.** Rattle compiles these too, but only tests, comparisons and play check them:

- Sockets, HTTP parsing, sessions, cookies and form tokens.
- Files: the save format, its reader, the lock, the write and recovery after an interruption.
- The clock. Time is an argument to every rule.
- All page text and layout. The largest file of the application has 3,588<!--=largest_app_file_lines--> lines and does nothing else.
- The order of steps: which rules run, when, and what is saved afterwards.
- The choice of actions: which button leads to which rule, and whether an event reaches quests and achievements.
- A whole round against a world boss, an enemy that several players fight together. The hit roll, damage and health are proved one by one. Who acts, heals and is attacked, and in which order, is not.

Some packages state their own gaps. In Rankings the score, the order of two players and one player's position are proved, but not the functions that [assemble the board](../realm/standings/results/REPORT.md#proof-coverage). In World bosses the price of a sign-up is proved, but the game [does not use that function](../realm/encounters/results/REPORT.md#proof-coverage).

## 2. Which method found which mistakes

Six methods were used across the releases. [Appendix C](METHODS.md) lists the cases with links. The pattern is consistent.

| Method | What it is | Typical catch that the others missed |
|---|---|---|
| Proof | The compiler checks every clause. | Overflow, out-of-range reads and missing conditions in new code, before any test ran. |
| Comparison | The pinned TypeScript and the native code get the same inputs and random draws. | Rules that were proved but wrong: 207<!--=room_fights--> room fights differed because a "Venomous" rat uses spider abilities. |
| Deliberate faults | A rule is broken on purpose. The build must fail at the named clause. | Clauses too weak to notice an error, and wrong expectations about what the proof tool reports. |
| Test games over HTTP | Real requests against the program, with restarts, forced stops and damaged files. | A valid win refused with an error, a long-idle save whose page hid every form, a replaced file that was accepted as unchanged. |
| Review | A reader who did not write the code. | Two faults in Mail after every check had passed. A test that could not fail. |
| Play | A person or an agent uses the pages like a player, partly in a real browser at phone width. | A security header that broke form submissions. A character page that crashed after an earned point. |

Four observations follow from the cases.

- **Proofs moved errors, they did not remove them.** In the 32<!--=releases_with_fault_counts--> releases that count them, 728<!--=faults_added--> deliberate faults were added and all were refused, 484<!--=witnesses_added--> with a concrete counterexample. The last full check refused 784<!--=faults_refused_last-->. Yet in the cases the reports describe, the errors that reached a finished build were in clause-free code, in a test or in the rule text itself.
- **Comparison is the only link to the original.** It found errors in the port and in the comparison itself. In Rooms its first version sorted the results back into storage order and hid a real difference.
- **Late methods found the costly errors.** Mail could refuse a letter the browser had accepted, because a browser counts a line break once and sends it as two characters. Every form also revealed when other players wrote mail. Both were found by [review after all checks passed](../realm/mail/results/REPORT.md#two-faults-that-every-check-had-passed).
- **Stops are tested, not proved.** A round against a world boss can change every fighter's file and the shared record of the fight. The [tests](../realm/encounters/results/REPORT.md#one-decision-several-files) recreated 357<!--=boss_stops--> states that a stop could leave before, between and after those writes, and every restart finished with exactly the expected files. They also killed the running game until 36<!--=boss_kills--> kills had hit such a gap. No answered sign-up was lost and no round happened twice.

## 3. Bugs and surprises in the original game

[Appendix B](ORIGINAL.md) lists 72<!--=findings--> findings, each with a link to the line in the original: 29<!--=mistakes--> mistakes, 22<!--=surprises--> surprises that may be intended, and 21<!--=text_differences--> places where the game's wiki or a help text says something else. The port keeps the original behaviour in most cases and says so. Examples:

| Finding in the original | Port |
|---|---|
| 9<!--=effects_idle_group--> of 25<!--=effects_in_group--> combat effects change nothing in encounter sites (small dungeons) and expeditions (raids of a guild), and 20<!--=effects_idle_boss--> of 23<!--=effects_in_boss--> change nothing against a world boss. Players pay for them in stamina, mana or potions. | Keeps this for world bosses. Its sites use only the basic attack |
| 30<!--=passive_talents--> of 68<!--=talents--> talents promise a bonus that no code applies. | Keeps the costs, labels the bonuses as previews |
| A round of roulette is paid only if somebody looks at the table within ten seconds after its end. Otherwise the stakes are gone. | **Changes**: every player's own file settles the bets |
| A finished quest can still be claimed after its deadline. | **Changes**: checks the date first |
| A site whose last enemies decay pays no chest, although the wiki promises one. | Keeps |
| A new free account is stored with 86,400<!--=new_account_turns--> turns and shown 64,800<!--=free_turn_limit--> at the first look. | Keeps |
| A fight can be won at zero health, and the chest still opens. | Keeps |

These are findings about one pinned revision, read in the code or run with made-up data. Nobody tried them on the live service. One finding of an earlier version was wrong: a limit on old timestamps is the port's own, not the original's.

## 4. What it cost

All figures are for one build machine and builds that reuse earlier results.

| Measure | First release | Latest release |
|---|---:|---:|
| Native tests in the whole game | 33<!--=native_tests_first--> | 1,145<!--=native_tests_last--> |
| Source files that the build record lists | 84<!--=sources_first--> | 1,082<!--=sources_last--> |
| Size of the program | 369<!--=binary_kib_first--> KiB | 4,260<!--=binary_kib_last--> KiB |
| Longest successful build command | 28<!--=build_s_first--> s | 667<!--=build_s_last--> s |
| Highest build memory | 1.6<!--=build_peak_gib_first--> GiB | 16.9<!--=build_peak_gib_last--> GiB |
| Memory of the running server | 500<!--=server_peak_kib_first--> KiB | 2,872<!--=server_peak_kib_last--> KiB in Rankings. World bosses did not record it |

The program grew 11.5<!--=binary_growth--> times. The application is compiled as one whole program, and build memory grew with it. One test, a whole boss fight with all its saves, no longer finished within 60<!--=test_limit_s_before--> seconds, so the limit is now 240<!--=test_limit_s-->.

The first report gives under two minutes for the full check of everything, in its text only. The check took 21<!--=check_minutes_first--> minutes when first recorded and 121<!--=check_minutes_longest--> minutes by the Quests release. It was later split into parts that run side by side: 70<!--=check_minutes_last--> minutes of waiting for 274<!--=check_summed_minutes_last--> minutes of summed work. [Running faults in parallel](../proofbatch/README.md) had earlier cut one set from 368<!--=fault_set_s_before--> to 133<!--=fault_set_s_after--> seconds.

The native unit tests have 31,751<!--=native_test_lines--> lines. The drivers that compare with the original and play campaigns have 71,135<!--=driver_lines--> lines of Python and JavaScript, more than the native game without its tests. Rule text is small: 2,974<!--=game_spec_lines--> lines. Proof text is smaller still, because the compiler finds most proofs by itself. 41<!--=packages_proved_alone--> of the 61<!--=packages_with_clauses--> packages with clauses needed no proof text at all, 16<!--=packages_with_loop_facts--> needed only facts about their loops, and 4<!--=packages_with_hand_proofs--> needed proofs written by hand.

**Not measured.**

- Human effort, and the effort and cost of the automated workers that wrote most of the code. Reports give some overlapping elapsed times and say that these are no productivity figure.
- Builds from nothing. Only the compiler has one on record. It took 3<!--=compiler_hours--> h 24<!--=compiler_minutes--> min.
- The cost of following a changing original. It was pinned throughout.

## 5. Speed

**For the whole game there is no fair comparison.** No release timed the original service on the same requests. Most reports say so themselves.

What exists are times of the native game alone, with one client on the same computer. Across releases the slowest kind of request had a median near 3.3<!--=slowest_request_ms_median--> ms. These are the requests that save. The quickest read took about 0.25<!--=fastest_request_ms_low--> ms. The runs do not separate the cost of the file write from the rest. The slowest kind of all, a paid sign-up for a boss fight, took 358.9<!--=slowest_request_ms_high--> ms. Starting the program takes longer when a boss round is due, because it plays that round first: 12.9<!--=boss_start_ms_one--> ms with one fighter and 148.3<!--=boss_start_ms_most--> ms with 32<!--=boss_most_fighters-->.

Fair comparisons exist only for single calculations in the earlier studies, with the same inputs in each language:

- The [first 28<!--=workloads--> workloads](../evidence/README.md) gave 56<!--=workload_comparisons--> comparisons. After a warm-up, Rattle had a lower median than the same calculation in JavaScript in 56<!--=rattle_beats_node--> of them. Rust beat Rattle in 39<!--=rust_beats_rattle-->.
- In 28<!--=later_comparisons--> comparisons with [larger workloads](../synthesis/RESULTS.md), Rattle beat JavaScript in 14<!--=later_rattle_beats_node--> and lost 14<!--=later_node_beats_rattle-->. Rust beat Rattle in 26<!--=later_rust_beats_rattle-->.
- A Rattle calculator [behind the original service](../turnbridge/results/REPORT.md), in a process of its own, made the service far slower. The median over twenty service scenarios was 29.91<!--=bridge_rattle_ms--> ms instead of 0.449<!--=bridge_original_ms--> ms.

The timings say nothing about many players at once, a network, a database, a browser, or the deployed game. They do not show that the port is faster for a player.

## 6. What was hard, and what a production service would need

**Hard in Rattle.** Every list access, every addition and every conversion to a smaller number type needs a proof, in tests too. Early builds of most areas therefore failed on test code. Large functions made proofs slow, so the rule became many small functions. Exact agreement with JavaScript numbers took care: rounding order, the sign of zero and the power function each needed a correction or a study of its own. The proof tool often refuses a fault without giving an example. In several releases the expected output had to be corrected, not the clause.

**Worked around.**

- No database. Each character is one file of at most 64<!--=save_kib--> KiB, replaced whole under a lock. A [nearly full file can refuse even a removal](../realm/pack/results/REPORT.md). A character of level 18<!--=full_save_level--> [could no longer go back to town](../realm/encounters/results/REPORT.md#how-we-tested-this), until the game learned to drop sites that time has emptied. A boss round waits while a fighter's file has no room.
- No transactions across files. The game first saves what it has decided, then writes the files one by one, and finishes at the next start if it was stopped. A paid letter works that way, and so does a boss round.
- One request at a time. The server handles connections in sequence. In this release only world bosses act without a request: a boss appears and its rounds start by themselves. In the tests a round began within five seconds of its time, also while another request was unfinished.
- Each random call of the original maps onto one step of a seeded generator, so both sides can be given the same draws.
- Group play uses invitations and sessions that live in memory on one computer. A server that another member runs on the same computer [can receive a session cookie](../realm/friends/results/REPORT.md).

**Needed for many players.** Storage with real transactions and no size ceiling. Concurrent requests, and then proofs or tests about interleaving, which nothing here addresses. Public identity, passwords, recovery and transport security. Background jobs, real-time messages and operating tools. Clauses, or at least systematic fault tests, for storage and for the order of steps, where the escaped errors were. A way to follow changes in the original.

## 7. What remains unproved, untested or outside

- **Outside the port:** 1<!--=areas_outside--> of 27<!--=areas--> screen areas: the arena, guilds with their expeditions, administration, and until the next release the casino, the trophy exchange and the settings. Of the world events only the bosses exist so far. Chat, seasons, public accounts and operations are missing too. World bosses have no messages, no ranking by damage and no guild experience. The [handler index](../appmap/HANDLERS.md) lists all 278<!--=routes--> routes of the original.
- **Unproved:** every part that [has no clause](#1-what-the-compiler-guarantees-and-what-it-does-not). Agreement with the original is tested on chosen inputs, never proved.
- **Untested:** power loss and failing disks. Several machines on one save directory. More than 8<!--=boss_players_at_once--> players sending requests at the same moment. Real browsers beyond short sessions, several of which [left no record](METHODS.md#where-reports-and-records-differ). Long games from a new character: many cases start from characters that we supplied.
- **Not protected:** save files have no checksum. The game [refused all 2,827<!--=boss_damaged_sets--> damaged or mismatched sets](../realm/encounters/results/REPORT.md#one-decision-several-files) of boss files that we tried, but accepts a changed value that still makes sense, such as more gold.
- **Uncertain:** whether the listed surprises exist in the deployed game, and how much of this result depends on the people and tools that did the work.

## What a team should take from it

1. Write the rule in plain words and commit it before the code. The areas did, and later corrections to a rule are separate commits.
2. Treat a proof as a check of the code against your rule, and budget separately for checking the rule against reality.
3. Put the most testing where there are no clauses: storage, ordering and pages.
4. Break each rule on purpose and demand the named failure. It is cheap and it finds weak clauses.
5. Keep an independent review and a real browser session at the end. They found what a green build had hidden.
6. Record every figure you publish. The figures here that could not be recomputed are listed in [Appendix C](METHODS.md#where-reports-and-records-differ).
