# A first character starts with 100 HP and can heal without fighting

The first health read in the pinned game is 100 of 104. The starting Wayfinder Buckler raises maximum HP by four without adding four to the current balance. A new adventurer with zero Vitality heals 0.4 HP per second. After ten seconds the same stored player reads 104 of 104. The stored turn grant is also different from the first screen. The game writes 86,400 turns and immediately displays the free cap of 64,800.

[Start a character](../README.md) · [Frozen rules](../CONTRACT.md) · [Creation code](../../app/src/state.rt) · [Build and input hashes](build.json)

## What the game actually gives you

The [original registration service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts) establishes Forest Edge as the current zone. Millbrook is home and the previous location, so the first return is free. The [discovery service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneDiscoveryService.ts) creates six Copper Ore and six Oak Log units to gather, plus one small site containing one ordinary Field Mouse. These are opportunities. The backpack starts empty.

The character has five unspent attribute points, zero in each attribute and all fifteen skills at level one. Equipment includes a common Wayfinder Buckler with 40 durability, seven accuracy and four maximum HP. The starter weapon is a separate choice. The first stamina and mana reads are 100 of 103 and 50 of 53. Someone continuing a previous campaign still has the original five Vitality, their current equipment and their own history.

There are 252 ways to distribute all five starting points across six attributes. Exactly 126 leave Vitality at zero. A legacy check requiring five Vitality would exclude 251 of the 252 builds. We kept the earlier check for the original adventurer and added the named character's [actual point budget](../../app/src/origin.rt). A character who puts all five into Vitality is still a named character. The stored identity determines the starting rule.

## One game in a browser

With a fixed clock and an isolated save directory, we created Juniper_01 and chose the Training Bow. Equipping it alongside the buckler gave four attack and seven accuracy. At a width of 360 pixels we put all five points into Dexterity. Attack rose to nine, accuracy to twelve and HP stayed at 100 of 104.

Clearing the first room took four rounds and 50 turns. The character finished with 91 HP, four Ranged XP and one character XP, then took the free trip to Millbrook. We created Slate_02 at Forest Edge with a full effective bank. Reopening Juniper_01 still showed Millbrook, save nine, 91 of 104 HP and 64,750 turns. This is a browser observation from the integrated build before the final code cleanup. Outcomes depend on the initial draw stream and subsequent actions.

## What we compared

| Recorded check | Coverage |
|---|---|
| [Starting attributes and gear](birth_replay.json) | 17,310 rows, 462 profiles, 1,980 allocations, 5,550 refusals, 9,780 snapshots |
| [Creation and play](arrival_compare.json) | 2 games, 4 restarts, 16 snapshots, 8 writes, 15 skills |
| [Restart checks](arrival_restart.json) | 12 scenarios passed, 4 characters, 28 invalid saves rejected |

The [creation fixture](../../checks/arrival-reference.mjs) executes the starter lookups and player writes from the original registration function against empty in-memory tables. It supplies an inert account identifier and reads the pinned schema defaults. It also calls the original progression, equipment, health, stamina, mana and turn readers at a fixed clock, with resource reads at zero, one, ten and sixty seconds. No account, remote database, email or authentication route is involved. The comparison covers the non-seasonal start.

The [HTTP comparison](../../checks/arrival_compare.py) builds expected responses and file bytes before starting each private game. It uses the original starting data and its clock projections. The local checks then create two characters whose names differ only by case, advance or skip the guide, claim a bow, spend two Strength and three Dexterity, and mine ore. They also check repeated and misdirected submissions. The post-creation form sequence and local save representation are tested against a separate projection of the local contract.

The [attribute fixture](../../checks/birth-reference.mjs) calls the pinned game code for purchases, gear and combat inputs. Its [probe](../probe/src/main.rt) compared all 462 partial and complete allocations, including the unspent start. The 21 loadouts per profile combine empty hands or a working or broken weapon of each type with a working, broken or absent buckler. That gives 9,702 combinations. Additional health, recovery and cap cases bring the snapshot count to 9,780. The 1,980 accepted and 5,550 refused point requests are counted separately. All 17,310 rows matched.

## Keeping two tabs separate

A tab carries its character name in the URL. A submitted form repeats it beside the save revision. The server checks both before planning an action. The [storage code](../../save/src/lib.rt) compares the exact previous bytes again under the store lock before publishing a replacement. A successful creation expects no previous file. The original campaign has its own path and cannot be overwritten by choosing a new name.

The [restart cases](../../checks/arrival_restart.py) race the same name, lose replies after committed writes, copy controls across equal revisions and reject 28 damaged saves. They exercise room completion, abandonment, losing equipment, returning to a previous location and discovery expiry. A malformed named character is isolated from the others. The separate [storage tests](../../save/test_localsave.py) include concurrent writes and interrupted output. These checks do not establish database transaction isolation or crash safety on every filesystem.

## Proof and build costs

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/0b51160f38641b095ace9a9a7498e2e5bc24589c) preceded the [creation rules and storage](https://github.com/Clar17y/PocketRealm-Rattle/commit/a887bd8560132f8c82199235c43bda67aa949a72) and the [playable integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/56e9b85b9802a839c6702bb3804e3204c7b5ea0e). Rattle checks the explicit postconditions in [the seed and tutorial rules](../src/lib.rt), [attribute arithmetic](../../attributes/src/lib.rt) and [resource routines](../../../resources/src/lib.rt). The twelve new deliberate changes violated those seed, budget, tutorial or deposit checks. All twelve produced solver examples. An equivalent change passed. HTML, filesystem operations, service wiring and full playthroughs rely on empirical checks.

The first integration needed two test callers updated for the starting-profile flag. The first probe invocation used the wrong local directory. The next build exposed missing proof automation for resource inputs. We supplied the default tactic and explicit bounds for Vitality and the current and maximum pools. The first Linux comparison also exposed a Windows-specific fixture default. The script now uses the same local game checkout as the other probes.

The cleanup reuses the verified six-attribute total, the original bytes loaded for a named request and one output buffer for character links and forms. It preserves the separate locked comparison at commit time. The original and cleaned-up programs produced identical recorded results, including the digest of every response in the creation scenario.

The initial rule and storage checks took 31.24 and 32.85 seconds. The health integration took 68.46 seconds. The attribute probe took 18.20 seconds. Before cleanup the [full script](../../../scripts/verify-realm.sh) ran for 2,004.65 seconds with a reported peak of 1,635,644 KiB. It passed all thirteen storage tests and rejected all 149 deliberate faults in the playable game.

The cleaned-up build ran in a separate Linux checkout while the original suite finished. It took 189.29 seconds including native tests and reported a peak of 4,058,744 KiB. The 1,535,680-byte executable matched its verdict file without an outstanding axiom file. Its 34 native targets passed 346 tests, including 66 in the application. We repeated all three new comparisons, 26 previous campaign checks and the six attribute fault controls after exposing the shared calculation. [The build record](build.json) distinguishes the earlier full run from the final binary.

These are selected builds on an existing toolchain with a shared cache. The times depend on cache reuse and concurrent compilation. They exclude idea generation, unsuccessful edits and writing the report. Several agents worked independently on the rules, player interface, storage, fixtures and timing driver. We have no controlled comparison of development effort against a TypeScript implementation.

Review raised an ambiguous error message for writes. A file replacement may be visible even if syncing its directory fails. The game now distinguishes a [failed write confirmation](../../app/src/characters.rt) from a failed read and tells the player to check the character before retrying. We made a private directory read-only and verified the warning on both creation and allocation. Neither pre-replacement failure changed a file. The lost-response test covers the other outcome, where a new revision is already present. We did not induce a physical disk fault after the rename.

The final incremental build took 144.76 seconds with a peak of 4,006,560 KiB. We repeated all 346 native tests across 34 targets, including cached results for unaffected targets, and reran the three comparisons, all 26 previous campaign cases and both timing runs. The final executable was 1,535,680 bytes.

## Local creation and allocation times

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/arrival_bench.py) · [Offline reader](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Create (ms) | 128 | 2.8653 | 3.0351 | 2.8342 | 2.9990 |
| Character (ms) | 128 | 0.3594 | 0.4342 | 0.3557 | 0.4412 |
| Allocate (ms) | 128 | 2.9491 | 3.2333 | 2.9640 | 3.1864 |
| Character refresh (ms) | 128 | 0.3366 | 0.4172 | 0.3397 | 0.4050 |
| Ready (ms) | 8 | 0.5862 | 0.7947 | 0.6127 | 0.7483 |
| First characters response (ms) | 8 | 0.9605 | 2.1867 | 0.9917 | 2.3142 |
| Process elapsed (ms) | 8 | 166.8337 | 172.1958 | 165.1369 | 172.8694 |
| Server peak (KiB) | 8 | 1702.0 | 1704 | 1700.0 | 1704 |

Each run used eight fresh processes on Linux CPUs 14 and 15. Each started with one older campaign and created twenty named characters. Each cycle created one character, read the character screen, spent all five points outside Vitality and read the screen again. The first four cycles per process were warmups. The driver compared the exact saved bytes after creation and spending, checked the other files and checked the response history. Neither creation nor allocation debited the bank.

Request measurements include the local connection through the complete response. Startup times are cumulative from launch. Process elapsed includes the driver's checks. The server peak comes from Linux VmHWM. Nearest-rank p95 over eight processes equals the maximum. There is no network hop to a remote database, browser rendering or account provisioning in this measurement.

## Remaining boundaries

Each campaign has one adventurer. Names are local, case-sensitive identifiers and provide no authentication. Anyone with access to this process can play every save. A single process owns the directory, and each file is limited to 64 KiB. An interrupted response can leave a committed revision, so reopen the character before repeating an uncertain action.

The current guide covers starting, choosing and equipping a weapon. Further tutorial steps, talent purchases, player-controlled combat templates, the full workshop, online accounts and multiplayer remain separate work. The original TypeScript application and database are unchanged.
