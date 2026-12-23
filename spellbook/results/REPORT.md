# A prefix can reverse a fight without adding a spell

A monster knows two spells called **Spark**. One deals damage and the other heals. With no prefix it repeatedly heals and loses. Run the same list through the Weak prefix, keep both fighters’ stats fixed, and the monster attacks and wins. Both versions select the action ID `mob_spell_spark`.

## The same action ID can resolve to two different moves

The [original prefix function](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobPrefixes.ts#L79-L124) returns the original list when there is no recognized prefix. Every active prefix filters invalid rounds, keeps the first base spell per round and orders the result by round. Only three prefixes also generate spells.

The [converter](../../templates/results/REPORT.md) chooses the first spell at each round but keeps the **last definition for each normalized name**. The [two probes](../probe.mjs) isolate what happens when that name belongs to both a damage spell and a healing spell. In each example the damage spell appears first in the input.

| Original list | Without a prefix | After Weak | Action IDs |
|---|---|---|---|
| Damage at 1, heal at 1 | Both retained. Heal wins the name. | The duplicate heal disappears. Damage wins. | One Spark in both rotations |
| Damage at 2, heal at 1 | The later definition heals. | Sorting moves damage to the end. Damage wins. | Two Sparks in both rotations |

In both pairs the unprefixed monster lost in three rounds with 0 HP against 14. After list processing it won in two rounds with 8 HP against 0. Each fight consumed fourteen draws of 0.25. The [saved traces](reference.json) include order, slots, action kind, draws, winner and ending HP. Only the resulting spell list went into the fight. A live prefix also changes stats, and these synthetic cases give no estimate of how often repeated names occur.

## Which spells survive?

The [game fixture](../reference.mjs) supplied 20,000 lists across all ten prefixes and the no-prefix case. It checked that input objects stayed unchanged and that surviving spells came from the expected positions. The [independent model](../model.py) built a dictionary of occupied rounds, overlaid generated spells and sorted once. The checked Rattle function repeatedly looks for the next occupied round. Both Rattle versions and the model reproduced the complete numerical output.

| Count on the selected grid | Total |
|---|---:|
| Original entries | 168,696 |
| Invalid rounds removed | 14,554 |
| Later base entries at the same round removed | 46,157 |
| Base winners replaced by a generated spell | 5,238 |
| Generated spells added | 193,457 |
| Returned entries | 296,204 |
| Lists changed | 16,376 |
| Lists changed without a generated schedule | 11,005 |
| Lists affected by keeping the last duplicate instead | 12,287 |
| Returned entries beyond round 100 | 33,913 |

The first six rows reconcile the number of spell entries. The later rows describe overlapping observations. The last-duplicate comparison includes original source identity even where damage happens to agree. Generated spells stop at round 100. Original spells can occur as late as round 1,000,000. The [model results](model.json) include a maximum of 178 returned entries.

## How much space is sufficient?

The [specification](../specs/Lib.antt) describes every entry, the untouched suffix and whether any work remains when the output is full. Matching that result alone would also permit a correct report of truncation. The [additional proof](../proofs/Lib.antt) counts the remaining eligible base spells and remaining scheduled positions. Every emitted row reduces that bound. Shaman has at most 33 generated positions, Venomous 25 and Spectral 50. An output of input length plus 50 always suffices, including a full set of 128 original spells and 50 distinct generated rounds. The proof covers the numerical rule. Agreement with TypeScript and the two fight outcomes come from execution.

Seven [native test groups](../src/tests.rt) passed. The [equivalent version](../controls.py) rewrites tie selection and two additions under the same contract. Both O3 executables passed their verdict checks and byte comparisons. Seventeen deliberate faults failed the required proof obligations in two runs. Three mutations produced concrete witnesses for a missing round 100, delayed first spell or changed tie priority. The other failed proofs alone do not establish counterexamples. The integrated run refused 68 damaged diagnostics, verified the 178-entry frame and rejected fourteen malformed requests.

## Runtime for 20,000 lists

**Numeric Node beat Rattle in all 256 warm comparisons.** Rust had the lowest warm median in both orders. Rattle had the shortest fresh-process total and used the least peak memory in the recorded medians. The [raw samples](timing.json) include the input, executable and source hashes.

| Worker | Ordered ms | Shuffled ms |
|---|---:|---:|
| Game projection | 48.027 (46.787–49.452) | 48.260 (47.056–49.561) |
| Numeric Node | 7.578 (7.421–7.795) | 7.712 (7.486–7.971) |
| Rust | 4.471 (4.349–4.601) | 4.483 (4.335–4.616) |
| Rattle | 14.561 (14.087–14.919) | 14.563 (14.257–15.056) |

Parentheses show the middle 50% of warm passes. Each order used eight process groups with twelve warm-ups and sixteen measured passes per worker per group on one logical CPU. The [driver](../../measure/matched.py) balanced worker order, checked the output sum after each computation and compared complete outputs at shutdown. Original order ran first. The following ratios divide each median by the corresponding Rattle median. The final column counts paired passes.

| Order | Game / Rattle | Numeric Node / Rattle | Rust / Rattle | Rattle faster than numeric Node |
|---|---:|---:|---:|---:|
| ordered | 3.30× | 0.52× | 0.31× | 0/128 |
| shuffled | 3.31× | 0.53× | 0.31× | 0/128 |

[Numeric Node](../bench.mjs) and [Rust](../bench.rs) sort base spells by round and source using insertion sort. They discard later duplicates, then merge with the generated schedule. [Rattle](../src/lib.rt) scans the base list again for each next spell. All three produce the same fields. The game projection calls the original helper on prepared objects and maps output identities back to positions. Different algorithms, memory layouts and object work limit what the timing differences say about the languages or proof checking.

### Fresh workers

Medians over twelve fresh workers per order after one discarded trial. Times are in milliseconds. Peak is the worker’s Linux VmHWM after writing output. Both Node modes import the pinned game modules during startup. Total also includes buffer preparation, checksumming, output, the memory probe and shutdown. The final file comparison happens afterwards.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 142.372 | 31.566 | 113.046 | 559.883 | 277.88 |
| ordered | Numeric Node | 140.549 | 33.638 | 51.154 | 350.257 | 206.17 |
| ordered | Rust | 0.898 | 16.290 | 3.930 | 74.958 | 64.32 |
| ordered | Rattle | 0.424 | 10.207 | 14.337 | 61.168 | 31.08 |
| shuffled | Game projection | 143.372 | 32.739 | 114.701 | 571.290 | 277.84 |
| shuffled | Numeric Node | 145.187 | 32.035 | 24.774 | 330.136 | 204.13 |
| shuffled | Rust | 0.910 | 16.188 | 3.979 | 77.880 | 64.32 |
| shuffled | Rattle | 0.449 | 10.267 | 14.718 | 62.511 | 31.08 |

Rattle reserves space for each list’s actual length plus 50. The other numeric workers reserve the full bound per request. The difference matters when interpreting memory and fresh totals. These offline timings exclude a game server, persistence and network calls.

## Build and authoring record

The [build record](build.json) separates command times, theorem actions and authoring attempts. The first 22.24-second build failed obligations in test helpers and an extreme-value test. After correcting the tests, the first passing library and test commands took 17.95 and 26.57 seconds. Adding the completion proof gave 18.56 and 24.91 seconds. The O3 link took 17.09 seconds with 1,398,328 KiB peak memory. The final library, test and adapter theorem actions took 5.25, 9.16 and 4.96 seconds. The verdict took 5.58 seconds. These actions overlap and reuse cached dependencies. The Rust worker compiled in 0.59 seconds with different checks.

The library, completion proof, comparison workers and replay adapter tasks took about 437, 302, 66 and 303 seconds respectively, including tool waits. They exclude orchestration, fixtures, measurements, writing and review. No human code repair was required. These figures cannot establish a development-time advantage. [Reproduction instructions](../README.md).
