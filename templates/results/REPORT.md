# Changing one letter reversed a battle

Both sides used the pinned [monster converter](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobTemplateConverter.ts) and [template combat engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts). Monster A started at 15 HP. Its first spell was an attack named `Ash-Ice` with damage 5, and its second spell healed seven. B started at 14 HP with only a normal attack. Both had a fixed damage range of seven, zero defences and equal speed. Every random draw was 0.25.

| Name of A’s heal | First action executed by A | HP after three rounds (A, B) | Draws | A’s result |
|---|---|---|---:|---|
| Ash Icy | Ash-Ice deals 7 | 5, 0 | 18 | Victory |
| Ash Ice | Ash Ice heals a full-health caster | 0, 14 | 14 | Defeat |

The only input change was the last letter of the second name. The [recorded messages](battles.json) show how that affected both participants. In the first battle B takes two hits. In the second, both of A's slots have key `mob_spell_ash_ice` and execute the later heal. B attacks a channeling opponent each round. The attacks deal ten instead of seven, and A never attacks. These synthetic names establish a possibility. No live naming collision is asserted.

### What the two lookups do

The slot builder concatenates base spells and any caller-supplied prefix spells. It uses the first matching round. It lowercases each chosen name and replaces each UTF-16 code unit outside `[a-z0-9]` with an underscore. The definition builder processes **every** spell, including entries unused in the slot list, and assigns the latest definition to that key. Consequently a spell on a discarded duplicate round can still replace a definition.

In the [designed fixture](reference.json), 15,136 probes selected a spell and 14,259 selected a basic attack. Another 606 had no slots. An empty input has one basic slot, whereas a nonempty list with no positive rounds has length zero. The fixture did not invoke action resolution on those empty rotations. There were 5,755 selected spells whose final definition came from a different source position. In 3,416 of them the replacing position was never chosen by the slot builder. These counts reflect deliberately repeated keys and rounds.

We tracked name reads during the original slot lookup. A unique heal value on each source then identified the stored definition. That marker is used only in the rotation fixture. The battle test supplies ordinary spell inputs without instrumentation. A separate grid compares all ASCII input bytes, including control characters. The four [non-ASCII probes](reference.json) were observed only. For example, lowercasing `İ` produced an i and a combining mark, so the final suffix was `i_`.

### Where the damage number goes

The [definition builder](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobTemplateConverter.ts#L43-L65) treats any positive damage as a damage spell and sets its multiplier to one. The [attack calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateActions/offensive.ts#L174-L185) rolls the actor’s damage range. In the Flare control, setting the damage field to 1 or 1,000 gave identical complete combat results, including the logs. Both first hits dealt seven.

The definition can still carry a heal field on an offensive spell. A present but empty effect array also enables channeling when both damage and heal are zero. There were 6,056 such cases and 10,416 cases with positive damage and positive healing. These are definition properties. A battle's actual dispatch depends on category.

## Verification boundary

| Grid | Rows | What matched in both O3 variants and the independent model |
|---|---:|---|
| Definitions | 60,000 | Category, action type, presence flags, multiplier, healing, channeling, first effect, modifier bits, duration, debuff, damage type and costs |
| Rotation queries | 30,001 | Length, cyclic slot, first source position, normalized key code and last definition position |
| Names | 4,230 | ASCII suffix length and every transformed byte |
| Monster combatants | 20,000 | Twelve numerical stats from the existing damage library |

The [fixture](../reference.mjs) checks the base definitions, identity, infinite mana and stamina, zero recovery and integration with both standalone builders. A 4,096-spell input produced three slots. A separate sparse input had just one spell at round 1,000,000. The original converter built all one million slots and selected the last one again on turn 2,000,000. Both native variants matched the length, slot and source lookup. In total 27,617 probes came after a rotation’s first cycle. The [model](../model.py) uses two dictionaries for the distinct lookups. The kernel proves them as separate ordered scans. The mapping between normalized strings and positive integer keys is outside the proof. The earlier threat, action, damage and hit probability fixture summaries and all corresponding grids reproduced after extending the [shared loader](../../measure/combat.mjs).

Both variants passed five native test groups. The [alternate](../controls.py) resolves channeling from effect presence first and reverses the action classification guard. Thirteen separate changes failed their intended obligations on two runs. A wrong key comparison broke the last-definition loop invariant. Five mutations produced explicit solver assignments. The diagnostic checks rejected 52 damaged logs per run.

## Compute benchmark

For each row the game worker builds the original action dictionary from one prepared spell. It copies the base dictionary, normalizes the name, constructs text and projects the definition to fifteen fields. Numeric Node, Rust and Rattle work directly on numeric inputs and only compute these fields. No timing includes a battle or a full rotation conversion. The table shows median ms per 60,000 one-spell definitions with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 25.895 (25.470–26.672) | 26.642 (25.865–27.466) |
| Numeric Node | 1.356 (1.328–1.422) | 1.561 (1.532–1.612) |
| Rust | 0.505 (0.490–0.530) | 0.606 (0.590–0.639) |
| Rattle | 0.497 (0.486–0.529) | 0.586 (0.574–0.609) |

The original game projection took **52.08×** and **45.46×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.73×** and **2.66×**. In this first run Rust led in **60 of 128 ordered** and **37 of 128 shuffled** pairs. Rattle had the lower median in both orders. The gap between native programs was small enough to warrant a repeat.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 227.419 | 120.101 | 58.748 | 463.880 | 140.87 |
| ordered | Numeric Node | 228.115 | 88.755 | 9.378 | 393.773 | 117.19 |
| ordered | Rust | 0.870 | 6.863 | 0.489 | 31.156 | 7.57 |
| ordered | Rattle | 0.445 | 8.084 | 0.485 | 24.131 | 5.82 |
| shuffled | Game projection | 229.210 | 121.201 | 47.146 | 461.861 | 141.09 |
| shuffled | Numeric Node | 229.507 | 88.196 | 5.442 | 392.844 | 117.34 |
| shuffled | Rust | 0.842 | 7.131 | 0.652 | 31.683 | 7.57 |
| shuffled | Rattle | 0.454 | 8.508 | 0.579 | 25.022 | 5.82 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 38,813,637,453,162. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

The original builder does substantially more work than the numeric path. The large game-to-Rattle ratio includes per-row dictionary copying, string normalization, allocation and projection. A numeric port still needs a caller to produce usable identifiers and dictionaries.

### Repeat on the same binaries

The [repeat](repeat.json) used the same executable hashes, sources, CPU, compiler and grids. Warm medians per 60,000 definitions were Rust ordered 0.498 ms, Rattle ordered 0.502 ms, Rust shuffled 0.598 ms and Rattle shuffled 0.586 ms. The ordered median changed leader. Rattle led both shuffled medians. This narrow comparison does not support a general advantage for either native implementation.

## Development effort

The [library, tests and linked replay](build.json) took 20.86, 20.40 and 17.03 s using the existing compiler and private action cache. All passed on the first attempt. The library theorem and replay verdict actions took 3.390 and 5.236 s. The Rust worker compiled in 0.575 s and 0.298 s in the two runs with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The build scopes differ.

The initial kernel, replay and benchmark authors took about 574, 325 and 79 s including tool waits. A malformed benchmark task was rejected before execution and corrected. These times overlap and exclude orchestration and review. The checked numeric pieces are suitable for offline replay. Supporting arbitrary game content still requires explicit decisions about duplicate names and full string handling.
