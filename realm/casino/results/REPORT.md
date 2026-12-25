# A number that nobody can look up early

This is a draft. It describes a local build that has not been reviewed or measured.

Two copies of the same group game differed only in the hidden word that decides the round, and the two words stand for different numbers. Three players opened fifteen addresses each and sent forms that the game must refuse, at four moments before the wheel stopped. **All 222 replies were the same in both games**, apart from the random parts of addresses and forms.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Native rules](../src/lib.rt) · [Character record](../../app/src/casino_log.rt) · [Shared table](../../app/src/casino_store.rt)

## Where the original loses a stake

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts) settles a round when somebody asks for it between 60 and 70 seconds after its start. If nobody does, the round disappears and its stakes are gone. The comparison plays this case with the pinned code. The same happens to a whole table when one payment does not fit into the gold column.

Here every player's own file keeps the bets and a copy of their round. That file is enough to work out the payment, so a restart, a second look or another player's error cannot change it. A group pays when its clock passes the end. A solo character sees the payment at once and saves it with the next action.

## Who writes what

The first bet of a round writes the shared table and then the player's file. If the game stops in between, a round without bets remains and nobody has paid. All other actions write one file. The [recovery cases](../../checks/casino_restart.py) construct these states and compare every byte with an undisturbed game. They do not stop the program inside a write and do not simulate a loss of power.

At startup every player's copy of the last round must fit the table. The game refused 24 altered folders without writing anything. This check cannot detect an operator who restores a complete older backup. Whoever can read the save files during a round can work out its number.

## What the chance is based on

The number comes from the original formula. The original draws from JavaScript's `Math.random` after the round. Here the operating system supplies a new 32-bit word before the first bet. The game's own generator would have been a poor choice. In each of three trials, seven public results in a row left only one possible state. We make no claim about the quality of the operating system's generator.

## Evidence

| Recorded check | Coverage |
|---|---|
| [Comparison with the original](casino_replay.json) | 33,175 replies, 129 places, 23,865 payments, 231 paid rounds and 21 altered replies that were refused |
| [Every button](casino_restart.json) | 129 places played over HTTP, with payment, history and balance as the button says |
| [Before the wheel stops](casino_restart.json) | 222 replies compared between two games with different numbers |
| [Interrupted saves](casino_restart.json) | 4 states of the payments and 1 of an opened round, 1 lost reply and 1 race |
| [Full save files](casino_restart.json) | 2 files without room for the payment. One drops its empty sites, the other waits for room |
| [Damaged files](casino_restart.json) | 24 altered folders, all refused |
| [Real clock](casino_restart.json) | 1 round that is paid without a request |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The proofs cover the exchange, the clock, admission, silence before the wheel stops, payment and both histories. They do not cover request handling, pages or files. All 29 new deliberate faults were refused, 15 of them with a printed counterexample. For the other 14 the checker names the broken rule. Each was refused in the function that it changes. The [fault checks](../../checks/controls.py) also alter each failure log in four ways, and all 116 altered copies were refused.

Rounds and saves are synthetic. The [benchmark](../../checks/casino_bench.py) for groups of 2, 8 and 32 players is ready, but its timings have not been recorded.

## What a player would notice

The first accepted bet starts a round. In the original any look at the table does. The page reloads itself when the round reaches its next step instead of every three seconds. The board also offers the 60 pairs, which the original accepts but does not show. A payment waits if it would exceed the gold limit or if a full save file has no empty sites to drop. Achievements, quests and rankings do not use the casino yet.
