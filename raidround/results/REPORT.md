# When pinning the first enemy moves the hit to the second

A player with 10 HP faces a physical attacker, then a magic attacker. Armour reduces the physical hit from ten to one. Magic deals ten. An attack hits on a roll strictly below 0.5. The first two rolls are 0.499 and 0.500.

![Three game runs. The unpinned player ends on 9 HP, pinning with the same roll sequence leaves 0, and preserving the second enemy’s own roll leaves 10.](rolls.svg)

With both attacks enabled the player survives on 9 HP. Pin the first enemy and it skips its attack without consuming a roll. Now **the magic attack gets 0.499 and kills the player**. Reserve the second enemy’s original 0.500 instead and it misses. The [recorded examples](reference.json) include all four combinations of the two roll values. The diagram follows rows 6,592–6,594.

## What changes when the rolls move?

The [experiment](../reference.mjs) varies starting HP from 1 through 100, both attackers’ fixed raw damage from 1 through 60, and their hit codes over all four pairs. The player uses Taunt and has 900 physical defence and zero magic defence. Each of the 24,000 inputs runs three times. The baseline has both attackers. Both other runs pin the physical attacker.

| Comparison | Baseline survivors | Survivors after pin | Saved by pin | Lost after pin |
|---|---:|---:|---:|---:|
| Same sequence | 20,020 | 20,340 | 1,990 | 1,670 |
| Same enemy rolls | 20,020 | 20,340 | 320 | 0 |

Both comparisons show 320 additional survivors. They disagree about individual cases. Holding the stream fixed answers what a deterministic replay will do with that stream. Assigning the magic enemy its original roll isolates the effect of removing the physical attack. That second comparison can never increase damage in this setup. Neither test estimates how frequently players encounter this situation.

The [independent model](../model.py) rebuilt each round and also computed survival directly from the starting HP and sum of applicable mitigated hits. Both methods matched the [72,000 results](model.json). Equal aggregate survival follows from trying both values equally often at each position. The two ways of pairing inputs can still produce very different counts of apparent harms.

## A complete group transition

The [numerical proof](../specs/Lib.antt) includes player attack order, preference and fallback, ordered healing, taunts, updated threat, successive enemy targets, both kinds of damage, resource recovery, one-round burns, deaths and next turn. The [kernel](../src/lib.rt) checks available rolls before access and proves that one roll triple per player plus one per enemy suffices. A blocked attack takes none. A missing target does not cancel the selected player’s resource cost.

The [game comparison](../game.mjs) used an additional 8,192 rounds with 34,338 player and 34,912 enemy positions. It checked the actual callback order and attack logs as well as the projected answers, then ran the prepared input again to catch reused mutable state.

| Enemy outcome | Positions |
|---|---:|
| Dead before acting | 7,282 |
| Pinned | 4,387 |
| No target | 1,575 |
| Blocked | 1,163 |
| Missed | 9,453 |
| Hit | 11,052 |

There were 27,469 hit checks, 14,532 raw damage calls and 3,480 critical checks. We counted 2,090 target changes between successive targeted enemy actions in a round. In 278 cases a participant selected an attack but no target remained. Thirty rounds ended in both a wipe and a cleared room. Thirty-nine rounds consumed the entire supplied tape. The eight-against-eight case on row five used sixteen hit checks, sixteen damage calls and eight critical calls.

The [caller](../replay/src/main.rt) maps original positions to numerical rows and validates the bounded request. The proof is conditional on those decoded values and the specified rule. It does not establish TypeScript equivalence on untested inputs. The game comparison has eight player choices, two single-target enemy attacks and a fixed hit chance. The [original one-on-one trial](../../raid/README.md), [potion fallback example](../../support/results/REPORT.md) and [ordered group heal](../../healing/results/REPORT.md) retain their own scopes.

## Performance of the mixed grid

**Rattle beat numeric Node on 254 of 256 warm passes. Rust beat Rattle on all 256.** The [raw samples](timing.json) include source, executable and grid hashes. Times are median milliseconds for 8,192 mixed rounds with the middle 50% in parentheses. The pin experiment is outside these measurements.

| Worker | Ordered ms | Shuffled ms |
|---|---:|---:|
| Game projection | 94.243 (91.749–98.334) | 93.163 (90.248–96.055) |
| Numeric Node | 6.329 (6.175–6.660) | 6.395 (6.209–6.596) |
| Rust | 2.949 (2.877–3.092) | 2.951 (2.884–3.048) |
| Rattle | 4.863 (4.755–5.115) | 5.008 (4.865–5.207) |

The ratios divide each median by the corresponding Rattle median. The last column counts individual paired passes.

| Order | Game / Rattle | Numeric Node / Rattle | Rust / Rattle | Rattle faster than numeric Node |
|---|---:|---:|---:|---:|
| ordered | 19.38× | 1.30× | 0.61× | 126/128 |
| shuffled | 18.60× | 1.28× | 0.59× | 128/128 |

The game worker rebuilds mutable threat and effect state, calls the original resolver and projects its objects and logs. Numeric Node and Rust use fixed-width preallocated buffers. Rattle retains packed slices for the actual group lengths. The [matched runner](../../measure/matched.py) used one CPU and eight process groups per order with twelve warm-ups and sixteen retained passes each. Positions and immediate neighbors were balanced. Input order ran first. Every computation was checked by a sum and every worker by its complete output.

### Fresh processes

Median milliseconds across twelve fresh launches after a discarded trial. The last column gives median worker peak memory in MiB. Total time includes startup, parsing, setup, the initial operation, checksum, writing results, sampling VmHWM and shutdown. Checking the resulting bytes follows shutdown. Only game mode imports the original engine.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 289.868 | 30.840 | 589.840 | 1221.712 | 283.41 |
| ordered | Numeric Node | 30.199 | 32.451 | 41.551 | 204.994 | 99.51 |
| ordered | Rust | 0.899 | 8.227 | 2.967 | 44.337 | 18.77 |
| ordered | Rattle | 0.450 | 10.002 | 5.152 | 30.753 | 8.78 |
| shuffled | Game projection | 277.327 | 29.957 | 664.547 | 1279.429 | 245.57 |
| shuffled | Numeric Node | 28.500 | 30.128 | 29.635 | 185.612 | 98.34 |
| shuffled | Rust | 0.845 | 7.850 | 3.000 | 41.625 | 18.77 |
| shuffled | Rattle | 0.433 | 9.517 | 4.982 | 29.939 | 8.78 |

Rattle used the least memory and had the shortest fresh median in both orders. Different output layouts and initialization affect these totals. They do not measure a running API. The first timing trial had the same warm ranking. The published trial follows removal of an unused scratch array and simplification of the dead and rooted cases in the controls. No Rattle executable or grid changed.

## Verification cost and attempts

The [build record](build.json) tracks the frozen rule and implementation. After correcting a private staging path, the first build stopped after 17.73 seconds because tuple bindings needed types. Five annotations left all equations unchanged. The next build stopped at 21.89 seconds on the incoming damage predicate. Extracting the choice of physical or magic defence with an exact postcondition let the proof finish. Six native groups passed, then seven after adding coupled target and payment cases. The final library and test commands took 17.47 and 20.67 seconds.

The first checked O3 link took 17.55 seconds and reproduced both grids. A missing final line feed was initially accepted by the reader. Requiring a complete line aligned it with the benchmark controls. The final link took 16.39 seconds, with 1,388,864 KiB peak resident memory. The library, test and adapter theorem actions took 5.85, 6.56 and 4.63 seconds. The verdict took 5.30 seconds. These actions overlap and use cached dependencies. Rust compilation took 0.56 seconds with different checks.

Both complete programs matched **80,192 rounds**. The [alternative](../controls.py) rewrote the input bounds, minimum damage and burn decision. All 26 deliberately faulty versions failed the required proof obligation twice. Three failures supplied concrete solver witnesses, for burning dead combatants, removing the minimum on Defend and applying physical armour to magic. Failed obligations alone do not establish gameplay counterexamples. We rejected 104 damaged diagnostics and [42 malformed requests](../wire.py).

The model, two kernel assignments, comparison workers and replay adapter took about 188, 614, 278, 141 and 691 seconds respectively, including waits for the shared lab. Host integration, reference and model comparisons, reporting and independent review were separate. No human code repair was required. [Reproduce the experiment](../README.md).
