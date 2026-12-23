# Backpack limits change what you keep

**At 24 of 24 slots, you can still fight. What you win may stay outside your backpack.** The native game agreed with the original reward calculations and the expected saved inventory on 818 submissions across 266 synthetic campaigns. In 138 of those games at least one reward needed a later decision.

[Player guide](../README.md) · [Rules](../CONTRACT.md) · [Build record](build.json) · [Offline reader](check.py)

## A chest can list equipment you do not own

In a full-backpack test a Vermin chest rolled four Rat Tails and a pair of Rat Hide Gloves. The [original drop helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/dropRollingService.ts) wrote **neither** to inventory. Both went to pending loot. Its summary also listed the gloves. The helper records the rolled quantity of a non-stackable item even when no instance fits. A stackable that overflows follows a different path.

Our first comparison treated the listed gloves as a grant. The apparent 25th slot in a 24-slot bag exposed this error. The [chest fixture](../../checks/coffer-reference.mjs) now checks the transaction rows. In the game, a pending item has no usable instance until claimed. An old battle report can still show what rolled.

Hidden caches have a second surprise. When every gem overflows and the regular gear roll produces nothing, the [cache service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/cacheLootService.ts) draws a fallback item from the zone. This happened 39 times in the campaign comparison. Skipping that fallback also changes the random numbers used by later actions.

## How the original handles space

| When the pack is full | Outcome |
|---|---|
| Mining into a carried ore stack | Allowed even above the limit. A bonus gem can open another stack and take occupancy over the limit. |
| Crafting an item with no carried output stack | Refused before spending materials, even if using the ingredients would free a slot. |
| Withdrawing into an existing stack | A single withdrawal needs a free slot. A batch can still merge. It stops at the first new item that does not fit. |
| Claiming pending loot | Each selected entry needs a free slot, even for a merge. Confirming with zero free slots loses every entry in that session. |
| Removing gear or losing Champion capacity | Previously owned items remain. Being over the limit blocks travel, including the free return. The player can discard items away from town. |

Stash transfers require town. The original [equipment service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/equipmentService.ts) and [potion service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/consumableService.ts) look up an owned item by ID without excluding the stash. We kept that behavior, including a stashed item that occupies an equipment slot. It never releases two backpack slots. A sale still requires an unstashed, unequipped item.

## What ran

| Evidence | Coverage |
|---|---|
| [Rule comparison](pack_replay.json) · [reference services](../../checks/pack-reference.mjs) | 5,151 probe requests. 1,022 admission decisions, 1,104 consumption plans, 612 transfers, 55 clock pairs, 2,288 selection lists and 70 grants. Five coupled service scenarios covered transfers, withdrawals, mining and crafting, expiry and restoration, and repeated cache grants. |
| [Application comparison](pack_compare.json) · [roll generation](../../checks/pack-rewards.mjs) · [HTTP driver](../../checks/pack_compare.py) | 132 hunts, 80 journeys and 54 rooms. The comparison checked carried quantities, lifetime gear grants, recipe knowledge on room completion, draw cursors, session order and claim behavior. 196 sessions held 62 gear entries and 271 material entries. We claimed 138 entries and discarded 130 in the selected sessions. The other sessions were left intact. |
| [Save and retry checks](pack_restart.json) · [driver](../../checks/pack_restart.py) | Thirteen groups exercised old formats, storage, first-in-first-out consumption, Champion expiry, wilderness discard, item identity, one-shot claims, clock boundaries, simultaneous claims, lost replies, rollback, malformed forms and 36 rejected save files. |

The application comparison generated its expectations before opening the native executable. It uses a fixed clock, Melee 100, no active equipment, common stacks and varying numbers of pristine gloves. Each game that overflowed freed one slot, requested the newest session with a duplicate and an out-of-range selection, then retried twice. The second retry used a current revision after restart. The expected missing session could never award the items again.

We also played a separate campaign in a desktop browser and at a 360-pixel viewport. We selected eight Forest Sage and an Epic Boar Tusk Mace, left two Rat Tails unselected and confirmed the warning. The receipt showed two entries claimed and one discarded. We deposited five of fourteen Copper Ore. With four already in the stash that left nine in each location. A batch withdrawal moved the nine and a pair of gloves, returning the ore to eighteen. A stored potion healed 42 HP to the equipped maximum of 130. We deposited, equipped and removed mace #19. The item remained in the stash. Both layouts fit with all images loaded.

## Verification boundary and corrections

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/7675c79065566133606ac152a2d06738568383d1) preceded the [first kernels](https://github.com/Clar17y/PocketRealm-Rattle/commit/d1bee4298dd8047d9b5998fc7b133f9bf1541a95) and [application integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/9b2ad322a419460f94c68cfb4ac054f7458f36ef). The [native rules](../src/lib.rt) prove exact [admission decisions](../specs/Lib.antt), capacity relationships, conservation for valid transfers, the half-open lifetime and single-grant accounting. They reuse the earlier [inventory proofs](../../../inventory/README.md). Selection order, multi-step transactions, storage and HTTP behavior rely on tests.

Eight [deliberate changes](../../checks/controls.py) challenged the over-limit guard, both expiry edges, both sides of a transfer, free merges, a full bag and an uncharged new stack. All eight failed on the expected obligations. Six produced concrete examples. The equivalent time comparison passed. The diagnostic checker also refused 32 damaged records.

The first build lacked the standard proof tactic. The first proof-control run needed a specification directory, so we added a complete admission formula and verified it. Two rejected grant changes did not print examples. We corrected the expected diagnostics. No obligation was removed. The first PR4 fixture had no direct battle history, and eighteen boar rooms incorrectly used a tier-one discovery. The game refused those fixtures. We supplied a real Field Mouse history and an eligible tier-two discovery. The full set of comparisons then passed.

All 162 native tests passed across 18 targets. The first integrated build took 59.00 seconds. The build with the full admission specification took 55.38 seconds and peaked at 2,457,016 KiB for the timed command. Both reused earlier builds and produced the same game. The full verification run took 737.45 seconds and rejected 76 deliberate faults across the game. After review, the corrected build took 65.10 seconds and produced an 877,944-byte executable. The game and probe matched their respective verifier outputs with no extra axiom files. The [manifest](build.json) lists 347 inputs and binds each raw observation to its executable. Agents worked separately on the inventory kernels, original-service fixture, grant order, interface, lifecycle checks and timing harness. No human intervention was required for the implementation.

### Clock rollback and a crowded campaign

A one-millisecond clock reversal reproduced a misleading startup failure. The server labeled a future-dated session as a corrupt save. The [corrected reader](https://github.com/Clar17y/PocketRealm-Rattle/commit/532ee97a28bae4657006a3d36f1eb667742d9ebc) reports a clock error. The file stays untouched and opens at the creation time. The updated suite also rejects a structurally out-of-order pair of session timestamps. We reran all native test targets, comparisons, earlier campaign checks and both timing runs.

We put 25 identical gloves in a 65,517-byte wilderness save. The server refused the first discard because storing a permanent removal record would exceed the file limit. It kept the gloves and revision. Abandoning one encounter site reduced the file to 65,482 bytes. Discarding a glove now succeeded, bringing the file to 65,504 bytes. A restart and free return home succeeded at 24 slots. **A near-limit file can still reject a removal.** This example had an expendable site. A general solution for long campaigns remains open.

## Local HTTP performance

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/pack_bench.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Split stack (ms) | 128 | 3.3023 | 3.5732 | 3.2710 | 3.9050 |
| Withdraw batch (ms) | 128 | 3.2696 | 4.0712 | 3.2307 | 3.4729 |
| Claim loot (ms) | 128 | 3.2698 | 3.5252 | 3.2211 | 3.5416 |
| Discard mace (ms) | 128 | 3.2743 | 3.5244 | 3.2567 | 3.5478 |
| Storage (ms) | 128 | 0.3090 | 0.3729 | 0.3111 | 0.3736 |
| Ready (ms) | 8 | 0.7014 | 0.8032 | 0.7002 | 0.9347 |
| First storage response (ms) | 8 | 1.1523 | 2.3518 | 1.1198 | 2.2388 |
| Process elapsed (ms) | 8 | 353.0036 | 381.4153 | 349.2254 | 371.4631 |
| Server peak (KiB) | 8 | 1210.0 | 1212 | 1212.0 | 1216 |

Each run started eight local servers on CPUs 14 and 15. Each server processed twenty cycles. A cycle split a stack, withdrew a batch, claimed one entry, discarded a broken mace and read storage. The first four cycles warmed up the game. All histories reached revision 117 with 51 Copper Ore, 64,000 turns, 119 gold and the original random cursor. The driver checked receipts, saves and unchanged reads outside the timed requests.

Client request times cover the connection through the full response. Process elapsed includes checks. The approximate server peak comes from Linux VmHWM. With eight samples the nearest-rank 95th percentile is the maximum. There is no browser painting, external database, remote cache or multiplayer contention in these timings. No like-for-like TypeScript HTTP timing was taken.

## What remains different

The [original pending service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pendingLootService.ts) uses per-player UUIDs and an expiring Redis record. These tests use synthetic storage and emulate the Redis operations. Rattle has one local owner, monotonically increasing session numbers and one revision-protected file. A failed local write preserves the prior expiry. The original can restore a claimed session with a new lifetime on a transaction error.

The local UI addresses stack quantities by template and location. It aggregates repeated carried rows, retaining the count of units older than the stash row for crafting. It cannot expose all original database row IDs. Local limits remain one million units per stored stack and 64 KiB per campaign. The tests do not establish arbitrary database ordering, simultaneous network play or full-game equivalence.
