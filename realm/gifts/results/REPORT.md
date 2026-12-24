# A legendary reward arrived in a full backpack

The private test character had 24 occupied slots and an unclaimed **Vermin's Bane**. Selecting **Claim gear** delivered Ratcatcher's Gloves #1000001720. The backpack now showed **25 / 24** and a warning. Equipping the gloves brought it back to **24 / 24**. The character gained five attack and three dodge. This 360-pixel browser walkthrough ended with the exact 1,117-byte file expected by the independent fixture. It has no checked-in record. One of the [saved campaigns](gift_restart.json) also claims the gloves into a full backpack.

The full bag, earlier kills and one point payment were supplied. Another character began one kill short and reached 5,000 through an actual encounter. A later fight in the gloves lasted twelve rounds. Nine incoming hits left 199.73 of the original 200 durability. We did not play 5,000 fights from a new account.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Award identity](../src/lib.rt) · [Delivery ledger](../../app/src/deliveries.rt) · [Equipment](../../app/src/rack.rt) · [Build record](build.json)

## What happens at collection

The [original claim service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/achievementService.ts) creates an item in the same transaction that marks its achievement paid. It does not check for an available backpack slot. The private service fixture collected all nineteen awards on a supplied full inventory. This increased the number of carried items from 24 to 43. One player-facing native trial checked the transition from 24 to 25.

The original creation can leave condition unset. The equipment service then reads the template maximum. The native rack records that effective starting condition explicitly. Every award is a distinct legendary copy with no random bonus. A claim neither changes the next adventure draw nor spends turns. The Blade is the only award with a special weapon gate. Carrying it is allowed below Melee 30. Wearing it requires the full level. If broken, it still selects melee but contributes no numeric stats.

## A retired number still matters

The [native record](../../app/src/deliveries.rt) retains the achievement, serial, committed revision and time, plus the revision and time of any later removal. Each serial reserves its whole block of possible item identities. A retired gift cannot stand in for a missing craft, a drop, a training weapon or a Forge sacrifice. The reader checks the issue against the earned and claimed milestones and the current rack. It rejects a second delivery or a live item at an already retired number.

The [history reader](../../app/src/profile.rt) keeps departure equipment independent of today's inventory. It can replay a valid old fight after the gloves have gone. It rejects a departure before delivery or after retirement. Older combat reports have millisecond timestamps without the full action order. An exact tie cannot establish which event came first, so the reader accepts it. These checks address consistency and do not authenticate the save against a malicious directory owner.

## The armor ceiling changed

The [mixed-equipment calculation](../../checks/gift-bounds.mjs) uses the original service to evaluate slot combinations. A Crystal Core Charm adds five armor to the earlier 249 ceiling. At **254 armor** the main hand is a Boar Tusk Mace. Substituting a Bandit Lord's Blade gives 253 because it occupies the same slot and lacks the mace's one point. An early application test expected 254 in both cases. We corrected that test and now check the mace and the working and broken Blade separately.

The equipment bounds are per stat. They do not establish that one ordinary sequence of random draws yields every maximizing item. In the current set the health bonus reaches 115. Including two additional Vex shields in a separate calculation gives 129, one beyond the broad 128-point equipment allowance. They are absent from this release. Any future exchange must address that limit before issuing them.

## Comparisons and refusals

| Recorded check | Coverage |
|---|---|
| [Award decisions](gift_replay.json) | 8,546 comparisons, 8,318 refusals and 20 negative controls |
| [Original claims](gift_replay.json) | 19 families across 11 slots, bag from 24 to 43 items |
| [Mixed equipment](gift_replay.json) | 137 crafted kinds, 4 starters, 19 gifts and 668 repeated-stat cases |
| [Working maxima](gift_replay.json) | 254 armor, 115 health, 1,015 HP with gear and 900 without, excluding unconfirmed Vex kinds |
| [Saved campaigns](gift_restart.json) | 2 supplied starts, 16 projected writes and 40 damaged saves |
| [Every reward in play](collection.json) | 19 rewards claimed, worn and lost on the rebuilt game, 7 from the backpack, 6 from the stash and 6 in a repair |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [original fixture](../../checks/gift-reference.mjs) checks the nineteen claims, creation defaults, sale refusals and slot requirements. The [native probe](../../checks/gift_replay.mjs) also checks local identity and historical timing rules. The 8,546 rows combine 165 reverse lookups, 158 award lookups, 1,580 time comparisons and 6,643 issue decisions. These are not 8,546 original database operations.

The [campaign forecast](../../checks/gift-plans.mjs) and [HTTP checks](../../checks/gift_restart.py) exercise delivery, competing submissions, lost replies, use, storage, discard, restart and continued play. The first Linux driver used the wrong reference path. The next run exposed a contradictory supplied history. An untouched starting site in the named PR5 format could not coexist with the supplied cache stock. We used a PR6 history after abandoning the site and kept the original rejection rule.

## Proof and cost

The named postconditions check the two-way award mapping, exact item number, serial range, issue preconditions and time eligibility. The full decision to grant equipment, its storage, page behavior and whole fights rely on the application and comparison tests. All ten new deliberate faults failed verification with examples. The checker also refused forty corrupted copies of those failure messages.

The final game build took 595.35 seconds and reached 6,643,024 KiB. All 654 tests across 48 targets passed, including 223 application tests. The 2,552,472-byte binary matched its verification output with no outstanding axiom file. The [manifest](build.json) binds 791 inputs and the records of the [rules](gift_replay.json), [campaigns](gift_restart.json) and [earlier path](arrival_compare.json).

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 41 parts and ran up to 3 at once. The 40 groups of deliberate faults passed in that run, which took 1,682.80 seconds. The remaining part stopped because our private copy lacked an earlier release's [build record](../../tokens/results/build.json). We added that file from the same commit and repeated the part alone in 305.98 seconds. That whole second run took 306.04 seconds. Added together, the accepted parts ran for 4,992.71 seconds. The largest process reached 1,654,884 KiB. The accepted parts rejected all 330 deliberate faults across the native game and completed the historical replays with the same executable. The limit of 3, the 305.98 seconds and the forty corrupted messages come from logs that we do not publish.

Builds used the existing compiler and action cache. These times exclude design, review and repair work.

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/gifts_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Open achievements (ms) | 128 | 0.4877 | 0.5776 | 0.4820 | 0.5976 |
| View Vermin's Bane (ms) | 128 | 0.4041 | 0.5024 | 0.3952 | 0.5201 |
| Claim legendary gloves (ms) | 128 | 3.8058 | 4.1643 | 3.7345 | 4.1152 |
| Inspect full backpack (ms) | 128 | 0.4080 | 0.5161 | 0.4034 | 0.4886 |
| Equip legendary gloves (ms) | 128 | 3.5446 | 3.9713 | 3.4704 | 3.8208 |
| Reload equipment (ms) | 128 | 0.3907 | 0.5205 | 0.3862 | 0.5154 |
| Ready (ms) | 8 | 0.6299 | 0.8711 | 0.5919 | 0.9037 |
| First achievements response (ms) | 8 | 1.3176 | 2.6373 | 1.2562 | 2.7386 |
| Process elapsed (ms) | 8 | 679.4253 | 695.6644 | 658.5627 | 669.9815 |
| Server peak (KiB) | 8 | 2952.0 | 2956 | 2952.0 | 2956 |

Each process starts with twenty supplied characters. Each character collects and equips one pair of gloves. The driver checks the exact files, duplicate and locked claims, stale forms and restart behavior. Four warmups leave sixteen timed characters in each of eight processes. These timings cover local HTTP with private files only.

## Checking the merged release

Merging the Attribute awards release changed no program input here. A review of the merged code then found two gaps. The gear catalog called a family reward unavailable whenever the player did not own it, even when it was ready to claim. No test destroyed a reward in a repair or discarded one from the stash. We corrected the catalog and added those tests. We also corrected the [Achievements help](../../badges/README.md#older-saves) about goals that can stay locked. This changed three inputs, `realm/app/src/page.rt`, `realm/app/src/deliveries.rt` and `realm/app/src/badge_page.rt`. We built the [merged game](https://github.com/Clar17y/PocketRealm-Rattle/tree/22e8f2c15409bb8823548b73c85035199c949b6d) in a separate directory.

Our first build failed one application test that still expected the old number of unavailable items. The corrected build took 194.47 seconds and reached 6,835,320 KiB. Most results were already up to date from the failed attempt, so this is not the time of a clean build. The shared cache supplied 0 of its 14 steps. All 226 application tests passed, and the program matched its verification output with no outstanding axiom file. We also built a throwaway copy that ignores a reward destroyed in a repair. The new repair test failed there and the other 225 passed.

The packaged game then repeated all 42 campaign comparisons. Of the outputs, 41 matched their recorded files byte for byte. The other campaign, `arrival_compare`, passed every check, but it also hashes each page it opens and that digest changed. We compared its 263 responses from both programs. Only its 16 views of the catalog differed. The [receipt cases](../../tokens/results/protected.py) opened the exact copy, and the [inventory check](../../forge/results/inventory.py) still showed 4, 3, 2 and 0 pairs.

The saved campaigns claim only the gloves, so we took [one more character](collection.py) through all nineteen rewards on the packaged game. It claimed every item into a full backpack and then wore each one. After each change the equipment page added up the worn set as the original does. The character then lost every reward, by discarding it from the backpack or the stash or by destroying it in a repair. The catalog followed every step, and the game refused every second claim. Each save matched its forecast byte for byte. We supplied the kills, the unlocked milestones and the last durability point before each repair. The equipment page does not show magic power to a melee character, so this check leaves out that stat. None of the rewards has ranged power. The [record](collection.json) lists the counts.

The [release record](release.json) lists the changed files, the rebuilt program and every digest. The [checker](check.py) compares it with this report and the recorded campaigns. It does not check the digests of the rebuilt program and the changed files. We recorded those from the build. The failed first build, the throwaway copy and the comparison of responses are only in logs that we do not publish. We did not repeat the full verification or the timings. Those sections describe the program at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/160250b2ff3223c6b30bd7bf57e0c4ecc3d113f9).
