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

| Check | Coverage |
|---|---|
| [Comparison with the original](casino_replay.json) | 33,175 replies, 129 places, 23,865 payments, 231 paid rounds and 21 altered replies that were refused |
| [Played rounds](casino_restart.json) | All 129 buttons paid as their text says, 222 compared replies, 24 altered folders, 4 interrupted payments, 1 interrupted opening, 1 lost reply, 1 race and 1 round on the real clock |
| [Deliberate faults](../../checks/controls.py) | 29 of 29 refused, each in the function and for the rule it breaks |

The proofs cover the exchange, the clock, admission, silence before the wheel stops, payment and both histories. They do not cover request handling, pages or files. For 14 of the 29 faults the checker names the broken rule but prints no counterexample.

## What a player would notice

The first accepted bet starts a round. In the original any look at the table does. The page reloads itself when the round reaches its next step instead of every three seconds. The board also offers the 60 pairs, which the original accepts but does not show. A payment that would exceed the gold limit waits. Achievements, quests and rankings do not use the casino yet.
