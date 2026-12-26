# A guild without tax loses every bonus after two days

In the original, upgrades, projects and a specialization help only members who were [active in the last 48 hours](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildUpgradeService.ts#L257-L265). Playing alone does not count. It takes joining the guild or [tax that reaches the treasury](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildTaxService.ts#L134-L151). With a tax of 0% or a full treasury nothing comes in, and two days later the whole guild plays without its bonuses. Members of a guild with a full treasury still pay the whole tax. The native game keeps both rules, and the [guide](../README.md) explains them.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · Libraries for [members](../src/lib.rt), [money and bonuses](../../guildworks/src/lib.rt) and the [whole state](../../guildhall/src/lib.rt) · [Page](../../app/src/guild_page.rt)

## A hunt still writes one file

A gathering trip of a member pays tax, trains the character with a bonus and moves a contract forward. The original changes the character and the guild in its database. Here the trip replaces only the file of that member. It carries a short entry with what the guild received, numbered across the whole group. The guild that everybody sees is `guilds.save` plus all later entries in the order of their numbers.

A member's file keeps up to 32 such entries. The next act after that first writes the guild file with everything known so far and then the member's file. We compared four pages before and between these two writes and found no difference. What a member decides about the guild itself, such as a new role or an upgrade, writes only `guilds.save`.

Personal contributions also name their guild. A player who leaves and joins another guild must reopen the project page, even if both guilds are building the same project. A contract replacement checks the guild, board week, position, kind, target and rewards. Progress and unrelated changes to the guild do not invalidate these terms. The shop checks tokens and the weekly limit before checking the player's office and the offer.

If a clock moves back, the last gift still counts. The game dates completion at the later of the start and the final payment, both during play and on restart. A new project cannot be saved with a start before the previous completion.

The files know about each other. A member's file remembers the newest guild file that took over its entries, and the guild file remembers the last entry it took from each member. The game does not start with 7 combinations of files from different moments. Five mix ordinary snapshots and two combine an interrupted letter with a guild record ahead of the campaigns. Each of the four complete ordinary snapshots starts.

Before finishing an interrupted letter, the game checks the guilds against the campaigns. Each founding must leave names and tags unique, including earlier foundings still in other campaigns. A launch price and its matching notice travel together. Each replacement that remains in a campaign has to fit the stored purchase counts, with at most one per week. The counts can include older purchases whose entries have already passed into the guild file.

We also let eight members press buttons at the same time and stopped the game by force in the middle, 24 times at a random moment and at least 6 times exactly between the two files. Every answered action was still there, nothing counted twice, and the treasury held exactly the tax of the turns that the members' own files had spent. These tests stop the game, not the computer. We did not test a power failure.

## What works differently

- The weekly contracts appear when somebody chooses **Open this week’s board**. In the original, opening the tab draws them. A page that is only read never changes a save here.
- Replacing a contract is a button on the contracts page. The token shop only links to it.
- The original confirms expensive choices in a dialog. Here the page asks again.
- A description becomes one line.
- An achievement for something that another member did, or for a decision about the guild, is recorded with the character's next own action.
- Bonuses follow the clock exactly. The original can keep them for 90 seconds after they have ended.
- The rankings of guilds are worked out when somebody looks. The original renews them once they are 15 minutes old. Of two equal guilds the one founded later stands first, where the original goes by random identifiers.
- The game serves two submissions in order. Guild decisions such as promotion and leaving share one guild file version. Once the first writes that file, a second form with the old version fails. Founding, personal contributions and contract replacements use the paying character's campaign version. The same successful payment cannot be submitted twice. Two members can both give to the same project if it still needs both gifts.

We kept surprising rules where a player could rely on them. Changing the specialization costs 500,000 turns, which tax alone can only collect from guild level 20, because the treasury holds no more before. Any member may spend the treasury on the War Room. A replaced contract brings no renown. On Monday the contracts of last week can still be replaced until somebody opens the new board. That costs the tokens and the one replacement of the new week, although the old contracts no longer count anything. Each change of the automatic sign-up at a world boss counts as another round joined. The [contract](../CONTRACT.md) lists all of them.

The group shares a single source of draws. The board lists open contracts first and orders each group by key. Opening a new board exactly at Monday midnight drops last week's kinds here. The original still excludes the old open kinds from replacements if the board opens at that exact millisecond. One millisecond later the two agree.

## What else we found in the original

- A leader who sends a hand-made request to hand the leadership to himself becomes an officer. The guild then has nobody with the rights of a leader, and he cannot leave it.
- The dialog for a new project names its turns as a cost. Starting one is free, and the members give the turns later.
- A character in the game says that changing the specialization costs two million turns.
- Weekly contracts exist only once somebody opens the tab. What the guild did before that in the same week does not count.
- The contract for Arena wins counts only what defenders win. After an attacker's win the [challenge service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L257-L261) reports an error before the guild hears of it. The game keeps this, and the [Arena](../../pvp/results/REPORT.md) has more about the cause.
- Fights on an exploration use the guild's damage bonus and ignore its defence bonus. Travel ambushes and direct fights use both.
- Experience from a guild expedition raises the level only with the guild's next other gain.
- Tax on a fixed price can cost one turn too much through rounding. For the prices we tried, that happens only at 6% and 7%.
- Two members who act at the same instant can overwrite each other's gain of guild experience or contract progress. We only read this in the code.
- The turns that a member gave this week are never reset, and the renown of a season never changes.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Members and rights](guild_replay.json) | 2,594 calls for 12 kinds of acts, 1,152 of them to found a guild |
| [Tax and prices](guildworks_replay.json) | 16,962 results of the three formulas at every rate |
| [Levels, upgrades, contracts and projects](guildworks_replay.json) | 1,001 levels, 8,640 orders of an upgrade, 3,311 bonuses, 3,000 weekly draws and 2,912 steps of projects |
| [Whole groups](guildhall_replay.json) | 5,469 acts and 10,867 refusals. After each one we compare all guilds, members, requests and new lines of the history |
| [Rankings](guildhall_replay.json) | 6,060 lists for groups with up to 64 guilds, 965 of them with equal guilds and 21 with more than 25 |
| [Fights with bonuses](guild_fight_replay.json) | 2,464 fights against 107 enemies with 51 strengths of bonus damage and defence |
| [Gathering with tax and bonuses](guild_gather_replay.json) | 16,419 orders at 25 kinds of places with 11 tax rates and 8 zone events |
| [Private games](guild_restart.json) | 15 campaigns, most of them with a restart, 1 race of two decisions, 1 lost reply and 3 files replaced by somebody else |
| [Refusals](guild_restart.json) | 61 named ones, many of them for forms that no page offers, among them every reason of the guild pages |
| [Damaged files](guild_restart.json) | 33 altered guild files, all refused |
| [Many at once](guild_stress.json) | 26 storms of requests from 8 members and at least 6 forced stops between two files |

The [reference script](../../checks/guild-reference.mjs) runs the pinned original services on tables held in memory. We supplied the clock, the random words and the turn bank. No database server ran, so rules that depend on one, such as upper and lower case in names, come from our reading. The original code for resting, travelling, exploring, crafting and for upgrading and rerolling gear was not run with a tax. There we compared only the two formulas that raise a price and lower the turns. Salvaging gear is not in the game yet. The comparison of gathering used no bonus on experience, and it does not call the native rules for the first gathering places and for experience with a bonus. These two rest on unit tests and the private games. In 36 places we changed an expected answer on purpose, and the three comparisons of the guild rules reported each one. This shows that they read every line. It does not tell how many wrong rules they would find.

The [comparison of whole groups](../../checks/guildhall_replay.mjs) lets the original and the native state play the same random histories, including 678 awards of a guild expedition. Whole expeditions have [a comparison of their own](../../raids/results/REPORT.md). Some acts are rare in these histories: only 1 demotion, 1 change of specialization, 6 removals and 7 handovers were accepted. The clock never goes back there, and no guild comes near level 1,000.

In the [private games](../../checks/guild_restart.py) two or three players use the buttons of the real pages. They found a guild with exactly 50,000 turns, and one turn less is refused. A single victory completes a contract although the treasury is full. A form made by hand offers 60,000 turns and 201 herbs to a project that lacks 10,000 turns and three herbs. The project takes only these and is complete, which makes a journey cheaper for as long as its member is active. An upgrade helps until the last millisecond of its two hours. A room with five opponents teaches 84 points of experience without a guild and 96 with 15% more, by hand and with a template. A member who leaves the guild before the last round still gets the 96, because the bonus of the start counts. In the Arena only the win of a defender moves the contract. The check opens the game from every state that a stop between two files of the completing fight can leave. Each time it ends with the same files as an undisturbed game, so the guild gets its reward exactly once. Each reason that the guild pages have for a refusal is seen at least once, and no refusal changes a file, except that accepting somebody who has joined another guild closes the request. Most of the guilds, contracts and stocks in these games are supplied.

Tests and an independent review found five mistakes in our own code before anybody could play it:

- A replaced contract was paid, but the game could not read its save again, because the price was missing from the sum of all purchases. The action was refused and nothing was lost. A test with real tokens found it.
- The search for guilds named no player, so a private game refused it. The first run over HTTP found it.
- A request that was refused anyway could write the guild file when a member's file was full. Nobody would have seen a difference.
- A game for one person answered the unknown product 15 of the token shop with another status than before. The earlier shop driver found it.
- A gift larger than what a project still needs was refused as if the save were damaged. Nothing was lost, and the pages never offer such a gift. The review found it, because the comparison of whole groups does not write saves.

## Proof coverage

The proofs cover each single decision about members: which refusal comes first and exactly when an act is allowed. They cover the tax, both price formulas, what fits into the treasury, level and experience after an award, the 48 hours, all prices and strengths, which contracts a seed gives for a week or as a replacement, and the order of refusals when buying, building and choosing a specialization. The [formal rules](../../guildworks/specs/Lib.antt) state the arithmetic with the same rounding of binary64 numbers as the original.

The [guild state library](../../guildhall/src/lib.rt) specifies the completion date separately. Its methods that apply an act to the state of all guilds have no such clauses. That no member gets lost, that every line of the history is right and that the entries of several files add up to one guild rests on the unit tests, the comparison with the original and the private games. Nothing here proves the pages or the files.

All 88 new deliberate faults were refused, 59 of them with a printed counterexample. For the other 29 the checker names the broken rule. Of the 88, 84 are in the three guild libraries, two in the rules for tokens and two in the list of achievements that count. One lets a project end at the time of the last gift even when that came before its start. The checker rejected this change and accepted the same date calculation with the arguments reversed. The fault harness changes only free functions of a library, so it cannot put faults into `Hall`.

## Measured cost

Guilds and their expeditions were released together. They share one program, one build and one full check.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/c65a715b379b655b405d5c5bd4aaae0361b469ed) and its tests took 667.29 seconds with the existing compiler and cache and reached 17,726,736 KiB. Other work shared the machine at that time. The proofs of the rules, and all test programs but the application's, came from the cache. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/da545891615a09c12830d26285053991fa18c864) took 8.79 seconds, almost entirely from the cache, and gave the same binary. Between the two only the number of attempts in one [stress test](../../checks/boss_stress.py) changed. All 1145 tests across 66 targets passed, including 499 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 4,362,696-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1082 inputs and the seven records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 58 parts and ran up to 4 at once. They finished in 4,170.45 seconds. Added together, the parts ran for 16,453.71 seconds. The largest process reached 2,538,912 KiB. Together they rejected all 784 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The comparison of the binaries, the use of the cache, the other builds, the conditions of the timings, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/guild_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Guild page, 2 members (ms) | 40 | 0.3755 | 0.4245 | 0.3676 | 0.4842 |
| Guild page, 16 members (ms) | 320 | 0.3626 | 0.5020 | 0.3558 | 0.5093 |
| Guild page, 64 members (ms) | 1280 | 0.3601 | 0.4884 | 0.3599 | 0.4848 |
| Gathering trip with tax, 2 members (ms) | 40 | 3.2126 | 3.7088 | 3.2877 | 3.6845 |
| Gathering trip with tax, 16 members (ms) | 320 | 3.2111 | 3.6563 | 3.3388 | 5.1443 |
| Gathering trip with tax, 64 members (ms) | 1280 | 3.2427 | 3.8232 | 3.4462 | 3.9166 |
| Same trip without a guild, 2 members (ms) | 40 | 3.1541 | 3.4682 | 3.3549 | 3.6143 |
| Same trip without a guild, 16 members (ms) | 320 | 3.1981 | 3.6006 | 3.3297 | 3.8909 |
| Same trip without a guild, 64 members (ms) | 1280 | 3.2394 | 3.7187 | 3.4256 | 3.8375 |
| Promotion that stores everybody's trip, 2 members (ms) | 20 | 3.0547 | 3.2779 | 3.3099 | 3.5968 |
| Promotion that stores everybody's trip, 16 members (ms) | 20 | 3.5815 | 3.8109 | 4.0210 | 4.4611 |
| Promotion that stores everybody's trip, 64 members (ms) | 20 | 4.3741 | 4.9375 | 4.8794 | 5.5652 |
| Start with a trip of every member, 2 members (ms) | 20 | 2.1233 | 2.3737 | 2.2221 | 2.5247 |
| Start with a trip of every member, 16 members (ms) | 20 | 3.2872 | 3.6100 | 3.3065 | 3.7473 |
| Start with a trip of every member, 64 members (ms) | 20 | 7.0135 | 8.7225 | 6.9517 | 7.5940 |
| Start without a guild, 2 members (ms) | 20 | 2.1005 | 2.1770 | 2.1573 | 2.3946 |
| Start without a guild, 16 members (ms) | 20 | 3.1862 | 3.6236 | 3.2278 | 3.4023 |
| Start without a guild, 64 members (ms) | 20 | 6.7989 | 7.6997 | 6.7791 | 7.5651 |

We took these times with the second of the two builds. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. In each run a group of 2, 16 or 64 members plays the same session 20 times, once as one guild with a tax of 10% and once without a guild. Every member opens the guild page and makes one gathering trip of 60 turns. Then the game starts again and adds these trips to the guild, and the leader promotes a member, which writes them all into the guild file. A start is measured from launching the program until it has printed its address and been stopped again. These are local requests, one after another. They say nothing about a public server.

## Limits

The game keeps the newest 500 lines of a guild's history, and levels stop at 1,000. A game for one person has no guilds. The times for guilds of 2, 16 and 64 members are [above](#measured-cost).
