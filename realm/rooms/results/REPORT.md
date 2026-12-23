# Fighting a room in one battle

**The original room resolver and the Rattle probe agreed on 2,510 battles after two ordering checks.** The first issue was name-based ability selection. The second was the order the service sends living occupants into combat. The [campaign comparison](site_compare.json) checked 338 submissions on 145 private saves.

[How to play](../README.md) · [Rules](../CONTRACT.md) · [Ordering clarification](../ORDER.md) · [Build and source hashes](build.json)

## One two-room site

We opened a previously discovered spider site with a high-level synthetic adventurer. The character had 125 HP, 103 of 202 stamina and 63,023 turns. The first room had four opponents. Clearing it cost 200 turns and awarded 31 Melee XP and nine character XP. Four rounds later the player had 105 HP and 130 stamina. The site remained available.

The next room had three opponents. It cost 150 turns, lasted four rounds and awarded 23 Melee XP and six character XP. The chest granted 16 Spider Silk and one Minor Health Potion. The other site stayed on the list. We inspected the first result on desktop and the remaining opponents and final result at a 360-pixel viewport. The pages fit the screen and all displayed images loaded. Reopening the log showed the same rewards at the same revision.

## Two decisions that changed outcomes

**An elite Venomous rat uses spider abilities.** The first replay exposed 207 differences. We kept [regression cases](../src/tests.rt). Every differing room contained an elite rat or boar with the Venomous prefix. The original [role selector](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteMobRoleService.ts) looks for keywords in the family and the prefixed name. The word “venom” selects the spider rotation. A lone elite Venomous Forest Rat took 25 rounds and 67 draws in one case. Selecting the rotation from the family alone had produced 11 rounds and 30 draws. The corrected [native resolver](../src/lib.rt) has an explicit obligation for the prefix.

**Combat order differs from storage order.** Our [first integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/e235ebcc83c8bc7058deb1db3f66e426c61cd53a) kept discovery order for both. We found that the [original helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/helpers.ts) removes occupants in slot order, then sorts the survivors by role and slot for combat. The initial fixture had sorted that result back into storage order, hiding the mistake. After we removed the extra sort and fixed inconsistent starter XP, 27 comparisons against the earlier program differed. We [clarified the rule](https://github.com/Clar17y/PocketRealm-Rattle/commit/d6a64d8b4d2a93c13f4efcce25958cf796e478ce) and retained all layouts. The [slot projection](../../sitegate/src/lib.rt) now carries original positions through the fight. A partial defeat records the correct dead slots for the next attempt.

## What we compared

| Evidence | Observed result |
|---|---|
| [Room grid](room_replay.json) · [original resolver](../../checks/room-reference.mjs) | 17,196 rounds and 89,816 draws. 693 clears, 1,817 defeats, including 604 partial defeats and two cases where the player survived at the 100-round limit. |
| [Chest grid](coffer_replay.json) · [original grant service](../../checks/coffer-reference.mjs) | 18,801 generated cases, including 311 recipe unlocks and 683 gear awards. Every family, one or two rooms, a skipped first room, known recipes and elite counts up to ten. |
| [Service comparison](../../checks/site_compare.py) · [reference fixture](../../checks/site-reference.mjs) | 150 paid fights. 22 intermediate room clears, 59 final clears, 38 knockouts and 31 escapes. Six abandonments, one recovery and one trip succeeded. Of 180 refusals, 143 were stale forms. |
| [Restart checks](site_restart.json) · [driver](../../checks/site_restart.py) | Simultaneous submissions, lost replies on recipe and gear awards, a full two-room run, subsequent hunting and exploration, decay boundaries, abandonment, a nearly full file and 38 rejected malformed or future-dated saves. |

The room grid checks the live party as supplied to the pinned raid algorithm, including all 242 species, prefix and role combinations. It compares round HP and floored player resources, final result, kills, XP, hit counts and draw cursor. The [room service projection](../../checks/site-reference.mjs) composes real pinned helpers with synthetic storage. It tests the order of live occupants before invoking that resolver. A failed room still costs 50 turns per opponent and permanently removes the occupants killed. Only a successful room grants XP. The room-limit cases exercise a defeat even with positive player HP.

The [chest implementation](../../coffer/src/lib.rt) preserves a distinction between the reported roll budget and actual granted drops. Common chests here have an empty ordinary pool after filtering. The original service uses family signature material from the next rarity and does not draw for an empty pool. This is a deterministic comparison with sufficient inventory and a defined order for unordered seed data. It is not an estimate of the chance of finding particular gear.

## File growth

A campaign with 1,605 small sites used 65,516 bytes of the 65,536-byte limit. The first PR6 encoder added three zero fields for every untouched site. It could reject even an attempt to abandon one. The [current format](../../app/src/journal_store.rt) stores only changed site IDs and omits a missing room replay. Abandoning the newest site on the same fixture now succeeds and leaves 65,481 bytes. Growth from a fight or a new discovery can still exceed the limit. Such a request leaves all prior bytes intact.

## What the proofs cover

The [frozen contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/24707d298fad89e289ca86a3de7d237ad440f3e4) preceded the native rules. The [room proof](../specs/Lib.antt), [chest proof](../../coffer/specs/Lib.antt) and [entry calculations](../../sitegate/src/lib.rt) check numerical properties including action costs, timing of effects, remaining enemy masks, clearance XP, elapsed removals, turn cost and reward selection. Ordering across services, HTTP, serialization, the actual screen and the complete game remain empirical.

The first build rejected a multiline proof annotation and missing test preconditions. The next needed loop invariants for counted slots. Both were corrected before the full room grid. The [negative controls](../../checks/controls.py) rejected 13 new faults at the intended proof goals. Seven produced solver witnesses. We corrected the expected witness lists after the runner refused mismatched diagnostics. All 52 altered diagnostics failed classification and three equivalent variants passed. Across the application 121 native tests passed. The final warm-cache build and test command took 29.73 seconds with peak memory 1,999,780 KiB. The 725,664-byte O3 executable matched the checked verdict. The initial room engine, pinned room comparison, chest port and pinned chest comparison took the automated workers about 487, 365, 426 and 265 seconds. These tasks overlapped and exclude host integration.

## Saved room and replay timing

[Measurement driver](../../checks/site_bench.py) · [First run](timing.json) · [Repeat](repeat.json) · [Evidence reader](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Room (ms) | 128 | 3.2359 | 3.4484 | 3.2535 | 3.5343 |
| Replay (ms) | 128 | 0.2747 | 0.3488 | 0.2740 | 0.3515 |
| Ready (ms) | 8 | 0.6341 | 0.8244 | 0.6455 | 0.7320 |
| First sites response (ms) | 8 | 1.0368 | 2.1439 | 1.0444 | 2.1927 |
| Process elapsed (ms) | 8 | 80.1920 | 83.1167 | 79.8317 | 86.6593 |
| Server peak (KiB) | 8 | 972.0 | 976 | 974.0 | 980 |

Each run used eight fresh local processes on CPUs 14 and 15. A level-100 Melee character cleared twenty two-mouse sites per process. We excluded the first four warmups. Every process made 40 kills, gained 160 Melee XP and 40 character XP, and reached revision 57 with 62,000 turns, 93 HP, 36 Rat Tails and 31 Rat Pelts. It also learned one recipe and received one item of gear. The driver checked the complete saved sequence against an independent projection.

The client timed connection through complete response. Checks are outside those request intervals. Process elapsed includes setup and checking. Peak is approximate server VmHWM. The nearest-rank 95th percentile is the maximum for eight samples. This local workload excludes browser painting and multiplayer service costs. Other room sizes and character levels can have different timings.
