# A mining level can buy a combat talent

An adventurer who spends all five starting points has nothing left for a second talent. Increase Mining from level one to six and another five points become available. The character can learn Aimed Shot without carrying a bow. The next tier of Ranged still requires Ranged level 15 and the right earlier talent.

[Player guide](../README.md) · [Rules](../CONTRACT.md) · [Native purchases](../src/lib.rt) · [Build and source files](build.json)

## One balance, four trees

The original [skill point service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/skillPointService.ts) reads all skill levels. It adds five to the sum of each level above one. The available balance is the result minus the costs of all purchased nodes. Raising a character attribute leaves that balance untouched. Individual skill counters are recorded separately.

| Tree | Actions | Passives | Cost for the full tree |
|---|---:|---:|---:|
| Melee | 11 | 7 | 380 |
| Ranged | 11 | 7 | 380 |
| Magic | 13 | 5 | 380 |
| Survival | 3 | 11 | 310 |

The [catalogue check](../../checks/talents.mjs) compares the [native table](../src/data.rt) with the original [definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/talentTreeDefinitions.ts). All 68 nodes together cost 1,450. With fourteen skills at level 100 and Jewelcrafting at 59, the fixture had 1,449 points. The last purchase failed. Jewelcrafting 60 paid for the last point exactly. All fifteen skills at level 100 would yield 1,490.

That last example uses synthetic skill levels. Only eight skills currently earn XP through the local game. Seven processing and crafting skills stay at one, so the local ceiling from those eight trainable skills alone is 797 points. We did not play a character to that ceiling.

## What learning changes

Twelve action IDs are always available. The other 38 come from purchased talent IDs. The action set and every prerequisite are persistent. The [original screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/TalentTree.tsx) also describes thirty passive bonuses. A source search for `passiveBonus` in the pinned API and engine found no application of these descriptions to a calculation. We found no demonstrated numeric effect to port. We kept their costs and dependency links and labelled their effects as previews. This is a source observation, with no proof that an indirect consumer is impossible.

At 360 pixels wide, a new browser character called Kestrel learned Fire Bolt. That used the five available points across all trees and spent no turns. The Survival screen offered no purchase. We confirmed the reset after seeing its price of 50,000 turns. The bank went from 64,800 to 14,800. Magic showed zero learned and we could buy Aimed Shot. A second reset would have required another 35,200 turns. The five original attribute points were still available. This was an isolated browser game before the final rendering cleanup.

The current fight rotation still uses Light Attack. This release migrates the talent state and the choice of available actions. It does not yet execute a player-authored action list.

## Original service comparisons

| Recorded check | Coverage |
|---|---|
| [Talent service](lessons_replay.json) | 742 rows (112 progression, 630 high-level), 68 nodes, 5 joins, 42 gates, 12 default actions, 38 unlocked actions |
| [Creation and play](arrival_compare.json) | 2 games, 4 restarts, 16 snapshots, 8 writes, 15 skills |
| [Talent restart checks](talents_restart.json) | 9 scenarios passed, 15 starters, 23 invalid saves rejected |

The [reference fixture](../../checks/lessons-reference.mjs) runs the pinned service functions against isolated in-memory player rows. Its transaction and turn-debit substitutes check call order and the requested amount. They do not exercise SQL isolation or turn regeneration. Two injected write failures checked rollback in the fixture and are outside the 742 compared rows.

The [replay](../../checks/lessons_replay.mjs) compares 626 distinct request rows, with some repeated during longer sequences. It checks the status, earned, spent and available amounts, turn balance, every allocation and the sorted set of available action IDs. All 58 prerequisite edges were tried with the relevant parent missing. Each of five two-parent choices was tested with each branch absent in turn. Each of 42 combat gates was tested one level short and at the required level. The original service checks for a duplicate before cost, cost before prerequisites and prerequisites before level.

The [campaign suite](../../checks/talents_restart.py) uses the actual game bank and saved files. A character with 49,999 turns and 97 hundredths could not reset after 999 ms. At 1,000 ms the request used exactly 50,000 turns, leaving zero turns and the same 97 hundredths. A separate Champion fixture started with 49,998 and 95 hundredths. The first talent purchase preserved the turn clock. A reset at 2.5 seconds left one turn and 15 hundredths. Neither fixture used paid services.

Other checks include all fifteen initial choices, a purchase racing a reset at the same revision, a lost reply, copied controls across two named characters, a level-up after spending and a previous encounter reopened after the reset. An early test expected a 20-damage hit with a working bow. The [previous threshold fixture](../../checks/styles_restart.py) shows 20 with a broken bow and 21 with a working one. We corrected the expectation and compared the full resulting save.

The creation scenario uses the same reference, starting bytes and expected changes as the [earlier run](../../arrival/results/arrival_compare.json). We compared 263 responses across both executables. The added information on Skills, Character and the post-allocation screen changes the response hash. We stored a [new recording](arrival_compare.json) and left the earlier evidence intact.

## Proof boundaries and build cost

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/220d989425b016a4658a3ced3da77dee70e42c4c) preceded the [rule implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/7fe5c8ca01644052e5d24f1e19d0f6b31fed5dd5) and [initial integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/7ec01393aa3d1088b9d6cbabf2d4094dbaa1d167). The explicit [specifications](../specs/Lib.antt) and postconditions cover individual level credits, the purchase decision including refusal order, eligibility and reset boundaries. The table, persistent masks, UI, simulated service transactions and game integration have empirical checks.

All ten new deliberate changes were refused. Five produced at least one concrete solver example. We originally required examples for all ten. The raw diagnostics distinguished failures without examples from witnessed violations, so we recorded the observed evidence per obligation and repeated the controls. An equivalent comparison passed. Forty changes to the diagnostic records were also rejected.

An early application build could not resolve a generated interface when a chained lookup returned a reference into the constant tree table. A bounded match on the tree index compiled. We later removed one scan of the existing allocations per card. Each page now obtains its choices against one validated balance. A submission still checks the current balance again. A native test compares all 68 displayed offers at the fresh start and at each of 69 successive allocation states, including the empty and complete high-level sets. That is 4,760 comparisons. The restart and timing fixtures share the ordered list of starting choices.

The initial rules and probe builds took 52.63 and 64.21 seconds. The [full verification script](../../../scripts/verify-realm.sh) ran in 2,433.31 seconds with a peak resident set of 1,607,844 KiB and rejected 159 deliberate faults across the game. That run preceded a change to the wording and handling of unconfirmed save writes from the character release. The final build with that change took 142.00 seconds and reported a peak of 4,134,196 KiB. The 1,589,456-byte executable matched its verdict file with no outstanding axiom file.

The final 35 native targets passed 359 tests, including 71 application tests. We repeated the three recorded comparisons and 27 other campaign checks. The ten talent fault targets had already passed after the last change to the talent library. These incremental builds used a shared cache, with other work running at the same time. They do not estimate clean compilation, drafting or review effort. Different automated workers produced the catalogue, rules, independent replay, player pages and HTTP checks. We did not measure a human development baseline.

## Local requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/talents_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Tree (ms) | 128 | 0.3762 | 0.4832 | 0.3747 | 0.4512 |
| Purchase (ms) | 128 | 3.3843 | 3.6693 | 3.0375 | 3.2728 |
| Ownership replay (ms) | 128 | 0.3738 | 0.4613 | 0.3751 | 0.4599 |
| Reset (ms) | 128 | 3.3866 | 4.1257 | 3.0572 | 3.2490 |
| Ready (ms) | 8 | 0.5727 | 0.8183 | 0.6283 | 0.7554 |
| First talents response (ms) | 8 | 0.9874 | 2.2371 | 1.0223 | 2.0468 |
| Process elapsed (ms) | 8 | 452.6218 | 514.0612 | 429.6338 | 436.8180 |
| Server peak (KiB) | 8 | 1764.0 | 1768 | 1766.0 | 1772 |

Each run used eight new server processes on Linux CPUs 14 and 15. Each process created twenty named adventurers and cycled through all four trees. The first four cycles warmed the process. Each cycle read a tree, bought a talent, read the tree again to verify ownership and reset the character. Ten purchases per process were actions and ten were passives, including warmups. The driver checked the saved bytes, ownership, choice of tree and the 14,800-turn balance after each reset. It tried stale forms after the timed section.

Each request time includes connecting over loopback and receiving the complete response. The process duration also includes opening the directory, creating characters and checking files. Peak memory uses the server's Linux VmHWM. With eight processes the nearest-rank p95 is the largest value. There is no remote database, network or browser timing in this experiment. The figures cannot establish a speedup over a deployed TypeScript service.

## Storage limits

The game uses a compact four-mask purchase record. It retains the template guide position after a reset even when the masks are empty. Reads reject unknown bits, unmet dependencies, unmet combat levels and overspending. File checks do not protect against someone with permission to replace a local save with another valid one. The single-player directory, 64 KiB per-file limit and absence of authentication still apply.
