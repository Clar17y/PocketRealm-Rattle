# A number that nobody can look up early

Two copies of the same group game differed only in the hidden word that decides the round, and the two words stand for different numbers. Three players opened sixteen addresses each and sent forms that the game must refuse, at four moments before the wheel stopped. **All 234 replies were the same in both games**, apart from the random parts of addresses and forms.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Native rules](../src/lib.rt) · [Character record](../../app/src/casino_log.rt) · [Shared table](../../app/src/casino_store.rt)

## Two ways that did give it away

An earlier build passed the same comparison, and agents who reviewed it still found two ways to win every round.

The first was the length of a save. The hidden word was written with one to ten digits, and the game refuses whatever makes a save too long. A player could fill the save until only a short word fitted. A short word always stands for zero, and a refused bet costs nothing, so it was enough to repeat the bet until the game took it. In each of three games this turned 20,000 gold into 440,000. These three games are not among the recorded checks. The comparison above had missed it because its saves were small. Every word now has ten digits. The test fills a save to the last byte, repeats a refused bet 40 times and compares a short word with a long one.

The second was a clock set back after the wheel had stopped. Betting opened again on a number that everybody had seen. A round that a save shows as paid now stays closed, and so does one that the running game has already seen finished. We prove this rule and try three earlier times. Two cases remain after a restart with an earlier clock, and both need somebody who can change the computer's clock. The [contract](../CONTRACT.md#one-clock) names them.

## Where the original loses a stake

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts) settles a round when somebody asks for it between 60 and 70 seconds after its start. If nobody does, the round disappears and its stakes are gone. The comparison plays this case with the pinned code. A whole table also goes unpaid when one payment does not fit into the gold column.

Here every player's own file keeps the bets and a copy of their round. That file is enough to work out the payment, so a restart, a second look or another player's error cannot change it. A group pays when its clock passes the end. A solo character sees the payment at once and saves it with the next action.

## Who writes what

The first bet of a round writes the shared table and then the player's file. If the game stops in between, a round without bets remains and nobody has paid. All other actions write one file. The [recovery cases](../../checks/casino_restart.py) construct these states and compare every byte with an undisturbed game. They do not stop the program inside a write and do not simulate a loss of power.

At startup every player's copy of the last round must fit the table. The game refused 27 altered folders without writing anything. This check cannot detect an operator who restores a complete older backup. Whoever can read the save files during a round can work out its number.

## What the chance is based on

The number comes from the original formula. The original draws from JavaScript's `Math.random` after the round. Here the operating system supplies a new 32-bit word before the first bet. The game's own generator would have been a poor choice. In each of three trials, seven public results in a row left only one possible state. We make no claim about the quality of the operating system's generator.

## Goals, quests and rankings

The casino counts toward ten achievements, two daily quests and two rankings, as in the original. We ran the original's requests, payments, statistics, achievements and rankings together and sent the same steps to the native rules. All 2,780 replies agree. In 32 of them the sums are too large for the original's 32 bits, and exact arithmetic supplied the expected ranking. Each goal is checked one below its number, at it and above it, by every way to reach it.

The original looks at the goals for gold only after an exchange or a win. Gold from a sale or a letter does not unlock them until the next exchange or win. We kept that, and the achievement page says so. A bet counts when it is accepted, but the rankings count it only once its round is paid. Somebody without a finished bet is in neither ranking. If the clock is set back inside a finished round and an exchange then unlocks a goal, the reply names that goal but the casino page does not. The goal itself is kept.

In the played games one character exchanges turns on 16 days until a million is reached and claims points and titles. Another finishes the quest Gambler. In a group, a payment unlocks a goal although nobody has asked for a page. In the recorded checks, the goals for 100,000 to 10,000,000 gold in bets were only compared, not played.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Comparison with the original](casino_replay.json) | 33,175 replies, 129 places, 23,865 payments, 231 paid rounds and 21 altered replies that were refused |
| [Goals and rankings](casino_goals_replay.json) | 145 exchanges, 669 bets, 454 payments, 1,512 reads of a ranking and 16 altered replies that were refused |
| [Every button](casino_restart.json) | 129 places played over HTTP, with payment, history and balance as the button says |
| [Chips and waiting](casino_restart.json) | 48 pages of three players at 8 moments, with the chips of all saved bets and the time until the page loads again |
| [Before the wheel stops](casino_restart.json) | 234 replies compared between two games with different numbers |
| [Bets at the size limit](casino_restart.json) | 40 refused attempts at a new round, and equal replies for a short and a long word |
| [Clock set back](casino_restart.json) | 3 earlier times after the number was shown, no bet accepted |
| [Interrupted saves](casino_restart.json) | 4 states of the payments and 1 of an opened round, 1 lost reply and 1 race |
| [Full save files](casino_restart.json) | 3 files without room for the payment. One drops its empty sites, two wait for room |
| [Damaged files](casino_restart.json) | 27 altered folders, all refused |
| [Real clock](casino_restart.json) | 1 round that is paid without a request |
| [Goals and a quest in play](casino_restart.json) | 16 days of exchanges, 7 of the 10 goals, one quest and one goal that a payment unlocked |
| [Quests from the larger pool](quest_restart.json) | 12 campaigns, and [8 of the token shop](token_restart.json) |

The [first comparison](../../checks/casino_replay.mjs) and the [second](../../checks/casino_goals_replay.mjs) run the original's code on data in memory. No database, Redis or browser took part. The original adds up bets in 32-bit columns, and a stand-in fails where such a sum would. The original never pays 4 of the bets in the first comparison, because nobody asked in time or one payment did not fit. We worked out their expected payments from its own multipliers. Quests and the token shop are played again because their recorded games now draw from a larger pool.

The proofs cover the exchange, the clock, admission, silence before the wheel stops, payment, both histories, which goals a step checks, and who is ranked with which score. They do not cover request handling, pages or files. All 40 new deliberate faults were refused, 26 of them with a printed counterexample. For the other 14 the checker names the broken rule. Each was refused in the function that it changes. The [fault checks](../../checks/controls.py) also alter each failure log in four ways, and every altered copy was refused.

Agents also played an earlier build through its pages. In three groups of three they placed random bets for 293 rounds, and they stopped the game by force about 73 times. The gold in the saves agreed with their own count. They found that the page forgot a prepared bet when betting closed, which it no longer does. These games are not among the recorded checks. They ended before the goals, quests and rankings were connected. Another agent tried those later. Alone it staked ten million gold in 1,003 rounds on all 129 places, and every balance matched its own count. It unlocked all ten goals and finished both quests. A second game had two players at one table, one of them in a window 390 pixels wide, and both saw the same rankings. Later, two players tried the board with chips and a running clock in such windows. The page closed betting in the same second as the game and kept the choice, and a waiting page showed a new round after three seconds. These later games are not among the recorded checks either.

Rounds and saves in the recorded checks are synthetic. The times for groups of 2, 8 and 32 players are [below](#measured-cost).

## What a player would notice

- The first accepted bet starts a round. In the original any look at the table does, and so does a refused bet.
- The page says when betting closes. The original's countdown "betting open" runs until the wheel stops, which is ten seconds too long.
- The page reloads when the wheel stops and when the next round can start, not every three seconds. New bets of others appear only then, after your own bet or when you look again. A page for waiting looks at an idle table every five seconds.
- The buttons for 10, 50 and 100 gold bet at once. In the original they fill in the amount.
- The corners are in a list, not on the crossings of the board. A second list offers the 60 pairs of neighbours, which the original accepts but does not show.
- A payment waits if it would exceed the gold limit or if a full save has no empty sites or used-up gathering spots to drop. Until then the player cannot bet.
- Your last fifty bets are part of the save. The original keeps them in the browser tab.
- Achievements count only after tracking has been switched on, as everywhere in this game.
- Rankings are worked out when the page is opened and show exact numbers. The original keeps the old rows when no paid bet is left or a sum no longer fits.
- There are no bots at the table. The dealer speaks on the casino page. The original's browser also invents lines for him in the casino channel of the [chat](../../chat/README.md), and those are left out.

## What else we found in the original

- A bet that arrives after the wheel has stopped settles the old round and is itself refused. This happened 46 times in the comparison.
- The help text calls the return for a number 36:1. The stake is part of that sum, so the profit is 35 times the stake.
- The board draws no chip on zero, although a bet on it counts.
- The rules in its documents speak of casino tokens. The code has none and trades turns for gold.
- A bet reads the player's gold without locking it, so two bets at the same time might spend the same gold. We only read this in the code and did not try it.
- It does not wait until the quest progress of a bet is saved, and it ignores errors there.

## Measured cost

We measured this area again when [eleven others](../../seasons/results/REPORT.md#measured-cost) were released, because its contract and one of its records had changed. The [first measurement](https://github.com/Clar17y/PocketRealm-Rattle/tree/8b707e3d99868806cb949c8be4d37c0feb2f9a63/realm/casino/results/REPORT.md#measured-cost) belongs to an earlier program.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/2f9708266b5e7b236d260957f03269ed55730c9c) and its tests took 1,374.41 seconds with the existing compiler and cache and reached 27,985,560 KiB. Other work may have shared the machine at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/7cd8d2b5ba4aa90f2d8775b553954e4f18158d92) took 9.57 seconds, with every test program from the cache, and gave the same binary. Between the two, only documents, records and their tests and checks changed. All 1666 tests across 78 targets passed, including 848 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 7,115,240-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1427 inputs and the five records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 67 parts and ran up to 4 at once. They finished in 9,145.29 seconds. Added together, the parts ran for 32,811.55 seconds. The largest process reached 2,557,732 KiB. Together they rejected all 1101 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The part with everything except the deliberate faults stopped in its first run, because a request of one comparison got no answer within five seconds on the busy machine. It passed when we ran it again with the same executable. The times include both runs. The comparison of the binaries, the use of the cache, the conditions of the timings, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/casino_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Page of a full table, 2 players (ms) | 40 | 0.6464 | 0.9006 | 0.6739 | 0.8884 |
| Page of a full table, 8 players (ms) | 160 | 0.5848 | 0.8806 | 0.5831 | 0.8545 |
| Page of a full table, 32 players (ms) | 640 | 0.6870 | 0.9227 | 0.6857 | 0.9327 |
| Bet in a running round, 2 players (ms) | 40 | 5.3372 | 81.3134 | 3.7575 | 4.0528 |
| Bet in a running round, 8 players (ms) | 160 | 3.7266 | 61.7496 | 3.8451 | 4.3565 |
| Bet in a running round, 32 players (ms) | 640 | 3.8987 | 46.7034 | 3.7152 | 4.3335 |
| Bet that opens a round, 2 players (ms) | 20 | 10.7047 | 129.0814 | 7.1292 | 8.3506 |
| Bet that opens a round, 8 players (ms) | 20 | 6.9198 | 78.8520 | 7.1334 | 10.0335 |
| Bet that opens a round, 32 players (ms) | 20 | 7.5666 | 75.2647 | 7.1533 | 8.2698 |
| Start that pays everybody, 2 players (ms) | 20 | 9.1793 | 136.8402 | 8.0051 | 8.8811 |
| Start that pays everybody, 8 players (ms) | 20 | 26.8984 | 30.2710 | 28.0775 | 30.6024 |
| Start that pays everybody, 32 players (ms) | 20 | 107.5425 | 455.8496 | 102.3704 | 110.8212 |
| Start with nothing due, 2 players (ms) | 20 | 1.8216 | 2.3681 | 1.8002 | 2.0949 |
| Start with nothing due, 8 players (ms) | 20 | 2.4498 | 2.6282 | 2.3720 | 2.6836 |
| Start with nothing due, 32 players (ms) | 20 | 4.7679 | 5.1989 | 4.7652 | 5.6195 |

We took these times with the second of the two builds. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. In each run, each group size starts 20 times with a full table and a long history. Every player opens the page and places the last bet that is allowed. Then the game starts after the wheel has stopped and pays everybody, and once more with nothing due. Both starts are measured from launching the program until it has printed its address and been stopped again. At last one player opens the next round. Steps that write files varied between the two runs. Something else may have been writing to the drive of the computer, because its free space fell by 24 GB within an hour that included these runs. These are local requests, one after another. They say nothing about a public server.
