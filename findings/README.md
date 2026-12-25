# What the port of PocketRealm to Rattle has shown so far

**A large part of the game now runs as one native program whose game rules are machine-checked, and the proofs were not what found most of the mistakes.** After 30<!--=releases--> releases the program has playable features in 22 of the original's 27 screen areas for one player or a small invited group on one computer. Its rule packages carry 1,569<!--=game_clauses--> proved statements. The 31,891<!--=app_code_lines--> lines that read requests, write files, build pages and decide which rule to call carry 0<!--=app_clauses-->. Releases were also compared with the original TypeScript, attacked with deliberate faults, played over HTTP and, later, reviewed by a reader who had not written the code. Each of those methods caught errors the others had passed. There is no fair speed comparison of the whole game with the original, and no measurement of the effort the port took.

This report covers the repository as of the World bosses release. The sources already contain the next one, with accounts, a casino, a trophy exchange and zone events. Its builds, timings and full check are not recorded yet, so it counts in the figures for sources and in none for releases. Rattle is a programming language whose compiler refuses to build a function unless it can prove the statements written next to it. The original game is a TypeScript web service with a database, pinned at [one revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31).

[Every release and package, from the records](AREAS.md) · [What was found in the original game](ORIGINAL.md) · [Which method found what, and where reports and records differ](METHODS.md) · [Play the game](../realm/README.md) · [Progress by screen](../realm/PROGRESS.md)

Numbers in this report are recomputed from the build and timing records and from the sources by [one script](figures.py). A [test](test_figures.py) fails when a number here stops matching. The script finds releases and packages by itself, so a new area changes these figures once its records are added.

```sh
python3 -B findings/figures.py
python3 -B -m unittest discover -s findings
```

## 1. What the compiler guarantees, and what it does not

A **clause** is a named statement after a function, such as "a refused spend leaves the balance unchanged". The compiler proves each clause for every input that meets the function's stated conditions. It also proves that the function always returns, that no addition or multiplication overflows and that no list is read outside its bounds. The reports state that no release enabled an unproved assumption. All of this rests on the [compiler's own stated trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

| Part of the repository | Packages | Clauses | Code lines | Rule lines | Proof lines |
|---|---:|---:|---:|---:|---:|
| Rule packages of the game (`realm/`) | 56<!--=game_crates--> | 1,569<!--=game_clauses--> | 21,114<!--=game_code_lines--> | 1,861<!--=game_spec_lines--> | 715<!--=game_proof_lines--> |
| The application (`realm/app`) | 1 | 0<!--=app_clauses--> | 31,891<!--=app_code_lines--> | 0 | 12<!--=app_proof_lines--> |
| Earlier studies of single engine rules | 48<!--=engine_crates--> | 1,893<!--=engine_clauses--> | 14,050<!--=engine_code_lines--> | 4,254<!--=engine_spec_lines--> | 915<!--=engine_proof_lines--> |

[Appendix A](AREAS.md#game-packages-under-realm) gives the count for each package. Two of the game packages have no clause at all: the [HTTP reader](../realm/http/src/lib.rt) and the [file storage](../realm/save/src/lib.rt).

The application is different. Its root file selects a dialect of Rattle that the [first release report](../realm/results/REPORT.md#what-is-proved) describes as safety-checked only: no proof of correct results or of termination. It must still prove the stated conditions of every rule it calls. It states no clause of its own.

A clause says that a function matches a mathematical rule that the authors wrote. It does not say that the rule is the original game's rule. That link comes only from comparisons. One engine study proved a potion rule and then [failed 183 rounds](../boss/results/REPORT.md) against the game. Another proved a power calculation that [changed 24 hit chances](../accuracy/results/REPORT.md).

**Parts with no clause.** The following are compiled by Rattle but checked only by tests, comparisons and play:

- Sockets, HTTP parsing, sessions, cookies and form tokens.
- Files: the save format, its reader, the lock, the write and recovery after an interruption.
- The clock. Time is an argument to every rule.
- All page text and layout. The largest file, the page renderer, has 5,430<!--=largest_app_file_lines--> lines.
- Orchestration: which rules run, in which order, and what is saved afterwards.
- Choice of actions: which button leads to which rule, and whether an event reaches quests and achievements.

Some packages state their own gaps. In Rankings the score, the order of two players and one player's position are proved. The functions that [assemble the board](../realm/standings/results/REPORT.md#proof-coverage) are not.

## 2. Which method found which mistakes

Six methods were used across the releases. [Appendix C](METHODS.md) lists the cases with links. The pattern is consistent.

| Method | What it is | Typical catch that the others missed |
|---|---|---|
| Proof | The compiler checks every clause. | Overflow, out-of-range reads and missing conditions in new code, before any test ran. |
| Comparison | The pinned TypeScript and the native code get the same inputs and random draws. | Rules that were proved but wrong: 207 room fights differed because a "Venomous" rat uses spider abilities. |
| Deliberate faults | A rule is broken on purpose. The build must fail at the named clause. | Clauses too weak to notice an error, and wrong expectations about what the solver reports. |
| HTTP campaigns | Real requests against the program, with restarts and damaged files. | A valid win refused with an error, a long-idle save whose page hid every form, a replaced file that was accepted as unchanged. |
| Review | A reader who did not write the code. | Two faults in Mail after every check had passed. A test that could not fail. |
| Play in a browser | A person-like session at phone width. | A security header that broke form submissions. A character page that crashed after an earned point. |

Three observations follow from the cases.

- **Proofs moved errors, they did not remove them.** In the 24<!--=releases_with_fault_counts--> releases that count them, 354<!--=faults_added--> deliberate faults were added and all were refused, 255<!--=witnesses_added--> with a concrete counterexample. The last full check refused 412<!--=faults_refused_last-->. Yet in the cases the reports describe, the errors that reached a finished build were in clause-free code, in a test or in the rule text itself.
- **Comparison is the only link to the original.** It found errors in the port and in its own fixtures. In Rooms the first fixture sorted results back into storage order and hid a real difference.
- **Late methods found the costly errors.** Mail could refuse a letter the browser had accepted, because a browser counts a line break once and sends it as two characters. Every form also revealed when other players wrote mail. Both were found by [review after all checks passed](../realm/mail/results/REPORT.md#two-faults-that-every-check-had-passed).

## 3. Bugs and surprises in the original game

[Appendix B](ORIGINAL.md) lists 72 findings, each with a link to the line in the original: 29 mistakes, 22 surprises that may be intended, and 21 places where the game's wiki or a help text says something else. The port keeps the original behaviour in most cases and says so. Examples:

| Finding in the original | Port |
|---|---|
| 9<!--=effects_idle_group--> of 25<!--=effects_in_group--> combat effects change nothing in encounter sites and expeditions, and 20<!--=effects_idle_boss--> of 23<!--=effects_in_boss--> change nothing against a world boss. Players pay for them in stamina, mana or potions. | Keeps this for world bosses. Its sites use only the basic attack |
| 30<!--=passive_talents--> of 68<!--=talents--> talents promise a bonus that no code applies. | Keeps the costs, labels the bonuses as previews |
| A round of roulette is paid only if somebody looks at the table within ten seconds after its end. Otherwise the stakes are gone. | **Changes**: every player's own file settles the bets |
| A finished quest can still be claimed after its deadline. | **Changes**: checks the date first |
| A site whose last enemies decay pays no chest, although the wiki promises one. | Keeps |
| A new free account is stored with 86,400 turns and shown 64,800 at the first look. | Keeps |
| A fight can be won at zero health, and the chest still opens. | Keeps |

These are findings about one pinned revision, read in the code or run with made-up data. Nobody tried them on the live service. One finding of an earlier version was wrong: a limit on old timestamps is the port's own, not the original's.

## 4. What it cost

All figures are for one build machine and builds that reuse earlier results.

| Measure | First release | Latest release |
|---|---:|---:|
| Native tests in the whole game | 33<!--=native_tests_first--> | 752<!--=native_tests_last--> |
| Source files bound to the build by hash | 84<!--=sources_first--> | 864<!--=sources_last--> |
| Size of the program | 369<!--=binary_kib_first--> KiB | 2,682<!--=binary_kib_last--> KiB |
| Longest successful build command | 28<!--=build_s_first--> s | 1,221<!--=build_s_last--> s |
| Highest build memory | 1.6<!--=build_peak_gib_first--> GiB | 7.7<!--=build_peak_gib_max--> GiB |
| Memory of the running server | 500<!--=server_peak_kib_first--> KiB | 2,872<!--=server_peak_kib_last--> KiB |

The program grew 7.3<!--=binary_growth--> times. The application is compiled as one whole program, and build memory grew with it. The longest build on record took 1,221<!--=build_s_longest--> seconds. The first report gives under two minutes for the full check of everything, in its text only. The check took 21<!--=check_minutes_first--> minutes when first recorded and 121<!--=check_minutes_longest--> minutes by the Quests release. It was later split into parts that run side by side: 61<!--=check_minutes_last--> minutes of waiting for 182<!--=check_summed_minutes_last--> minutes of summed work. [Running faults in parallel](../proofbatch/README.md) had earlier cut one set from 368 to 133 seconds.

The rule packages have 12,510<!--=game_test_lines--> lines of unit tests. The drivers that compare with the original and play campaigns have 60,606<!--=driver_lines--> lines of Python and JavaScript, more than the native game itself. Rule text is small: 1,861<!--=game_spec_lines--> lines. Proof text is smaller still: most clauses are proved by the default tactic without a hand-written step.

**Not measured.** Human effort. The effort and cost of the automated workers that wrote most of the code; reports give some overlapping elapsed times and say they are not a productivity figure. Clean builds from nothing. Building the compiler itself took 3 h 24 min once. The cost of keeping the port in step with a changing original, since the original was pinned throughout.

## 5. Speed

**For the whole game there is no fair comparison.** No release timed the original service on the same requests. Most reports say so themselves.

What exists is the native game alone, on loopback with one client. Across releases the slowest kind of request had a median near 3.2<!--=slowest_request_ms_median--> ms. These are the requests that save. The quickest read took about 0.25<!--=fastest_request_ms_low--> ms. The runs do not separate the cost of the file write from the rest. The slowest kind of all, a paid sign-up for a boss fight, took 10.9<!--=slowest_request_ms_high--> ms.

Fair comparisons exist only for isolated calculations in the earlier engine studies, with the same inputs in each language:

- Over the [first 28 workloads](../evidence/README.md), Rattle had a lower warm median than numeric Node in all 56 comparisons. Conventional Rust beat Rattle in 39.
- Over [14 later, larger workloads](../synthesis/RESULTS.md), Rattle and Node each won 14 of 28. Rust was fastest in 26.
- Putting a Rattle calculator [behind the original service](../turnbridge/results/REPORT.md) through a separate process made 20 service scenarios take 29.910 ms instead of 0.449 ms.

The timings say nothing about many players at once, a network, a database, a browser, or the deployed game. They do not show that the port is faster for a player.

## 6. What was hard, and what a production service would need

**Hard in Rattle.** Every index, addition and narrowing conversion needs a proof, in tests too, so early builds of most areas failed on test code. Large functions made proofs slow. The working rule became many small functions. Exact agreement with JavaScript numbers took care: rounding order, the sign of zero and the power function each needed a correction or a study of its own. The solver often refuses a fault without giving an example, so expectations about its output had to be corrected in several releases without touching the clause.

**Worked around.**

- No database. Each character is one file of at most 64 KiB, replaced whole under a lock. A [near-full file can refuse even a removal](../realm/pack/results/REPORT.md).
- No transactions across files. A letter that charges one file and writes another stores a pending decision first and finishes it at the next start.
- One request at a time. The server handles connections in sequence.
- Each random call of the original maps onto one step of a seeded generator, so both sides can be given the same draws.
- Group play uses invitations and sessions that live in memory on one computer. Another member's local server [can receive a session cookie](../realm/friends/results/REPORT.md).

**Needed for many players.** Storage with real transactions and no size ceiling. Concurrent requests, and then proofs or tests about interleaving, which nothing here addresses. Public identity, passwords, recovery and transport security. Background jobs, real-time messages and operating tools. Clauses, or at least systematic fault tests, for the storage and orchestration code, where the escaped errors were. A way to follow changes in the original.

## 7. What remains unproved, untested or outside

- **Outside the port:** 5 of 27 screen areas: arena, guilds with expeditions and administration, and until the next release the casino and the trophy exchange. Chat, seasons, public accounts and operations are missing too. The [handler index](../appmap/HANDLERS.md) lists all 278 original routes. The original's own routes, database and service are unchanged.
- **Unproved:** everything in section 1 without a clause. Agreement with the original is tested on chosen inputs, never proved.
- **Untested:** power loss and failing disks. Several machines on one save directory. Concurrent players. Real browsers beyond short sessions, several of which [left no record](METHODS.md#where-reports-and-records-differ). Long campaigns from a new character: many cases start from supplied characters.
- **Uncertain:** whether the listed surprises exist in the deployed game, and how much of this result depends on the people and tools that did the work.

## What a team should take from it

1. Write the rule in plain words and commit it before the code. The areas did, and later corrections to a rule are separate commits.
2. Treat a proof as a check of the code against your rule, and budget separately for checking the rule against reality.
3. Put the most testing where there are no clauses: storage, ordering and pages.
4. Break each rule on purpose and demand the named failure. It is cheap and it finds weak clauses.
5. Keep an independent review and a real browser session at the end. They found what a green build had hidden.
6. Record every figure you publish. The figures here that could not be recomputed are listed in [Appendix C](METHODS.md#where-reports-and-records-differ).
