# When Heal Ally heals the caster

An ordinary Heal Ally restored 30 HP to B and left A with 70 mana. A potion fallback to the same spell restored 30 HP to A and left A with 40 mana. Both actions were recorded as `heal_ally`. The [pinned raid resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts) produced these results with a single enemy forced to miss.

| Requested action | A HP | B HP | A stamina | A mana | Threat added to A | Potions used |
|---|---:|---:|---:|---:|---:|---:|
| Heal Ally | 60 | 40 | 50 | 70 | 15 | 0 |
| HP potion, empty inventory | 90 | 10 | 60 | 40 | 15 | 0 |
| HP potion, blocked by sickness | 90 | 10 | 60 | 40 | 15 | 0 |
| HP potion, available | 80 | 10 | 45 | 100 | 0 | 1 |

A started at 60 of 100 HP, 40 stamina and 100 mana. B started at 10 HP and was the explicit target. The conditional slot requested the potion when A was below 95% HP. Its alternate was Heal Ally. The [four paths](../raid.mjs) also ran at 34, 35 and 50 starting mana.

### Why both the target and cost change

The [ordinary support phase](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts#L208-L225) supplies the full party. The [potion fallback](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver/outcomePhases.ts#L320-L349) calls the support helper with one-element arrays containing only A. B cannot be found. With no other live ally in that list the helper falls back to A.

The fallback code deducts 35 mana and regenerates five before calling the helper. It also regenerates ten stamina. The [regular cost pass](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts#L252-L279) processes the same replacement action again because it was not marked paid. Mana goes from 100 to 70 to 40. Stamina goes from 40 to 50 to 60. The template advances once.

At 34 mana the alternate is unaffordable. The failed potion stays selected and no healing occurs. At 35 or 50 the alternate is affordable once, then the two passes leave a negative internal value that the returned participant record clips to zero. [All sixteen results](raid.json). These are offline resolver observations. We did not test real inventory updates, storage constraints or how a saved player's state is reloaded.

## Earlier heals affect later targets

The [group fixture](../reference.mjs) calls the same original helper on each party. It records final HP, manual or automatic ally target, actual healing and the caster’s threat in half points. Self-heal keeps the separate ally-target field unset. A live manual target is honored even when full, and it may be the caster.

* With two casters at 60 and 70 HP and allies at 10 and 11, the first caster raises 10 to 40. The second now selects 11, leaving the allies at 40 and 41.
* Starting the second ally at 40 instead creates a tie after the first heal. The earlier slot wins again, leaving 70 and 40.
* A player at 10 of 11 HP is selected before one at 11 of 1,000. The first gains one HP. The helper compares absolute HP.

The [independent model](../model.py) changed one rule at a time and compared all final fields. Of 30,000 designed parties, using initial HP for every automatic target changed 1,210 results. Using the lowest health fraction changed 5,848. Computing percentage healing from the target’s maximum instead of the caster’s changed 12,758. These counts overlap and cannot estimate player incidence.

## Signed changes and proof boundary

The grid contains 147,096 participant records and 8,828 second-round requests generated from the preceding HP and threat outputs. A total of 52,338 actions changed HP. There were 10,102 ally target records with no HP change and 9,996 nonzero changes without a matching threat entry. The latter retain a comparison marker for the absent row. A long case placed the only other live player last in a 4,096-person list.

In 316 synthetic cases an above-cap target caused negative healing and a negative final threat score. For example, a target starting at 120 with maximum 100 ends at 100. The true change is −20 and the caster’s threat drops by ten. These starting balances are deliberate boundary probes. No claim is made about their reachability.

The [contract](../CONTRACT.md) represents each signed result by positive and negative parts. The per-caster proof enforces conservation of HP change, saturation at the target cap and preservation of positive HP for a live target with a positive cap. The latter justifies consulting current liveness during the ordered scan. The caller is still responsible for pairing IDs and states. Both checked O3 variants and the independent model matched every grouped result. A separate test verified missing optional healing fields against explicit zero.

The [alternate](../controls.py) combines skip conditions and uses the built-in minimum. Six native groups passed for both programs. Twelve single changes failed the expected goals in two runs. Three printed solver assignments. The checker refused 48 altered diagnostics per run.

## Compute benchmark

Each worker restores starting HP, clears prior action outputs, processes every participant and stores the complete final projection. The game helper creates a live-ID set and searches objects by player ID. It receives mutable game-shaped objects. The three numerical paths use one-based indices and preallocated arrays. Numeric indices already identify the target and corresponding threat row. The full raid probe is outside the timing. The table shows median ms per 30,000 parties (147,096 participants) with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 21.478 (20.960–22.013) | 22.993 (22.343–23.844) |
| Numeric Node | 4.753 (4.647–4.903) | 4.859 (4.772–5.039) |
| Rust | 2.018 (1.992–2.104) | 2.094 (2.059–2.178) |
| Rattle | 2.011 (1.983–2.088) | 2.118 (2.088–2.191) |

The original helper projection took **10.68×** and **10.86×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.36×** and **2.29×**. Rust led Rattle in **54 of 128 ordered** and **74 of 128 shuffled** pairs. The two native medians were within 1.2% of each other on both orders. Numeric Node also avoided the string-based object lookups.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 227.364 | 357.288 | 61.312 | 732.538 | 265.32 |
| ordered | Numeric Node | 230.068 | 84.563 | 18.252 | 386.653 | 119.87 |
| ordered | Rust | 0.858 | 15.472 | 2.015 | 43.972 | 11.77 |
| ordered | Rattle | 0.447 | 18.580 | 1.966 | 37.438 | 12.43 |
| shuffled | Game projection | 233.055 | 339.167 | 61.416 | 709.693 | 250.64 |
| shuffled | Numeric Node | 232.407 | 79.294 | 11.869 | 377.756 | 119.44 |
| shuffled | Rust | 0.863 | 15.481 | 2.118 | 43.848 | 11.79 |
| shuffled | Rattle | 0.437 | 18.769 | 2.121 | 37.689 | 12.43 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 975,498,089. The checksum sums the participant counts and the six integer fields per member. All 168 full output files matched in each run. [Raw data](timing.json) and [reader](check.py).

### Repeat

The [second run](repeat.json) used the same executables, CPU and data. Warm medians were Rust ordered 2.016 ms, Rattle ordered 1.999 ms, Rust shuffled 2.150 ms and Rattle shuffled 2.124 ms. The shuffled ranking reversed. There is no stable overall native winner here. The game path includes resolution and object bookkeeping that the numeric callers already performed. Production integration would have to account for those costs.

## Development cost

The [first library and test runs](build.json) passed in 20.55 and 19.42 s. Linking initially took 17.40 s. After removing unnecessary manual target checks and consolidating output initialization, the link took 18.05 s. The library theorem and replay verdict actions took 3.394 and 5.295 s. Rust compiled in 0.672 and 0.392 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Build scopes and cache use differ.

The kernel, replay and benchmark authors took about 338, 293 and 119 s including tool waits. These durations can overlap and exclude orchestration and review. The numerical rules remain unchanged in the original application.
