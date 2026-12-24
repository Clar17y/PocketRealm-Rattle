# Which gear can a player actually wear?

**The original catalog has 162 equipment templates. The local game can award 36 of them, and a character can reach the requirements for 28.** Four worked in the earlier release. This change adds 24 wearable templates, including the Alpha Pelt Chest, Ironbark Gloves and Wolf Fang Necklace.

[How to play](../README.md) · [Rules](../CONTRACT.md) · [Catalog](../../wardrobe/src/data.rt) · [Equipment source](../../app/src/rack.rt) · [Recorded builds and input hashes](build.json)

## From the last enemy to equipped armor

In a disposable browser campaign, we opened a Deep Forest site after seven opponents had expired. The mini-boss in room four cost 50 turns. It fell in three rounds. The chest paid 101 Wolf Pelts, 20 Wolf Fangs, two Health Potions and a Common Alpha Pelt Chest. The adventurer went from 130 to 115 HP during the fight.

| Reading | Before equipping | Wearing the chest | After removal |
|---|---:|---:|---:|
| Current HP | 115 | 115 | 115 |
| Maximum HP | 130 | 138 | 130 |
| Armor | 3 | 10 | 3 |
| Dodge | 3 | 6 | 3 |
| Occupied backpack slots | 5 | 4 | 5 |

We followed the catalog link to the exact numbered item, checked its full 120 durability and removed it. Both desktop and 360-pixel screens exposed the item, controls and inventory effects. The [restart test](../../checks/outfit_restart.py) uses the same chest with a further point in Vitality and checks healing, removing and re-equipping, combat and reopening the old log.

The catalog lists 31 weapons and 131 armor-class templates in twelve positions. Of the 36 possible gear drops, eight require Ranged or Magic above level one. The [original service](../../checks/outfit-reference.mjs) rejected all eight at the local starting skill levels, including the Spirit Staff, which requires Magic 16. The other 126 catalog entries have no current local grant path. Three training weapons share artwork with the corresponding first-tier weapons because the original checkout lacks dedicated icons. Two different templates share the name Goblin King's Crown. Their IDs remain distinct.

## Two kinds of Luck

We used the same 30-turn copper mining action with one random word, 148,176,371. Its draw is about 3.45%. At the required level, the original free-player gem chance is 3%. A working Bandit's Lucky Ring adds three equipment Luck, raising the chance to 3.9%.

| Allocated Luck | Ring worn | Copper Ore | Raw gems |
|---:|---|---:|---:|
| 0 | No | 1 | 0 |
| 99 | No | 1 | 0 |
| 0 | Yes | 1 | 1 |
| 99 | Yes | 1 | 1 |

The [game check](../../checks/outfit_restart.py) also compares the exact random cursor. In [1,400 service comparisons](lucky_replay.json) the driver straddled thresholds on all 25 nodes. Of 600 selected positive-Luck rolls compared again without equipment Luck, 300 changed the gem award. These are selected thresholds, so the ratio is not a drop-rate estimate. [Hidden caches](../../attributes/results/REPORT.md) instead read the character's allocated Luck. The seven current workshop recipes produce stackable items and skip the original nonstackable crafting roll.

## Original services and native game

We used [PocketRealm at the pinned revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) with in-memory records and deterministic inputs. The five probe comparisons covered 49,447 rows. Each probe has its own binary identity. The application runs separately over loopback HTTP.

| Evidence | Scope and result |
|---|---|
| [Equipment](outfit_replay.json) | 3,642 eligibility calls and 6,762 stat and capacity projections matched, including 1,952 with fractional bonuses and 128 broken-belt cases. |
| [Wear, repair and sale](upkeep_replay.json) | 36,245 rows matched across all 162 templates. The grid included 870 destructive repairs, 157 unpaid attempts and 2,324 breakages. |
| [Hunts and ambushes](loadout_replay.json) | 1,041 fights over 15,893 rounds matched, including 244 criticals. |
| [Room battles](company_replay.json) | 357 fights over 3,891 rounds matched, including 139 partial losses, 639 venom ticks and 1 win at zero HP. |
| [Gathering](lucky_replay.json) | 1,400 rows matched at 7 equipment Luck values, two skill levels and both account tiers. |
| [Campaigns](outfit_compare.json) | 144 submissions across 23 games and 13 restarts. The comparison checked each of the 24 new wearable templates at and below its threshold, plus all 8 locked weapons. |
| [Persistence](outfit_restart.json) | 13 groups include a real chest roll, duplicate requests, a lost response, full bags, replacements, destruction, retained logs and 31 rejected saves. |

Stacked gear counts needed a careful migration. A new drop stays in its original bucket until first equip. The accepted action consumes exactly one carried copy and creates an individual identity with its own condition. A later swap preserves both identities and which item was stashed. A retained report records the working templates present at departure. It can still be read after the items break or leave the inventory.

The [initial scope](https://github.com/Clar17y/PocketRealm-Rattle/commit/1353522f9245ce6baa7e2d76c798aa68187c4dd5) incorrectly required all equipped items to be in the backpack. The pinned service looks up ownership by ID without excluding the stash. We [corrected that assumption](https://github.com/Clar17y/PocketRealm-Rattle/commit/e5c2e347a43a03e93f7b43f142561d62d4d15485) before [implementing the rules](https://github.com/Clar17y/PocketRealm-Rattle/commit/dc1de19ec62c43f0212406fea20cf9063e0d0f20). Wearing a stashed item by ID cannot free a second backpack slot. A sale still requires an unequipped, unstashed item.

## Verification and repairs

Rattle checks the [level and slot gates, active bonuses and capacity](../src/lib.rt), [repair tiers, wear and sales](../../upkeep/src/lib.rt) and [defense selection and effect arithmetic](../../arena/src/lib.rt) against explicit obligations. We kept the earlier 90-point kit interface and extended the underlying calculations through 200 durability. The [control suite](../../checks/controls.py) rejected 14 new faults. Seven gave at least one concrete solver example. Equivalent edits passed. The service projections, save checks and browser sessions test application behavior. They do not prove the whole game equivalent to the original.

The generated catalog initially lacked its proof tactic. A zero-based loop established the bounds on the four equipment bits. Combat tests needed explicit bounds before indexing round logs. The first extended duel reader changed the diagnostic for a malformed old request with one extra word. We restored the original error and reran the four battle comparisons. The initial application build assumed that the old Forest Edge journey stored its entry level. It records the trip's XP award, so validation uses the current XP minus that award as an upper bound on the previous skill. A test also omitted the expanded health flag. The test now uses the same update as the game.

The first fault runs corrected a mutation that missed its intended branch and several expectations about the exact goals and witnesses the solver returns. The final checks match named obligations and reject corrupted diagnostics. The last simplification shared the post-battle pool update with the remaining Forest Edge paths and checked the inventory's sorted stash index in one place. A native test also guards against a removed item with an impossible original activation level.

All 304 native tests across 32 game targets passed, including 52 application tests. The full verification script completed in 1,665.60 seconds with 128 rejected faults, the earlier campaigns and the new comparisons. We also added the four ring and character Luck cases to the Forest Edge test, ran it directly and repeated all seven comparisons on the same executable. Review caught a reporting error. The room grid contains 139 partial losses. We corrected the table and added a regression check that compares the counts in all seven rows with the validated data. The offline reader now has twelve tests and verifies 525 recorded inputs.

Following that review, the confirmation page and both item generations use the same repair and sale calculations. The screen and the server also share the serial limit. A pristine copy no longer shows an internal stock key as an individual ID. We repeated all 304 native tests, the seven comparisons, 22 earlier campaign suites and both timing runs. The [build record](build.json) identifies the earlier full fault run separately.

The final integrated build and test command took 126.57 seconds with peak RSS of 3,629,684 KiB. The executable was 1,414,152 bytes. Builds were incremental with cached actions. Separate workers prepared the catalog, equipment calculations, combat and inventory integration, screens and comparison harnesses. The repairs required no manual corrections from the developer. The measured build and verification times exclude the time spent authoring and reviewing code.

## Local HTTP timings

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/outfit_bench.py) · [Offline checks](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| First wear (ms) | 128 | 3.1168 | 3.4012 | 3.0830 | 3.3036 |
| Swap (ms) | 128 | 3.0919 | 3.3990 | 3.0582 | 3.2586 |
| Equipment (ms) | 128 | 0.3069 | 0.3872 | 0.3125 | 0.3863 |
| Remove (ms) | 128 | 3.1249 | 3.3700 | 3.0592 | 3.2581 |
| Ready (ms) | 8 | 0.6634 | 0.8213 | 0.6758 | 0.8863 |
| First equipment response (ms) | 8 | 1.0365 | 2.0040 | 1.0448 | 2.2868 |
| Process elapsed (ms) | 8 | 218.0070 | 225.2044 | 215.5704 | 220.6852 |
| Server peak (KiB) | 8 | 1706.0 | 1712 | 1712.0 | 1712 |

Each run started eight Linux processes on CPUs 14 and 15. Each process began with twenty identical Wolf Fang Necklaces and a Coven Amulet. In every cycle we equipped one new necklace, swapped to the amulet, read the equipment screen and removed the amulet. Four warmup cycles left 128 measurements per operation across the eight processes. The game finished at revision 97 with 21 identified items, all 24 backpack slots occupied and no gold or turns spent. The driver checked every saved file and repeated the final stale removal.

Request times include a local connection through the full response. Elapsed time includes checks. Peak memory uses the server's Linux VmHWM. With eight processes the nearest-rank p95 is the maximum. We did not measure browser rendering, network transit, a production database or a comparable deployed TypeScript endpoint.

## Remaining limits

This build uses one local character, automatic melee and a 64 KiB save. The five backpacks and belt slot bonuses are covered in service projections. The current drop pool does not award a backpack or rolled instance bonuses. The live capacity remains 24 plus eight with a stored active Champion expiry. Full workshop crafting, other combat styles, accounts and multiplayer are separate work. A test fixture that supplies an item does not demonstrate a playable source.
