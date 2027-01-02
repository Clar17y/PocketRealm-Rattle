# What the port of PocketRealm to Rattle has shown so far

**Every screen area of the original game now has a playable counterpart in one native program, and most of its single game rules are machine-checked. The program serves one player or a small invited group on one computer. A second one, [the online server](SERVER.md), serves the original's unchanged website on the original's own database tables. The mistakes that reached a finished build were found by other means than proof: comparison with the original, test games, review and play.**

PocketRealm is a role-playing game for the browser, written in TypeScript with a database behind it. Rattle is a programming language whose compiler refuses to build a function unless it can prove the statements written next to it. This project rebuilds the game in Rattle, area by area, and checks each area against [one fixed revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) of the original.

After 34<!--=releases--> releases there are playable features in all 27<!--=areas--> of the original's screen areas. That is no claim of complete parity. The [progress page](../realm/PROGRESS.md) names what a player can do in each area and what is still missing. Releases were compared with the original, attacked with deliberate faults, played over HTTP and, later, reviewed by a reader who had not written the code. Each of those methods caught errors that the others had missed. The online server was [measured beside the original](SERVER.md#how-many-people-can-play-at-once). The local game never was, and nobody measured the effort the port took.

The last release of the local game that added areas brought eleven at once, among them seasons, chat, the bestiary, the wiki and a desk for the host. The [report on the seasons](../realm/seasons/results/REPORT.md#measured-cost) names them all. The release after it added no rules. It made the pages clearer, because [automated players](../realm/PROGRESS.md#played-by-automated-players) had often been left guessing. The rule packages of the game now carry 2,417<!--=game_clauses--> statements that the compiler has to prove. The application around them has 41,116<!--=app_code_lines--> lines without its tests and 0<!--=app_clauses--> such statements. It answers requests, builds pages and decides which rule to call and what to save.

The online server has [a page of its own](SERVER.md), because a reader asks it other questions: whether the original's website runs on it, how it copes with many players, and where it differs from the original on purpose. It was compared with [recordings of the original server](../online/README.md) and with random players on both servers. It uses 9<!--=online_crates--> libraries made for it, most of them [released before](../online/base/REPORT.md). The rest of this report is about the local game.

[The online server](SERVER.md) · [Every release and package, from the records](AREAS.md) · [What was found in the original game](ORIGINAL.md) · [Which method found what, and where reports and records differ](METHODS.md) · [Play the game](../realm/README.md)

Every number written in digits comes from the build and timing records, from the sources or from the page that measured it. [One script](figures.py) collects them. A [test](test_figures.py) fails when a number here has no source or no longer matches it. New releases and packages are found without a change to the script.

```sh
python3 -B findings/figures.py
python3 -B -m unittest discover -s findings
```

## 1. What the compiler guarantees, and what it does not

A **clause** is a named statement after a function, such as "a refused spend leaves the balance unchanged". The compiler proves each clause for every input that meets the function's stated conditions. Rattle has a strict dialect and an easier one that is close to Rust. Nearly all rules of the game are written in the strict one. There the compiler also demands a proof that no addition or multiplication overflows and that no list is read outside its bounds. If the source marks a function as total, it proves as well that the function always returns and never stops the program, short of running out of memory. In the rule packages of the game 1,299<!--=game_total_functions--> functions are marked so. The reports state that no release enabled an unproved assumption. All of this rests on the [compiler's own stated trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

| Part of the repository | Packages | Clauses | Code lines | Rule lines | Proof lines | Test lines |
|---|---:|---:|---:|---:|---:|---:|
| Rule packages of the game (`realm/`) | 75<!--=game_crates--> | 2,417<!--=game_clauses--> | 35,185<!--=game_code_lines--> | 3,944<!--=game_spec_lines--> | 1,110<!--=game_proof_lines--> | 18,262<!--=game_test_lines--> |
| The application (`realm/app`) | 1<!--=app_crates--> | 0<!--=app_clauses--> | 41,116<!--=app_code_lines--> | 0<!--=app_spec_lines--> | 12<!--=app_proof_lines--> | 28,852<!--=app_test_lines--> |
| Libraries of the online server, not used by the local game | 9<!--=online_crates--> | 96<!--=online_clauses--> | 5,480<!--=online_code_lines--> | 902<!--=online_spec_lines--> | 1,749<!--=online_proof_lines--> | 1,023<!--=online_test_lines--> |
| [The online server](SERVER.md) (`realm/online`) | 68<!--=server_crates--> | 119<!--=server_clauses--> | 49,924<!--=server_code_lines--> | 273<!--=server_spec_lines--> | 350<!--=server_proof_lines--> | 10,353<!--=server_test_lines--> |
| [The Discord bot](SERVER.md#payments-push-messages-and-discord) (`realm/online/bot`) | 5<!--=bot_crates--> | 24<!--=bot_clauses--> | 7,176<!--=bot_code_lines--> | 8<!--=bot_spec_lines--> | 3<!--=bot_proof_lines--> | 2,200<!--=bot_test_lines--> |
| Earlier studies of single engine rules | 48<!--=engine_crates--> | 1,893<!--=engine_clauses--> | 13,916<!--=engine_code_lines--> | 4,254<!--=engine_spec_lines--> | 915<!--=engine_proof_lines--> | 18,796<!--=engine_test_lines--> |

Rule lines define what a clause refers to. Proof lines are steps that the compiler did not find by itself. [Appendix A](AREAS.md#game-packages-under-realm) gives the count for each package. Five of the game packages have no clause at all: the [HTTP reader](../realm/http/src/lib.rt), the [file storage](../realm/save/src/lib.rt), the [wiki](../realm/wiki/src/lib.rt), the [sentences of the chat](../realm/chat/words/src/lib.rt) and those about [spare gear](../realm/salvage/text/src/lib.rt).

The application, those five packages and one file each in three others are written in the easier dialect. One of these files [puts a week's winners in order](../realm/seasons/src/table.rt). The [first release report](../realm/results/REPORT.md#what-is-proved) describes the application as safety-checked only: no proof of correct results or of termination. An overflow or a wrong index stops the program there, but the compiler still demands that the stated conditions of every called rule are proved. The application states no clause of its own.

A clause says that a function matches a rule that the authors wrote down. It does not say that this rule is the original game's rule. That link comes only from comparisons. One early study proved [a potion rule](../boss/results/REPORT.md) and then failed 183<!--=potion_rounds--> rounds against the game. Another proved [a power calculation](../accuracy/results/REPORT.md) that changed 24<!--=hit_chances--> hit chances.

**Parts with no clause.** Rattle compiles these too, but only tests, comparisons and play check them:

- Sockets, HTTP parsing, cookies and form tokens. When [a session ends or a name is locked](../realm/accounts/results/REPORT.md#proof-coverage) and [which connection has to leave](../realm/connections/results/REPORT.md#proof-coverage) are proved rules. That the game applies them in the right place is not.
- Files: the save format, its reader, the lock, the write and recovery after an interruption.
- The clock. Time is an argument to every rule.
- All page text and layout. The largest file of the application has 4,199<!--=largest_app_file_lines--> lines and does nothing else.
- The order of steps: which rules run, when, and what is saved afterwards.
- The choice of actions: which button leads to which rule, and whether an event reaches quests and achievements.
- A whole round of a fight. Hit rolls, damage, healing and costs are proved one by one. Who acts, who is attacked and in which order is only compared with the original, for [world bosses](../realm/encounters/results/REPORT.md#proof-coverage), [guild expeditions](../realm/raids/results/REPORT.md#limits), [rooms](../realm/siteplay/results/REPORT.md#compared-with-the-original) and [the Arena](../realm/pvp/results/REPORT.md#how-we-tested-this).

The online server adds [more such parts](SERVER.md#what-is-proved-and-what-is-only-tested): database commands, locks, threads and a database client that others wrote.

Some packages state their own gaps. In Rankings the score, the order of two players and one player's position are proved, but not the functions that [assemble the board](../realm/standings/results/REPORT.md#proof-coverage). For guilds each decision is proved, but not that [the whole state stays right](../realm/guilds/results/REPORT.md#proof-coverage) after many of them.

## 2. Which method found which mistakes

Seven methods were used for the local game. [Appendix C](METHODS.md) lists the cases with links. The online server also went through [storms of many players](SERVER.md#what-did-each-check-find), [ten AI agents in one world](SERVER.md#payments-push-messages-and-discord), four long sessions in real browsers and random players. The last two found faults that [proofs and recordings had missed](SERVER.md#what-the-proofs-and-the-recordings-missed).

| Method | What it is | Typical catch that the others missed |
|---|---|---|
| Proof | The compiler checks every clause. | Overflow, out-of-range reads and missing conditions in new code, before any test ran. |
| Comparison | The pinned TypeScript and the native code get the same inputs and random draws. | Rules that were proved but wrong: 207<!--=room_fights--> room fights differed because a "Venomous" rat uses spider abilities. |
| Recordings of the original server | The whole original runs in an isolated lab. Its replies, live messages and changed rows are recorded. | A guild's choice of a specialization, which the original saves and still answers with an error. |
| Deliberate faults | A rule is broken on purpose. The build must fail at the named clause. | Rules without a formal statement, and wrong expectations about what the proof tool reports. |
| Test games over HTTP | Real requests against the program, with restarts, forced stops and damaged files. | A season that could never be prepared, a button whose form the game refused, a replaced file that was accepted as unchanged. |
| Review | A reader who did not write the code. | A save file whose length gave away the next roulette number. A valid win refused with an error. A test that could not fail. |
| Play | A person or an agent uses the pages like a player, partly in a real browser at phone width. | A security header that broke form submissions. A character with a full save that could no longer go back to town. |

Five observations follow from the cases.

- **Proofs moved errors, they did not remove them.** In the 28<!--=releases_with_fault_counts--> releases that count them, 1,047<!--=faults_added--> deliberate faults were added and all were refused, 694<!--=witnesses_added--> with a concrete counterexample. The last full check refused 1,101<!--=faults_refused_last-->. Yet in the cases the reports describe, the errors that reached a finished build were in clause-free code, in a test or in the rule text itself.
- **Comparison is the only link to the original, and it sees only what it is told to look at.** In [Rooms](../realm/rooms/results/REPORT.md) its first version sorted the results back into storage order and hid a real difference. For [guild expeditions](../realm/raids/results/REPORT.md#what-was-compared) it skipped the empty fields of the log. In the [casino](../realm/casino/results/REPORT.md#two-ways-that-did-give-it-away) it passed although a player could learn the winning number early, because the saves in it were small.
- **Late methods found the costly errors.** Review found that leak in the casino after proofs and comparison had passed. In each of three games it turned 20,000<!--=casino_gold_before--> gold into 440,000<!--=casino_gold_after-->. Before the release with passwords, a review and a play test showed that [five wrong recovery codes from anybody](../realm/accounts/results/REPORT.md#how-we-tested-this) kept the right one out.
- **A test written by hand repeats its author's idea of the page.** On the host's desk the game refused three forms that came [from the real page](../realm/operations/results/REPORT.md#compared-with-the-original), although all application tests had passed. They had written one of the forms a little differently and had never sent the other two.
- **Stops are tested, not proved.** A round against a world boss can change every fighter's file and the shared record of the fight. The [tests](../realm/encounters/results/REPORT.md#one-decision-several-files) recreated 357<!--=boss_stops--> states that a stop could leave before, between and after those writes, and every restart finished with exactly the expected files. They also killed the running game until 36<!--=boss_kills--> kills had hit such a gap. No answered sign-up was lost and no round happened twice. A stop inside a write or a loss of power was not tried.

## 3. Bugs and surprises in the original game

[Appendix B](ORIGINAL.md) lists 75<!--=findings--> findings, each with a link to the line in the original: 44<!--=mistakes--> mistakes, 24<!--=surprises--> surprises that may be intended, and 7<!--=text_differences--> texts that say something else than the code. The [report about the wiki](../realm/wiki/results/REPORT.md#what-the-original-wiki-gets-wrong) adds 53<!--=wiki_contradictions--> places where the original's wiki contradicts its own game. The port keeps the original behaviour in most cases and says so. The column names what the local game does. The online server [keeps more](SERVER.md#where-does-it-differ-from-the-original), because its comparison needs the same answers. Examples:

| Finding in the original | Port |
|---|---|
| 9<!--=effects_idle_group--> of 25<!--=effects_in_group--> combat effects change nothing in encounter sites (small dungeons) and expeditions (raids of a guild), and 20<!--=effects_idle_boss--> of 23<!--=effects_in_boss--> change nothing against a world boss. Players pay for them in stamina, mana or potions. | Keeps |
| 30<!--=passive_talents--> of 68<!--=talents--> talents promise a bonus that no code applies. | Keeps the costs, labels the bonuses as previews |
| A round of roulette is paid only if somebody looks at the table within ten seconds after its end. Otherwise the stakes are gone. | **Changes**: every player's own file settles the bets |
| The token shop of the expeditions refuses every purchase. | Keeps, and its page says so |
| Whoever attacks another player in the Arena and wins gets an error, after the fight has been saved. | **Changes**: shows the result |
| A finished quest can still be claimed after its deadline. | **Changes**: checks the date first |
| A new free account is stored with 86,400<!--=new_account_turns--> turns and shown 64,800<!--=free_turn_limit--> at the first look. | Keeps |

These are findings about one pinned revision, read in the code or run with made-up data. Nobody tried them on the live service. One finding of an earlier version was wrong: a limit on old timestamps is the port's own, not the original's.

## 4. What it cost

All figures are for the local game, one build machine and builds that reuse earlier results. The online server has [figures of its own](SERVER.md#what-did-it-cost).

| Measure | First release | Last release that added areas |
|---|---:|---:|
| Native tests in the whole game | 33<!--=native_tests_first--> | 1,666<!--=native_tests_last--> |
| Source files that the build record lists | 84<!--=sources_first--> | 1,427<!--=sources_last--> |
| Size of the program | 369<!--=binary_kib_first--> KiB | 6,948<!--=binary_kib_last--> KiB |
| Longest successful build command | 28<!--=build_s_first--> s | 1,374<!--=build_s_last--> s, and [other work may have shared the machine](../realm/seasons/results/REPORT.md#measured-cost) |
| Highest build memory | 1.6<!--=build_peak_gib_first--> GiB | 26.7<!--=build_peak_gib_last--> GiB |
| Memory of the running server | 500<!--=server_peak_kib_first--> KiB | 2,872<!--=server_peak_kib_last--> KiB in Rankings. No later release recorded it |

The program grew 18.8<!--=binary_growth--> times. The application is compiled as one whole program, and build memory grew with it. One test, a whole boss fight with all its saves, [no longer finished within 60<!--=test_limit_s_before--> seconds](../realm/encounters/results/REPORT.md#measured-cost). Each application test may now take up to 900<!--=test_limit_s--> seconds, because [saving a whole guild expedition](../realm/app/BUILD.bazel) can take more than four minutes on a busy computer.

The full check repeats every proof, every deliberate fault, every comparison and every test game of all releases. It took 21<!--=check_minutes_first--> minutes when first recorded and 121<!--=check_minutes_longest--> minutes in its longest run as one piece, for the Quests release. Later it was split into parts, and several of them run at once. For the last release that added areas, that meant 152<!--=check_minutes_last--> minutes of waiting for 547<!--=check_summed_minutes_last--> minutes of summed work in 67<!--=check_parts_last--> parts, [one of which ran twice](../realm/seasons/results/REPORT.md#measured-cost) because the busy machine had left a request unanswered for five seconds. [Running faults in parallel](../proofbatch/README.md) had earlier cut one set from 368<!--=fault_set_s_before--> to 133<!--=fault_set_s_after--> seconds.

The native unit tests have 47,114<!--=native_test_lines--> lines. The drivers that compare with the original and play campaigns have 88,201<!--=driver_lines--> lines of Python and JavaScript, more than the native game without its tests. Rule text is small: 3,944<!--=game_spec_lines--> lines. Proof text is smaller still, because the compiler finds most proofs by itself. 43<!--=packages_proved_alone--> of the 70<!--=packages_with_clauses--> packages with clauses needed no proof text at all, 20<!--=packages_with_loop_facts--> needed only facts about their loops, and 7<!--=packages_with_hand_proofs--> needed proofs written by hand. The libraries of the online server are different: they have 1,749<!--=online_proof_lines--> lines of proof for 96<!--=online_clauses--> clauses.

**Not measured.**

- Human effort, and the effort and cost of the automated workers that wrote most of the code. Reports give some overlapping elapsed times and say that these are no productivity figure.
- Builds from nothing. Only the compiler has one on record. It took 3<!--=compiler_hours--> h 24<!--=compiler_minutes--> min.
- The cost of following a changing original. It was pinned throughout.

## 5. Speed

**The online servers were measured side by side**, with the same simulated people on the same machine. The question was [how many people each can bear](SERVER.md#how-many-people-can-play-at-once). On half a processor the original bore 100<!--=people_original_half--> people, PocketRealm's newest TypeScript server 650<!--=people_typescript_half--> and the Rattle server 1,200<!--=people_server_half-->. On one processor it was 400<!--=people_original_one-->, 1,600<!--=people_typescript_one--> and 2,400<!--=people_server_one-->. On the whole computer it was 1,500<!--=people_original_whole-->, 3,000<!--=people_typescript_whole--> and 4,000<!--=people_server_whole--> or more. So much of the first difference was about the design and not about the language. [In places the Rattle server is slower](SERVER.md#where-the-rattle-server-is-slower). With 1,000<!--=hurry_players--> players who never pause, its typical answer took 567<!--=hurry_ms_server--> ms and the one of PocketRealm's newest server 43<!--=hurry_ms_typescript--> ms.

For the local game there is no such comparison. It was timed alone, with one client on the same computer. Across releases the slowest kind of request had a median near 3.3<!--=slowest_request_ms_median--> ms. Most of these are requests that save. The quickest read took about 0.25<!--=fastest_request_ms_low--> ms. The runs do not separate the cost of the file write from the rest. The slowest kind of all, creating an account, took 358.8<!--=slowest_request_ms_high--> ms, because a password is slow to check on purpose. [Everybody else waits](../realm/accounts/results/REPORT.md#what-a-slow-hash-costs) during that time.

The earlier studies compared single calculations, with the same inputs in each language:

- The [first 28<!--=workloads--> workloads](../evidence/README.md) gave 56<!--=workload_comparisons--> comparisons. After a warm-up, Rattle had a lower median than the same calculation in JavaScript in all 56<!--=rattle_beats_node-->. Rust beat Rattle in 39<!--=rust_beats_rattle-->.
- In 28<!--=later_comparisons--> comparisons with [larger workloads](../synthesis/RESULTS.md), Rattle beat JavaScript in 14<!--=later_rattle_beats_node--> and lost 14<!--=later_node_beats_rattle-->. Rust beat Rattle in 26<!--=later_rust_beats_rattle-->.
- A Rattle calculator [behind the original service](../turnbridge/results/REPORT.md), in a process of its own, made the service far slower. Running all twenty service scenarios took a median of 29.91<!--=bridge_rattle_ms--> ms instead of 0.449<!--=bridge_original_ms--> ms.

None of these studies shows that a player would notice a faster game.

## 6. What was hard, and what the online server has instead

**Hard in Rattle.**

- In the strict dialect every list access, every addition and every conversion to a smaller number type needs a proof. [Early builds of most areas](METHODS.md#proofs) failed on test code for that reason.
- A proved limit can stop a correct game later. Six libraries allowed 128<!--=health_limit_before--> points of health from gear, and [a stronger shield](../realm/vex/results/REPORT.md#more-health-than-the-game-allowed) needed 137<!--=health_limit-->. The wear of gear is proved for 500<!--=wear_hits--> hits at once, and [very long fights](../realm/siteplay/results/REPORT.md#long-fights) land more.
- Exact agreement with JavaScript numbers took care. The [sign of zero](../curves/results/REPORT.md) and the [power function](../power/results/REPORT.md) each needed a correction or a study of its own.
- The proof tool often refuses a fault without giving an example. In [several releases](METHODS.md#deliberate-faults) the expected output had to be corrected, not the clause.

**Worked around in the local game.**

- No database. Each character is one file of about 64<!--=save_kib--> KiB at most, replaced whole under a lock. The original has no such limit. Whoever has a full file [cannot sign up for a world boss](../realm/encounters/README.md) and may even be unable to [take something out of the backpack](../realm/pack/results/REPORT.md).
- No transactions across files. The game first saves what it has decided, then writes the files one by one, and finishes at the next start if it was stopped. A [paid letter](../realm/mail/results/REPORT.md), a [boss round](../realm/encounters/results/REPORT.md#one-decision-several-files), an [attack in the Arena](../realm/pvp/results/REPORT.md#one-challenge-changes-three-files) and a [round of an expedition](../realm/raids/results/REPORT.md#a-fight-that-nobody-has-to-watch) work that way.
- One request at a time. The server waits for many connections at once, but it [handles one complete request after the other](../realm/connections/results/REPORT.md#still-one-thing-at-a-time). In the last release before the Arena, a silent connection held everybody up. With ten of them the median time for a page was 30,810<!--=silent_ms_before--> ms then and 2<!--=silent_ms_after--> ms in the connections trial.
- No live messages. A page shows what was true when it was made, and the page for watching the chat [reloads itself](../realm/chat/CONTRACT.md#seeing-new-messages-without-a-socket).
- One computer. Members have accounts with passwords, but the connection is local and not encrypted, and another program on that computer [can collect the session](../realm/accounts/results/REPORT.md#limits) of a player who opens its page.

**What the [online server](SERVER.md) has instead.** A database with real transactions, many actions at once, live messages, and letters for a forgotten password. A [proxy in front of it](../realm/online/HOSTING.md#start-and-connect) has to encrypt the connections of the players. Still missing there: clauses for the order of steps, more than one process for one world unless they [share it through Redis](../realm/online/SHARED.md), and a way to follow changes in the original.

## 7. What remains unproved, untested or outside

- **Outside the port:** the host's desk still has [no forms](../realm/PROGRESS.md#what-is-still-missing-on-these-screens) for guild treasuries, for the waiting times of expeditions, for pinning a chat message and for seasons. The local game has no Discord, payments or push messages. The online server [has them](SERVER.md#payments-push-messages-and-discord) and covers all 278<!--=routes--> [routes](../appmap/HANDLERS.md) of the original. The host sets [separate keys](../online/README.md) for payments and Discord.
- **The online server:** what is unproved and untested there stands [on its page](SERVER.md#what-remains-unproved-untested-or-outside). The following points are about the local game.
- **Unproved:** every part that [has no clause](#1-what-the-compiler-guarantees-and-what-it-does-not). Agreement with the original is tested on chosen inputs, never proved.
- **Untested:** power loss and failing disks. Several machines on one save directory. More than 8<!--=boss_players_at_once--> players sending requests at the same moment. The native game beside the whole original with its database: the comparisons ran the original's code on data in memory. Real browsers beyond short sessions, several of which [left no record](METHODS.md#where-reports-and-records-differ). Long games from a new character: many cases start from characters that we supplied.
- **Not protected:** save files have no checksum. The game [refused all 2,827<!--=boss_damaged_sets--> damaged or mismatched sets](../realm/encounters/results/REPORT.md#one-decision-several-files) of boss files that we tried, but accepts a changed value that still makes sense, such as more gold.
- **Uncertain:** whether the listed surprises exist in the deployed game, and how much of this result depends on the people and tools that did the work.

## What a team should take from it

1. Write the rule in plain words before the code, and keep later corrections visible. Each area has such a contract, [for example the seasons](../realm/seasons/CONTRACT.md).
2. Treat a proof as a check of the code against your rule, and budget separately for checking the rule against reality. Programs that send the same random requests to the original and to your version [can find cases that nobody thought of](SERVER.md#what-the-proofs-and-the-recordings-missed).
3. Put the most testing where there are no clauses: storage, ordering and pages.
4. Break each rule on purpose and demand the named failure. Otherwise nobody knows whether the clause can fail at all.
5. Let the test driver send the forms of the real page, and fill every file to its limit.
6. Keep an independent review and a real browser session at the end. They found what a green build had hidden.
7. Record what the running original does before you replace it, including the changed rows. An error message does not mean that nothing was saved. Let time pass in some of the recordings, because a clock that stands still hides every fault that needs waiting.
8. Record every figure you publish. The figures here that could not be recomputed are listed in [Appendix C](METHODS.md#where-reports-and-records-differ).
