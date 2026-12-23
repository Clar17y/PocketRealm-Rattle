# A spell outside the rotation can decide what a monster does

A round-one damage spell becomes a self-heal for 17 HP when a monster receives two extra spells. **The winning definition belongs to a round-zero spell.** That spell has no slot of its own. This is a direct call to the converter with synthetic input. The [prefix helper](../../spellbook/results/REPORT.md) can remove invalid rounds before conversion.

## How the name wins

The [pinned game](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobTemplateConverter.ts) appends extra spells after the monster’s own list. It picks the **first** source at each playable round. It builds the action dictionary separately, replacing a definition every time a later spell produces the same key.

| Source | List | Round | Name | Effect on the result |
|---|---|---:|---|---|
| 1 | Base | 1 | `Ice-Arc` | Wins the slot. Its original definition would deal damage. |
| 2 | Extra | 1 | `Ice Arc` | Loses the slot, then replaces the definition. |
| 3 | Extra | 0 | `Ice_Arc` | Cannot win a slot. Replaces the definition with a self-heal. |

Each name becomes `mob_spell_ice_arc`. The [recorded case](reference.json) has one slot. Its four fields are `0, 1, 1, 3` for sort order, selected source, first key position and last definition source. The [fixture](../reference.mjs) observed the actual first source through a name getter, distinguished duplicate names with separately tagged objects and checked which definition the game resolved at four turn positions.

| Count in 8,192 conversions | Total |
|---|---:|
| Source spells | 49,426 |
| Game slots | 77,192 |
| Normal attacks | 42,329 |
| Spell slots | 34,863 |
| Different definition source | 12,165 |
| Definition from an unselected spell | 5,402 |
| Definition from round zero | 992 |
| Base slot using an extra definition | 4,702 |
| Different source on a short-buffer request | 656 |
| Slots written to fitting buffers | 72,961 |
| Short buffers | 396 |
| Empty lists | 634 |
| Nonempty lists with no positive round | 48 |

The counts about changed sources overlap. They describe the original game’s complete slots, including the requests where the separate numerical caller supplied too little space. The game has no such output buffer. The fixture intentionally repeats names and punctuation. These frequencies cannot estimate how often real players see the behavior. A different source can also have the same action values.

With no spells the game returns one normal attack. With spells but no positive round it returns an empty rotation. The fixture checked 32,576 action resolutions across all nonempty rotations. The [independent model](model.json) matched the counts for key collisions and every projected answer.

## One record accounts for a large timing difference

The seventh input contains 128 names. Each has 255 copies of `X` followed by a hyphen or exclamation mark. Every name normalizes to the same key. The [checked search](../src/lib.rt) scans both lists for each source and compares the normalized bytes at each match. This record alone requires 128 × 128 comparisons of 256 byte pairs, or **4,194,304 byte pairs**. Numeric Node and Rust normalize the names once per conversion and stop looking for the first key at the earliest match.

![Median batch times for four name lengths with process ranges. Rattle is much more sensitive to length than numeric Node or Rust.](names.svg)

In the [separate test](../lengths.py), we shortened all 128 names on that one record, keeping their final punctuation. The other 8,191 records stayed identical. The strings changed, but each version still had one common key at that record. All numerical outputs, including all spell positions and definitions, were byte-identical. The complete strings are checked in a separate identifier grid.

| Worker | 1 byte | 16 bytes | 64 bytes | 256 bytes | 1 vs 256 | Shorter faster |
|---|---:|---:|---:|---:|---:|---:|
| Rattle | 9.336 | 10.062 | 13.007 | 23.967 | -61.0% | 128/128 |
| Numeric Node | 5.727 | 6.000 | 6.058 | 5.864 | -2.3% | 71/128 |
| Rust | 2.503 | 2.505 | 2.475 | 2.532 | -1.2% | 71/128 |

These are median milliseconds for all 8,192 conversions in original order. Each engine used the same executable as the main measurement. Four processes ran the different lengths in balanced order within each of eight groups. The [samples](lengths.json) contain 128 measured passes per length and engine. Shortening the names reduced Rattle time by 61.0%. Numeric Node and Rust still had lower medians even at one byte. The three engines ran in separate groups, so use the main experiment below for direct comparisons. The result motivates testing a version that reuses normalized keys.

## Main comparison

The [game projection](../game.mjs) builds a combatant and projects the game’s object graph into numeric fields. The other workers operate on numeric data and raw ASCII. They preserve both source lists’ order. The repeated lookup strategy, output layouts and string work differ. Verification alone cannot explain the observed timing gaps.

Each warm value is the median in milliseconds per 8,192 requests, with the middle 50% in parentheses. The [matched runner](../../measure/matched.py) used one logical CPU and eight groups, each with twelve warm-ups and sixteen measured passes per worker. It balanced worker order within the groups. The original grid ran before the shuffled grid. Each pass checked the sum, and each process wrote a complete output file for comparison. [Raw timings and hashes](timing.json).

| Worker | Ordered ms | Shuffled ms |
|---|---:|---:|
| Game projection | 74.731 (72.843–76.866) | 76.289 (74.552–78.819) |
| Numeric Node | 5.765 (5.524–6.300) | 6.033 (5.705–6.499) |
| Rust | 2.503 (2.390–2.644) | 2.486 (2.402–2.650) |
| Rattle | 23.362 (22.652–24.216) | 23.544 (22.946–24.376) |

Ratios divide median warm time by Rattle’s median. The last column counts individual paired passes.

| Order | Game / Rattle | Numeric Node / Rattle | Rust / Rattle | Rattle faster than numeric Node |
|---|---:|---:|---:|---:|
| ordered | 3.20× | 0.25× | 0.11× | 0/128 |
| shuffled | 3.24× | 0.26× | 0.11× | 0/128 |

### Fresh workers

Median milliseconds except peak memory in MiB. Each order measured twelve fresh processes per worker after one discarded trial. Total includes startup, parsing, allocation, computation, checksum, output, sampling and shutdown. The worker’s Linux VmHWM was read before exit. File comparison came afterwards. Only game mode loaded the original game modules.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 249.764 | 206.331 | 283.260 | 1083.059 | 266.86 |
| ordered | Numeric Node | 29.574 | 174.213 | 35.153 | 619.541 | 244.35 |
| ordered | Rust | 1.024 | 21.987 | 2.547 | 68.814 | 14.20 |
| ordered | Rattle | 0.510 | 17.957 | 23.648 | 68.642 | 18.57 |
| shuffled | Game projection | 256.994 | 207.741 | 239.151 | 1063.968 | 266.41 |
| shuffled | Numeric Node | 30.395 | 179.229 | 20.986 | 598.541 | 228.16 |
| shuffled | Rust | 0.954 | 22.406 | 2.446 | 69.665 | 14.20 |
| shuffled | Rattle | 0.498 | 17.725 | 24.155 | 69.771 | 18.59 |

The Rust and Rattle total medians differ by less than 0.2 ms in each order and change rank between orders. These results come from one machine. The separate name-length test measures warm execution only.

The first run used working copies of two comparison workers with mixed line endings. A short input check also overlapped the end of that run’s fresh trials. We repeated the complete benchmark and the name-length test with the exact file bytes stored by Git. All four executable hashes and all grid hashes matched. The tables and saved samples use the clean repeat. The first run had also shown a 61.1% reduction for the shortest names.

## Proof and build evidence

The [numerical rule](../CONTRACT.md) covers the dynamic dictionary, rotation, HP overrides and binary64 words for unlimited resources. It also covers unchanged slots on refusal and unused slots on success. The caller supplies up to 128 records from two lists, ASCII names through 256 bytes, rounds through 256, and at most the first effect. Separate replay checks cover game object assembly, static definitions and downstream action selection. Both O3 programs reproduced all 8,192 conversions and 2,182 materialized IDs, including every single ASCII byte. The equivalent control rewrites the presence, empty-list and capacity tests. The five [native test groups](../src/tests.rt) include retrying with a larger dirty buffer.

The first build failed after 15.51 seconds because the [original formal model](https://github.com/Clar17y/PocketRealm-Rattle/blob/fe8b4b88a315d16235f229b2996309691fa247a9/rotation/specs/Lib.antt) represented the fifteen fields as a product. Rattle represents long tuples with a nested record. We [packed the fifteen fields](../specs/Lib.antt) in the original order. The type mismatch supplied no gameplay counterexample.

All 19 [deliberate changes](../controls.py) failed their required proof obligations twice. Three had concrete solver witnesses, concerning heal presence, current HP and infinite stamina. The integrated run also refused 76 corrupted diagnostics and 33 malformed inputs. The [build record](build.json) gives 17.02 seconds for the library, 21.02 for tests and 25.98 for the checked O3 link, which peaked at 1,381,616 KiB. The library, test and replay theorem actions took 3.95, 4.68 and 7.69 seconds. The final verdict took 6.59 seconds. These actions overlap and reuse cached dependencies. Rust compilation took 0.81 seconds with different checks.

The kernel, comparison workers and replay adapter tasks took about 376, 149 and 237 seconds respectively. The host ran Linux validation separately and corrected the formal representation. A first malformed-input control changed a valid 16 into a valid 1. After correcting the test, all comparison workers rejected a missing field and a leading zero. No human code correction was needed. The timings omit host work, review and an earlier provider attempt that stopped before producing code. [Reproduction](../README.md).
