# The chest still opens at zero HP

**You can now clear sites throughout the nine wilderness regions.** The most revealing case ended with the last enemy dead and the adventurer at zero HP. The game paid the chest, kept the victory in the room log and refused another fight. Treating zero HP alone as a knockout would have changed the reward and the next action.

[Play a site](../README.md) · [Scope](../CONTRACT.md) · [Game code](../../app/src/ruins.rt) · [Recorded inputs and builds](build.json)

## What happened in play

We started one [campaign](../../checks/vault_restart.py) from an older two-zone save. The adventurer traveled to Deep Forest and spent 2,500 turns exploring. Fighting a discovered Treant site cost another 150 turns and took nine rounds. It earned 54 Melee XP, 16 character XP and five Ancient Bark. After a restart, crossing back to Forest Edge left the receipt readable. Clearing a Forest Edge room at the same timestamp replaced the visible receipt correctly.

In a separate full-backpack case, a final damage tick left the winner at 0 of 125 HP. The game recorded no recovery debt. After a restart at 1,666 milliseconds the player still had no HP. At 1,667 milliseconds the first point was available. The overflow expired at ten minutes. This is a specific result for that character and clock.

We also tried the four-room fixture with only 0.03 durability left on each armor piece and 0.09 on the mace. The first room took three player hits and one enemy hit. All four pieces broke, reducing maximum HP from 130 to 125. The adventurer had 107 HP left. The original combat log was byte-identical after a restart. This was an additional manual check, separate from the campaign count below.

In a browser we played four rooms of Young Wolves on a disposable Deep Forest save. An elite had 35 HP, an ordinary opponent 22 and the mini-boss 53. The last 100 turns paid for the last two opponents. The final log showed one elite and one mini-boss defeated, 75 Wolf Pelts, 40 Wolf Fangs and eight Health Potions. The site disappeared and the log still opened. We checked the desktop and 360-pixel layouts.

## Comparison with the original game

We used the [pinned PocketRealm source](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) with deterministic draws and isolated database substitutes. Independent probes and the game executable have separate recorded identities. All five comparisons passed.

| Exercise | Observations | What we checked |
|---|---:|---|
| [Room battles](arena_replay.json) | 7,087 battles and 18 refusals | [Original combat](../../checks/arena-reference.mjs) against [native combat](../../arena/src/lib.rt) over 82,111 rounds and 309,218 draws. All 107 mobs, 11 prefixes and three roles appear in the grid. |
| [Progress](advance_replay.json) | 1,921 cases | [Slot tracking](../../sitegate/src/lib.rt), including 475 partial outcomes, 761 retries and 197 cases that skipped rooms. These groups overlap. |
| [Chest selection](vault_replay.json) | 36,387 comparisons | [Original chest service](../../checks/vault-reference.mjs) against [native selection](../src/lib.rt) across 27 zone and family combinations and 94 layouts. The grid includes 56 threshold cases. |
| [Campaigns](vault_world.json) | 104 submissions in 36 games | The [HTTP comparison](../../checks/vault_world.py) includes all eight wilderness zones beyond Forest Edge, 17 restarts, 42 room fights, five partial defeats and 28 final clears. |
| [Recovery](vault_restart.json) | Five groups | [Restart cases](../../checks/vault_restart.py) include a lost final reply, two simultaneous requests, full bags, cross-zone logs and 56 malformed saves. |

The battle grid deliberately includes brutal matchups and role combinations that a player may never meet. Of 7,087 battles, 493 cleared and 6,594 ended in defeat, including 1,029 with some enemies killed. Those counts do not estimate live difficulty. The room log shows HP and remaining resources after each round.

The [catalog check](../../checks/vault.mjs) retains 453 entries and 48 material keys. The selection order matters even when two awards eventually merge. Earlier recipes count toward the 36 possible identities. For ties at the same required level we use padded identifiers in recipe seed order. A database with different UUIDs may choose a different recipe. Queries without an explicit order use filtered seed order.

## Proofs, failures and cost

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/eb4e93f8fb9f56ed250672fd6784280331dbf350) preceded the [rules](https://github.com/Clar17y/PocketRealm-Rattle/commit/8be4932ca69c1f8183dda3a1886e57933e4d8a35) and [application integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/5bbbb4ba9e13352abed8f4b42e2ef2ba3f59ab50). Native Rattle obligations cover individual properties including role scaling, defenses, poison damage, automatic clear credit, weathering bounds, material draws and mutually exclusive recipe and gear grants. The [fault controls](../../checks/controls.py) rejected 12 new faults, seven with concrete solver examples. Equivalent edits passed. A check on one function does not establish equivalence of the entire service, campaign or storage system.

The first chest test needed an explicit bound on automatic clears. Enemy preparation needed branches before calling scale functions. The first arena build then passed its own tests while the same command failed a separate history proof. Making the shift bound explicit fixed that obligation. One application test still expected old empty-equipment wording.

The service comparison exposed two more differences. After a knockout, the game checked location before recovery even though the knockout itself could move the player home. The native path now checks recovery first. The comparison fixture also omitted recipe knowledge from a prior Forest Edge chest. We corrected its starting state. Both grids and complete saves were checked again.

The final integrated build and test command took 125.68 seconds with peak RSS of 3,203,280 KiB. It used cached actions. The verified game executable occupied 1,248,208 bytes. All 244 native tests across 27 targets passed, including 35 application tests. The [wider verification run](build.json) took 1,277.41 seconds and rejected all 105 deliberate faults, including the earlier controls. The application, campaign and script checks establish observed behavior. There is no whole-application proof.

Separate workers handled room rules, chest data, comparisons and measurement fixtures. Integration required the repairs above and a shared calculation for displayed and actual enemy HP. No manual changes were required to resolve those failures. Build times measure toolchain work, not authoring effort.

## Local HTTP timings

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/vault_bench.py) · [Offline reader](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Automatic room (ms) | 128 | 3.0570 | 3.3903 | 3.0289 | 3.2715 |
| Room log (ms) | 128 | 0.2946 | 0.3798 | 0.2919 | 0.3642 |
| Ready (ms) | 8 | 0.7108 | 1.0555 | 0.6700 | 1.0635 |
| First sites response (ms) | 8 | 1.1782 | 2.5660 | 1.0724 | 2.8562 |
| Process elapsed (ms) | 8 | 74.4496 | 76.9028 | 72.9280 | 87.2373 |
| Server peak (KiB) | 8 | 1404.0 | 1408 | 1400.0 | 1408 |

Each run used eight processes on Linux CPUs 14 and 15. In each process a Melee 100 adventurer spent exactly 2,000 turns clearing five four-room Deep Forest sites. Each paid fight was followed by a read of the same log. The first four fights and reads warmed up the process. The remaining sixteen of each supplied 128 samples per operation per run. Each process finished at revision 57 with 77 HP, 40 kills and 52 rounds. The driver checked every save, replayed the final stale form and required identical response histories.

Timings cover a local connection through receipt of the full response. Process elapsed includes checks. Peak memory uses the server's Linux VmHWM. With eight processes the nearest-rank p95 is the maximum. Browser rendering, network transit and a production database are outside these measurements. There is no comparable deployed TypeScript HTTP measurement here.

## What remains

This release still has one local character, automatic melee and four wearable gear templates. It keeps further equipment and learned recipes. Manual play, other combat styles, broader crafting, shared events, accounts and multiplayer remain open. The 64 KiB campaign limit still applies.
