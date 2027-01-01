# PocketRealm in Rattle

**[What the whole port has shown so far](findings/README.md).** One report across all releases: what is proved, what is only tested, what was found in the original, what it cost and what is still missing.

**[The online server](online/server/REPORT.md)** (draft, the results follow with the release) replaces the game backend, or [plays beside it](realm/online/SHARED.md) in the same world. It is online at [rattle.pocketrealm.gg](https://rattle.pocketrealm.gg). See how to host it, what the proofs cover and where replies, live messages and database writes differ from [the recorded original](online/README.md). Its base libraries have [a report of their own](online/base/REPORT.md).

**[Play the native game](realm/README.md)** · [What runs in Rattle today](realm/PROGRESS.md) · [The first playable release](realm/results/REPORT.md) · [Application source](realm/app/src/main.rt)

**[Play with a friend on one computer](realm/friends/README.md).** Turn a private invitation into [an account with a password](realm/accounts/README.md) and play your own campaign. Find another player, send a request, and see the shared friendship after restarting. [What the isolation tests found](realm/friends/results/REPORT.md). Then [send a friend a letter](realm/mail/README.md) for 25 gold. You can also [compare your ranks](realm/standings/README.md), [fight a world boss together](realm/encounters/README.md), [trade its trophies with Vex](realm/vex/README.md) and [bet at one roulette table](realm/casino/README.md). From level 10 you can [attack each other in the Arena](realm/pvp/README.md), even while your opponent is away. [Found a guild](realm/guilds/README.md) and [take it on an expedition](realm/raids/README.md). Every Monday the best of the week win crowns, and the host can [open a season](realm/seasons/README.md) in which everybody starts anew.

**[Explore all eleven locations](realm/atlas/README.md).** [Create a character at Forest Edge](realm/arrival/README.md) or continue your existing game in Millbrook. [A guide](realm/tutorial/README.md) leads new characters from their first weapon to their first craft. From the first exploration on, only the action itself completes a step. [Gather supplies](realm/field/README.md). [Choose a sword, bow or staff](realm/styles/README.md) and [learn a talent](realm/talents/README.md). [Build a combat template](realm/rotations/README.md) and [fight with the actions you chose](realm/tactics/README.md). [Take your rotation into ambushes](realm/ambushes/README.md), hunt across nine wilderness regions, find routes to Thornwall and make your way to the Sunken Ruins. You can also [explore for hidden caches](realm/trail/README.md) and [clear sites across the map](realm/vault/README.md), one room at a time or [round by round](realm/siteplay/README.md). [Spend earned character points](realm/attributes/README.md) and [the ones achievements pay](realm/rewards/README.md), [wear your finds and browse the gear catalog](realm/outfit/README.md) or [make space in the stash](realm/pack/README.md). [Browse 196 recipes](realm/artisan/README.md), brew potions or [make and equip a Copper Helm](realm/smith/README.md) from ore you mined. [Visit the Forge](realm/forge/README.md) to improve the result. [Track achievements and equip titles](realm/badges/README.md) and [earn a legendary item from each enemy family](realm/gifts/README.md). [Open the quest board](realm/quests/README.md) to earn tokens as you play, then [spend them on scrolls](realm/tokens/README.md). [Look at the world events](realm/worldevents/README.md) before you set out, because they change enemies and gathering for a few hours. The same native Rattle executable serves the local game and keeps your campaign, with no Node process at runtime.

**What did the migration change?** Read about [the weekly crowns that depend on two minutes](realm/seasons/results/REPORT.md), [the guild that loses every bonus without a tax](realm/guilds/results/REPORT.md), [the expedition shop that sells nothing](realm/raids/results/REPORT.md), [the won attack that ends in an error](realm/pvp/results/REPORT.md), [the room fight that can stop after any round](realm/siteplay/results/REPORT.md), [the right password that gave itself away](realm/accounts/results/REPORT.md), [the roulette number that nobody can look up early](realm/casino/results/REPORT.md), [the reroll that wipes a boss stone for good](realm/vex/results/REPORT.md), [the drop events that do nothing](realm/worldevents/results/REPORT.md), [the boss round that starts with nobody online](realm/encounters/results/REPORT.md), [the player below the top 25 who still has a rank](realm/standings/results/REPORT.md), [one paid letter saved across two files](realm/mail/results/REPORT.md), [the legendary reward that arrived in a full backpack](realm/gifts/results/REPORT.md), [the earned point that broke the character screen](realm/rewards/results/REPORT.md), [why Prospector appears last](realm/badges/results/REPORT.md), [when Protection gets spent](realm/tokens/results/REPORT.md), [what happens to an unclaimed quest at midnight](realm/quests/results/REPORT.md), [what a free upgrade costs](realm/forge/results/REPORT.md), [the fraction that changes the next fight](realm/ambushes/results/REPORT.md), [the extra rolls behind crafted equipment](realm/smith/results/REPORT.md), [the order of crafting charges and supplies](realm/artisan/results/REPORT.md), [mixed-skill hunts and rounding](realm/tactics/results/REPORT.md), [conditional actions and fallback](realm/rotations/results/REPORT.md), [the shared talent budget](realm/talents/results/REPORT.md), [the original starting grants](realm/arrival/results/REPORT.md), [how an unarmed fight chooses a skill](realm/styles/results/REPORT.md), [which equipment you can actually use](realm/outfit/results/REPORT.md), [how Vitality changes earlier regeneration](realm/attributes/results/REPORT.md), [winning a room at zero HP](realm/vault/results/REPORT.md), [travel costs and ambushes](realm/atlas/results/REPORT.md), [the chest that listed unclaimed gear](realm/pack/results/REPORT.md), [equipment in combat](realm/kit/results/REPORT.md), [direct fights](realm/wilds/results/REPORT.md), [exploration](realm/trail/results/REPORT.md), [crafting](realm/workshop/results/REPORT.md) and [the first trip](realm/field/results/REPORT.md).

The goal is to run PocketRealm in Rattle, from the rules to the services, saved state and player screens. The [whole-game map](appmap/README.md) groups the work by feature. Its [HTTP index](appmap/HANDLERS.md) links all 278 method and path pairs to the original game source.

**[What the later studies found](synthesis/README.md)** · [Results and evidence for PRs #32–48](synthesis/RESULTS.md#study-links) · [Index for PRs #1–42](reports/README.md)

In warm runs Rattle beat numeric Node on seven of the fourteen later workloads. Node won the other seven. Rust was fastest of the three on thirteen. The research covers bounded numerical behavior for all 138 public engine names. The game at [www.pocketrealm.gg](https://www.pocketrealm.gg) still runs TypeScript.

**[The first service substitution](turnbridge/README.md)** ran the original PocketRealm turn service against a verified Rattle calculator. Both transports passed all 46 original tests. The [measurements and outage test](turnbridge/results/REPORT.md) explain why the same design is risky on a live request path.

[Running proof controls in parallel](proofbatch/README.md) reduced a set of 21 deliberate changes from 368 to 133 seconds. Every individual rejection still needs the expected diagnostic.

The [cross-study report](evidence/README.md) compares 28 workloads on numeric Node, Rust and Rattle. It covers warm performance, process overhead, memory, build time and a rule that passed verification but failed against the game.

The [migration ledger](migration/README.md) maps every public runtime export of the pinned game engine to a bounded rule, partial coverage, a fixture observation or an open task. Each linked experiment describes what was proved and what was tested.

| Experiment | What the evidence shows |
|---|---|
| [Pure spending](#what-the-proof-caught) | A one-character change rejected exact spends. The verifier supplied balance 1, cost 1. |
| [Turn regeneration](regen/README.md) | A faulty wait passed all 28 original tests and failed the proof. Two algorithms satisfied the same contract. |
| [Recorded raid round](raid/README.md) | One binary64 rounding difference can reverse which side survives a round. |
| [Inventory and capacity](inventory/README.md) | A loop invariant covers arbitrary stack lists. Calling a separate worker over a pipe dominated the calculation. |
| [Sale pricing and accounting](sales/README.md) | Checked proceeds can exceed the signed storage limit. The quote preserves the game's rounding order. |
| [Turn-bank writes and retries](bank/README.md) | A tier change can make even a refund reduce stored turns. The checked rules retain the observed behavior. |
| [Health, stamina, mana and tax](resources/README.md) | Rounding can charge 16 turns for a 15-turn rest. The replay preserves exact binary64 results. |
| [Skill and character XP](progression/README.md) | Rounding a 15% boost can leave a player one XP short of a level-up. Binary search helped Rattle and slowed Rust in this [benchmark](progression/results/REPORT.md). |
| [Gathering and crafting rolls](rolls/README.md) | A critical craft samples a bonus it discards. Keeping those draws matters when replaying the next item. |
| [Equipment drops and forging](rarity/README.md) | The buff a forge response names can differ from what the service consumes. [Report and timings](rarity/results/REPORT.md) |
| [Equipment bonuses](bonuses/README.md) | Repeated picks stack. Reordering their addition can change the stored bits. [Report and timings](bonuses/results/REPORT.md) |
| [After combat](escape/README.md) | A one-HP rounding difference can consume another enemy draw. [Report and timings](escape/results/REPORT.md) |
| [World events and gathering](events/README.md) | A bonus can exceed node capacity after clipping. Reordering penalties can cost another turn. [Report](events/results/REPORT.md) |
| [Encounter chests](chests/README.md) | A successful recipe test can still lead to an advanced item when all recipes are known. [Report](chests/results/REPORT.md) |
| [Encounter layouts and roles](roles/README.md) | The elite count can be right even when the wrong rooms hold those elites. [Report](roles/results/REPORT.md) |
| [Threat and taunts](threat/README.md) | Restoring scores without timers can change the boss’s next target and keep the bonus after expiry. [Report](threat/results/REPORT.md) |
| [Combat actions](actions/README.md) | A nominal 29% can trigger a below-29% rule. A named buff can also pass a debuff test. [Report](actions/results/REPORT.md) |
| [Stats and damage](damage/README.md) | Changing the order of four glove bonus amounts can turn a 100-damage hit into a 150-damage critical on the same draw. [Report](damage/results/REPORT.md) |
| [Hit probabilities](accuracy/README.md) | The native power operation passed its proof and changed 24 hit chances. Nineteen separating inputs lie on the pinned Node random grid. [Report](accuracy/results/REPORT.md) |
| [Exploration and previews](exploration/README.md) | A 9.52% exit preview can accompany an 86.74% simulation probability. Skipping an exit draw can change the next turn. [Report](exploration/results/REPORT.md) |
| [Spawn tiers and selection](spawns/README.md) | The same roll can choose tier three in direct combat and tier one in an ambush. A zero weight can still win. [Report](spawns/results/REPORT.md) |
| [Monster prefixes](prefixes/README.md) | Applying an event before a prefix can leave 76 HP instead of 77. The same order change can affect generated spells. [Report](prefixes/results/REPORT.md) |
| [Monster spell templates](templates/README.md) | A one-character rename can replace an attack with a heal and reverse the winner. [Full battle probes](templates/results/REPORT.md) |
| [Group healing](support/README.md) | After an unavailable potion, Heal Ally can heal its caster and apply the resource adjustment twice. [Raid probe](support/results/REPORT.md) |
| [Virtual wheel](roulette/README.md) | The game stores `12.9` and interprets it as 12. A rejected placement can also trigger settlement of the prior round. [Report](roulette/results/REPORT.md) |
| [Signed time and valid amounts](accrual/README.md) | A timestamp one millisecond ahead can yield −2 Champion turns. A mock refund then proposed −1. [Report](accrual/results/REPORT.md) |
| [Expedition generation](expedition/README.md) | Copying boss state through JSON changes the phase sequence at quarter HP. Only tier one has a theme in the pinned game. [Report](expedition/results/REPORT.md) |
| [World boss rounds](boss/README.md) | A verified potion rule failed 183 rounds. A corrected rule matched the unchanged grid. At a damage tie, historical row order changed kill credit. [Report](boss/results/REPORT.md) |
| [Complete duels](duel/README.md) | A fighter can pay for an action that never executes. The order of poison and healing can reverse the winner. [Battle traces and timings](duel/results/REPORT.md) |
| [Native power compatibility](power/README.md) | A verified calculation matched 885,248 powers on the pinned Linux runtime. Matching it cost 54–57% more warm time than built-in Rattle in the hit benchmark. [Report](power/results/REPORT.md) |
| [Hit and preview composition](curves/README.md) | The first test revision accepted the wrong sign of zero. Corrected proofs cover caller inputs through all returned numerical fields. [Report](curves/results/REPORT.md) |
| [Node to native battle worker](bridge/README.md) | A single full trace across the binary pipe took about 33 µs. Batching 64 lowered this to about 5 µs per fight. In-process numeric Node remained faster. [Report](bridge/results/REPORT.md) |
| [Craft and stored bonuses](craft/README.md) | Removing a discarded pair of draws can turn the next common item into an epic one. Skipping unused slots saved 15.5–18.7% across the warm comparisons. [Report](craft/results/REPORT.md) |
| [Full exploration sequences](traversal/README.md) | Restarting halfway can preserve every visible event but change the next draw. The checked continuation keeps both discovery flags and the cursor. [Report](traversal/results/REPORT.md) |
| [Party action assignments](participants/README.md) | Sorting slots by reversed metadata changed 14,152 actual action IDs. Checking only relevant effects saved 30.6–30.7% of warm compute time. [Report](participants/results/REPORT.md) |
| [Full supportive phase](healing/README.md) | Swapping two healers changed a raid from 60 HP restored to 30 at the same mana cost. The complete checked traversal took 23–26% longer than the earlier Rattle worker. [Report](healing/results/REPORT.md) |
| [Ordered encounter roles](assignment/README.md) | Increasing the elite chance cost an existing mob its elite role in 436 of 10,624 paired comparisons. With the same draws, numeric Node beat the full Rattle worker on all 256 measured warm passes. [Report](assignment/results/REPORT.md) |
| [Travel spawn filtering](roster/README.md) | Unlocking an empty tier can change the mob picked on the same draw. Skipping scans saved 14.0–16.6% on generated pools. The default table always has an unlocked tier at nonnegative progress. [Report](roster/results/REPORT.md) |
| [Rolling XP and scroll uses](windows/README.md) | One combat reward used three scroll charges. A capped skill consumed the last use before a fresh one received XP. [Service probes and timing](windows/results/REPORT.md) |
| [Raw wheel values](bets/README.md) | One last decimal digit changes which split the game accepts. Numeric Node and Rust had lower warm medians than the verified parser. [Examples and times](bets/results/REPORT.md) |
| [Whole expeditions](rooms/README.md) | Changing the elite room can change total HP by 180 on one tape. Over every two-choice tape the four positions give identical distributions. [Figure and full comparison](rooms/results/REPORT.md) |
| [Ordered monster spells](spellbook/README.md) | Weak adds no spells. Reordering two spells with the same name reversed a fight with fixed stats. Numeric Node beat Rattle in all 256 warm passes. [Traces and timings](spellbook/results/REPORT.md) |
| [Complete monster rotations](rotation/README.md) | A spell outside the rotation can supply the winning definition. Shortening the names on one of 8,192 records cut Rattle’s batch time by 61.0%. [Figure and measurements](rotation/results/REPORT.md) |
| [Verified battle loop](battle/README.md) | An extra point of stamina can turn a win into a loss. The verified loop reproduced every recorded round but took longer than the earlier step-based program. [Outcome chart and timings](battle/results/REPORT.md) |
| [Whole world boss rounds](bossround/README.md) | A one-point change in healing can decide whether the healer dies. Party order changed the target on all 301 threat ties in a paired grid. [Results and timings](bossround/results/REPORT.md) |
| [Full group raid rounds](raidround/README.md) | Pinning an enemy can move a hit to a different attacker. Keeping the rolls assigned to each enemy changes which individual players appear to benefit. [Draw diagram and evidence](raidround/results/REPORT.md) |

The [regeneration](regen/results/REPORT.md), [raid](raid/results/REPORT.md), [inventory](inventory/results/REPORT.md), [sales](sales/results/REPORT.md), [turn-bank](bank/results/REPORT.md), [rest](resources/results/REPORT.md), [XP](progression/results/REPORT.md) and [crafting roll](rolls/results/REPORT.md) benchmarks include conventional Rust and numeric Node controls. The fastest native implementation depends on the rule and input order. Each experiment uses offline inputs and records its own proof boundary.

The first experiment ports [PocketRealm's TypeScript `spendTurns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.ts) to [Anthropic's Rattle](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). A player with one turn left can spend it. A player with no turns left cannot. The distinction makes a useful test of what the verifier can catch.

## What the proof caught

The [implementation](src/lib.rt) takes a displayed balance and a positive cost, both unsigned 32-bit integers. The [formal specification](specs/Lib.antt) uses natural numbers to describe the answer. An unaffordable spend must fail. A successful spend must leave a balance that adds back to the original when the cost is restored. Spending exactly the balance must succeed and leave zero.

We kept the [contract](CONTRACT.md) and [proof tactic](proofs/Lib.antt) fixed while changing the implementation.

| Implementation | Verifier result | Boundary tests |
|---|---|---|
| Reject when `balance < cost`, otherwise subtract | Passed | Passed |
| Reject when `balance <= cost`, otherwise subtract | Failed two obligations | Build stopped before tests |
| Use `balance.checked_sub(cost)` | Passed | Passed |

For the faulty change, the verifier supplied **balance 1, cost 1**. The code returned `None` where the contract required `Some(0)`. Making the same change in the TypeScript reference exposed 113,189 differences on the test grid, starting at row 8.

<details>
<summary>Selected lines from the failed proof on 22 December</summary>

```text
goal returns-clause-outcome, line 8 : ⟦specs.Spend balance cost result⟧ where balance = args.balance, cost = args.cost, result = if-balance-cost.value
  -- The hypotheses hold, and the goal fails, where it asks for `Prim.Native.Nat.◌<◌ known.args.balance known.args.cost`, at `known.args.balance` = `1`, `known.args.cost` = `1`, `known.if-balance-cost.value` = `std.Option.none`
goal returns-clause-exact, line 8 : ⟦balance ≡ cost → result ≡ Some 0⟧ where balance = args.balance, cost = args.cost, result = if-balance-cost.value
  -- The hypotheses hold, and the goal fails, where it asks for `std.Path.◌≡◌ known.if-balance-cost.value (std.Option.some 0)`, at `known.if-balance-cost.value` = `std.Option.none`
  -- `known.args.balance` = `1`, `known.args.cost` = `1`
if a goal is false, fix the code, its contract or an invariant
```

</details>

The proof concerns the total Rattle function for the stated inputs, subject to [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). The caller must reject zero cost. Agreement with TypeScript is a separate empirical check. The proof does not cover the adapters, turn regeneration, storage or concurrent requests.

## Measured results

On 22 December 2026, the original guarded implementation matched every TypeScript result in a million-row replay. The grid contains **3,987 distinct balance and cost pairs**. There were 276,144 unaffordable spends, 113,189 exact spends and 610,667 spends with a positive remainder. The alternative `checked_sub` version only ran the proof and boundary tests.

| Median per 1,000,000 spends | TypeScript on Node 24.24.0 | Rattle O3 | Node / Rattle |
|---|---:|---:|---:|
| Warm computation, original order | 4.665 ms | 0.479 ms | 9.75× |
| Warm computation, shuffled | 6.722 ms | 0.499 ms | 13.47× |
| Fresh process through file output and exit | 285.347 ms | 90.886 ms | 3.14× |
| Fresh worker peak resident memory through output | 138.58 MiB | 11.72 MiB | 11.82× |

**The original-order difference was 4.19 ms per million spends.** These numbers say little about the latency a player would see. There is no HTTP request or database transaction in the timed workload. Both the order of the inputs and the choice of runtime affect the comparison. We have yet to measure the cost of generating or maintaining either implementation.

### Check the numbers in seconds

Run this from the repository root with Python 3.11 or later. It reads the [paired samples](results/samples.json) using only the standard library and prints medians, quartiles and ratios.

```sh
python3 results/check.py
```

### How the measurements were taken

- Both [Node](measure/typescript.mjs) and [Rattle](bench/src/main.rt) ran on the same logical CPU of a Ryzen 7 5700X3D under Ubuntu 24.04 on WSL 2. The [Rattle target](bench/BUILD.bazel) used whole-program O3 with fallback disabled. Compilation finished before timing.
- Each warm pass read two in-memory arrays, applied the rule and wrote the results to a reusable buffer. We alternated the engines, discarded 20 warm-up passes per worker and timed 20 more. Four process pairs per input order gave 80 pairs per order. Rattle finished first in all 160 pairs. The second order used shuffle seed `20261222`.
- Every pass checked a sum of 24,412,964,096 outside the warm timer. Every worker wrote a full result file for a digest check. Both orders matched. The ratios divide the unrounded medians.
- The fresh-process test used 12 pairs after a discarded pair on the original grid with a warm filesystem cache. It includes direct TypeScript loading, different parsers and output formatting, one compute pass, checks and shutdown.
- We discarded the first memory readings because the launcher reported the same peak for every process. A separate run with the same executables and input measured each worker's Linux `VmHWM` after output and before exit, over 12 fresh pairs. This includes the runtime, arrays and I/O. The [reproduction harness](measure/compare.py) now reads that value during each launch, so fresh-process timings on a rerun also include the probe.

## Reproduce from source

For the [one-on-one raid experiment](raid/README.md), follow the source and compiler setup here, then use the raid instructions. A one-point rounding difference can reverse which side survives. The comparison covers recorded draws and a bounded set of actions.

Use a Linux x86-64 filesystem with AVX2, including a Linux home directory on WSL 2. Allow several hours, about 32 GiB of RAM and at least 10 GB of disk space plus caches for the compiler build. The recorded bootstrap took 3 h 24 min. Stages 4 and 5 and the installed compiler matched byte for byte.

The reference run used Bash, Git, GNU coreutils, GCC, musl-tools, rustup, Python 3.12.3, [Node 24.24.0](https://nodejs.org/dist/v24.24.0/) as `node` and [Bazelisk 1.31.0](https://github.com/bazelbuild/bazelisk/releases/tag/v1.31.0) as `bazel`. The project pins Bazel 9.3.1. Follow the [upstream prerequisites](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source). Turn spending needs no game server, database, npm install or player data. The raid reference uses esbuild 0.27.2.

### 1. Pin both source trees

```bash
git clone https://github.com/Clar17y/PocketRealm-Rattle.git
cd PocketRealm-Rattle
git clone https://github.com/Clar17y/PocketRealm.git game
git -C game switch --detach 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31
git clone https://github.com/anthropics/rattle.git deps/rattle
git -C deps/rattle switch --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
bash scripts/prepare.sh
```

The [baseline](measure/pocketrealm-baseline.mjs) compares the pinned TypeScript calculator against an independent integer model. The [projection](replay/project.py) checks the reference file hashes and extracts just the displayed balance, positive cost and expected result for spending. Generated inputs and outputs go in `ordered/`.

### 2. Build the compiler once

Skip this step if the pinned checkout already contains a completed bootstrap. Keep the stage binaries so the scripts can compare them.

```bash
(
  set -e
  cd deps/rattle/antt
  rustup toolchain install nightly-2026-08-15 --profile minimal \
    --component clippy --component rustfmt --target x86_64-unknown-linux-musl
  rustup target add x86_64-unknown-linux-musl
  cd ../rattle
  ./bootstrap.sh
)
```

### 3. Verify, replay and measure

```bash
bash scripts/verify.sh
bash scripts/benchmark.sh
```

[Verification](scripts/verify.sh) builds the library, runs the boundary tests, compares all one million rows byte for byte and exercises both code changes in temporary packages. The intentional failure must contain the expected counterexample. Inspect `ordered/mutant.log` for the diagnostic.

[Benchmarking](scripts/benchmark.sh) builds the optimised executable and runs both input orders. The local reports `results.json` and `results.md` are regenerated on each run. The recorded samples under `results/` stay intact.

## What the next proof covers

A simulated free account with 86,400 stored turns returned 64,800 on its first read with no time elapsed. The [regeneration contract](regen/CONTRACT.md) preserves that observation. Whether to protect the starting grant is still a product decision. The same distinction applies to the saved fraction after spending and to the difference between a whole-tick wait and elapsed wall time.

After the setup above, run `bash scripts/verify-regeneration.sh` to check the read rules, both replays, mutation controls and the alternative implementation. For the performance comparison, run `bash scripts/benchmark-regeneration.sh` with Rust available, followed by `python3 regen/results/check.py ordered/regeneration.json --verify-sources`. To inspect the recorded results without building anything, run `python3 regen/results/check.py`.

## Licence

This repository has the same [MIT licence](LICENSE) as the [original game](https://github.com/Clar17y/PocketRealm/blob/dc916935cdf129cf812ec6dba1092318e9fe2827/LICENSE). Three parts come from other people and keep their own terms:

| Part | Origin | Licence |
|---|---|---|
| The 77 source files in [`realm/foreign/openrattle`](realm/foreign/openrattle/README.md) | [Open Rattle](https://github.com/openrattleorg/rattle/tree/f9cd6f89d1423695806cc7320c71807d98fb471c/stack), a modified version of Rattle | [Apache 2.0](realm/foreign/openrattle/LICENSE), with its [notice](realm/foreign/openrattle/NOTICE) |
| The method and the number tables of the [power function](power/README.md) | [Arm Optimized Routines](https://github.com/ARM-software/optimized-routines/tree/v23.01/math) | [MIT, Arm Limited](power/CONTRACT.md#source-and-license) |
| The common passwords that the [accounts](realm/accounts/src/common.rt) and the [online server](realm/api/src/common.rt) refuse | The original game, which names [SecLists](https://github.com/danielmiessler/SecLists/tree/7c705045d1316d86fb2dfbaa4ee349d9eba010c3) as a source | [MIT](https://github.com/danielmiessler/SecLists/blob/7c705045d1316d86fb2dfbaa4ee349d9eba010c3/LICENSE), Copyright (c) 2018 Daniel Miessler, with the permission text of our [LICENSE](LICENSE) |

A few published test values, such as those for [bcrypt](realm/bcrypt/src/tests.rt), are named where they are used. Rattle itself and the packages that builds and tests download are not part of this repository.
