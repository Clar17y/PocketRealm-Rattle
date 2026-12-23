# When one point of damage changes the winner

22 December 2026 · One player, one mob, recorded draws

On row **6,430** the player has one HP, the opponent has two, and both have 400 defence. The player lands a non-critical hit for 10 raw damage. The existing game evaluates `10 * (1 - 400 / 500)` as 1.9999999999999996 and floors it to **1**. The mob survives, retaliates and kills the player. Rewriting the expression as exact integer division gives **2**, so the mob dies before it can act.

| Observed field | Pinned game and verified Rattle | Exact rational control |
|---|---:|---:|
| Player damage | 1 | 2 |
| Consumed draw tags | 12345 | 123 |
| Counter damage | 1 | 0 |
| Final player HP | 0 | 1 |
| Final mob HP | 1 | 0 |
| Threat after taunt expiry | 0 | 1 |

The exact-rational control changed at least one field on **18,310 of 1,000,000** selected rounds. It changed the draw trace on 1,081, the wipe flag on 648 and the room-clear flag on 362. In 36 cases it turned a wipe with a surviving mob into a clear with a surviving player. These counts overlap. The grid deliberately samples boundaries and cannot estimate incidence in live play. No gameplay change is proposed.

## Evidence

The [contract](CONTRACT.md) and [formal functions](specs/Lib.antt) were frozen at `b3ed55f`. A separate implementation agent received those files and language references without the expected replay files. Its [implementation](src/lib.rt) passed on the first native attempt with the default tactic. The library and nine test groups passed, followed by a verified, whole-program [O3 executable](replay/BUILD.bazel) with optimization fallback disabled. Its bytes matched the checked verdict. The [tests](src/tests.rt) include 181 assertions.

| Workload | Comparison with the pinned TypeScript | Independent model |
|---|---|---|
| All 2,099,200 raw damage, defence and critical combinations in scope | Exact byte match | 0 differences |
| 1,000,000 individual rounds, including 108,000 boundary combinations | Exact byte match | 0 differences |
| 4,096 encounters, 89,335 linked transitions | Exact byte match | 0 differences |

The [reference generator](reference.mjs) uses [the real resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts), compiled from a Git archive of the pinned revision. The [adapter](game.mjs) records actual callbacks and checks the game logs and terminal flags. It fails on unexpected calls or damage ranges. The generator rejects any call to the default random source. Hit draws are in thousandths with hit probability 1/2. Critical draws specify the callback's Boolean answer.

The [Python model](model.py) uses integers to round each operation to a 53-bit significand, including ties to even. It verifies each row, all damage inputs in order, all seven callback traces and continuity of the linked states. The generated round inputs are deterministic. Each linked encounter ends at death, clearance or 32 rounds. These sequences have no damage-over-time effects. The standalone cases include both ticking and expired effects, 26,164 suppressed retaliations and 28,708 simultaneous deaths. See the [reference summary](results/reference.json), [model findings](results/model.json) and [input and output digests](grids.sha256).

## What was proved

The pure functions are total for the specified unsigned inputs. The armour result equals the fixed sequence of binary64 operations and unsigned truncation with a one-point minimum. The 15 named round clauses determine the player action, response, callback trace, direct and tick damage, both final HPs, stamina, mana, threat, taunt timer and next turn. There are no added axioms or foreign calls. Rattle's [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) apply.

The trace is a value computed from the specified branch decisions. Actual TypeScript callback consumption is checked by replay. The proof does not cover the RNG distribution, the TypeScript implementation, adapters, an arbitrary-length sequence of rounds, other party sizes, other actions, full combat logs or persistence. The comparison exercises a fixed hit probability, one physical attack per side, an exhaustion fallback, optional expiring magic ticks, resource changes and threat. Equipment, target selection across multiple opponents, summons and other effects require additional specifications.

## Challenge the proof

The [control runner](controls.py) edits isolated copies of executable bodies while keeping contracts and tactics unchanged. Each of eight wrong changes reached a failed return obligation. Five produced a concrete verifier example. A missing proof alone cannot identify a bug. The [independent model](results/model.json) supplies a reachable counterexample for every fault by comparing the edited expression with an observed field. Rejected Rattle binaries were never executed.

| Deliberate change | Verifier example | First affected reference case | Changed rows in that grid |
|---|---|---|---:|
| Exhaust at exactly 20 stamina | Yes | Round 1,729, normal hit becomes defend | 30,461 |
| Treat roll 500 as a hit | No | Round 1,873, miss becomes hit | 16,887 |
| Retaliate on an exact kill | No | Round 2,017, skipped response becomes a hit | 5,486 |
| Apply a tick after an exact lethal hit | Helper only, zero starting HP | Round 290, player tick 0 becomes 1 | 9,041 |
| Charge 19 stamina | Yes | Round 1,729, stamina 10 becomes 11 | 780,215 |
| Expire taunt one turn early | Yes | Round 7, threat 499 becomes 0 | 259,367 |
| Add a damage draw on a miss | Yes | Round 37, trace 4 becomes 45 | 486,380 |
| Substitute exact rational armour | No | Normal raw 10, defence 400, damage 1 becomes 2 | 5,967 of 2,099,200 hits |

The positive control computes a critical as the original amount plus its floored half and saturates HP after each source of damage. It also uses saturating timer subtraction. This variant passed the same proof, nine tests and all three byte comparisons. It was not timed.

## Reproduce

Read the [root setup](../README.md#reproduce-from-source) for the pinned compiler and game. On Linux use Node 24.24.0, Python 3.11 or later, Git, tar, Bazel and the existing compiler. The archive bundler needs the game's esbuild 0.27.2. With it already installed in `game/node_modules`, omit the argument to the preparation script. For a separate installation, use a new local directory and keep the generated dependencies out of version control.

```bash
npm install --prefix ordered/raid-tools --no-save --no-audit --no-fund --ignore-scripts esbuild@0.27.2
bash scripts/prepare-raid.sh ordered/raid-tools/node_modules
bash scripts/verify-raid.sh
bash scripts/benchmark-raid.sh
python3 raid/results/check.py ordered/raid/timing.json --verify-sources
```

The benchmark needs Rust. No server, database, live player record or game checkout edit is required. To inspect the measurements without compiling, run `python3 raid/results/check.py` from the repository root. See the [timing report](results/REPORT.md).
