# The earned point that broke the character screen

A supplied level-100 character had 105 unspent points, including one from an earlier award. Selecting **Claim points** for Legend brought the balance to 108. On a 360-pixel browser screen we selected all 108 for Strength. The receipt showed a new total of 108 and zero unspent. The character still showed four lifetime achievement points. The 1,052 bytes on disk matched the independent forecast. This browser session has no checked-in record.

That path failed in the first native application build. The underlying payment and allocation were valid. The character page called an older validator that allowed only 104 total points. The server returned 503 while preparing the six selectors. In a sweep of fourteen paths at eighteen checkpoints, six character reads failed. All eighteen submitted actions produced the predicted saves. The corrected renderer now checks the same earned budget used by submission. All 252 reads then returned 200. Neither sweep is checked in. The [saved campaigns](reward_restart.json) below repeat the claims and allocations against the final build.

[Player guide](../README.md) · [Frozen contract](../CONTRACT.md) · [Credit arithmetic](../src/lib.rt) · [Spending rule](../../attributes/src/lib.rt) · [Payment history](../../app/src/attribute_awards.rt) · [Build record](build.json)

## How many points can a player actually earn?

The original catalogue has 32 point awards worth 56 points. Five starting points and 99 level gains bring the widest arithmetic case to **160**. A synthetic all-Vitality character therefore has 900 base HP. Allowing the existing maximum equipment input of 128 raises the supported ceiling to 1,028.

There is an important difference between a projected counter and a payable milestone. Fourteen definitions worth 27 points have a counter the current game can display. Recipe Collector is worth one of those points. Its recipe count is visible, but its metric, 14, has no active unlock subscription. The [local admission rule](../../badges/src/lib.rt) allows thirteen point-bearing definitions worth at most **26 points**. Even that sum does not show that every goal is reachable in an ordinary campaign. A character who [starts tracking late](../../badges/README.md#older-saves) can miss World Walker, Veteran and Legend, which together pay seven of those points. No character receives the difference merely because arithmetic is checked through 160.

A named character must balance exactly. The sum of the six attributes and unspent points equals four plus the current level plus paid rewards. Earlier anonymous profiles have a five-point Vitality floor and a bounded total. The reader now checks unspent points even if all attributes are unchanged. The malformed-save fixture caught an older starter with an extra unearned point that previously opened without a payment.

## A later achievement cannot rewrite a fight

A payment records its definition, revision and time. It must correspond to a real collected reward. The [battle reader](../../app/src/profile.rt) uses the credit available by the recorded departure time. A supplied 105-point history that preceded both payments was refused, even though the current character could afford it. The earlier 104-point functions keep their limits. The application now calls the wider ones for spending and for every kind of battle, and the save reader holds each character to the points it has been paid. In the wider path, level-based spending, HP, cache Luck and combat checks retain their own domains. Melee, Ranged and Magic levels still stop at 100.

Old combat records store time in milliseconds. If two actions share that time, the file does not identify their complete ordering. The command path itself is serialized. The file checks cannot authenticate an arbitrary edited history or infer missing dates.

## Evidence

| Recorded check | Coverage |
|---|---|
| [Native rules](reward_replay.json) | 8,481 comparisons with the original, 219 local cases and 41 negative controls |
| [Point budgets](reward_replay.json) | 32 definitions worth 56 points, synthetic limit of 160 points |
| [Luck and combat](reward_replay.json) | 644 Luck boundary pairs and 52 combat profiles |
| [Saved campaigns](reward_restart.json) | 4 supplied starts, 18 projected writes and 25 damaged saves |
| [Adventures with 107 points](outings.json) | 390 outings and 728 battles from the original's records |
| [Earlier character path](arrival_compare.json) | 16 saved snapshots |

The [reference](../../checks/reward-reference.mjs) and [strict comparison](../../checks/reward_replay.mjs) run 503 credit decisions, 333 allocations, 1,258 health inputs, 1,614 Luck cases and 4,992 combat inputs. The 219 local-only rows are explicit rejection and admission rules. The combat input comparison uses the earlier melee equipment masks. It does not replay every possible template, accessory and journey. The 160-point cases use supplied entitlements.

The [independent plans](../../checks/reward-plans.mjs) and [actual HTTP changes](../../checks/reward_restart.py) include a named veteran, a hunter, an expedition and a knockout. They cover competing claims, lost replies, conflicts, recovery, restarts and 25 damaged files. One hunter reached 107 Vitality, while the browser example used 108 Strength. Prior characters retain their earlier payment-free format.

Above 104 points, those campaigns only fight direct hunts. The [outings check](outings.py) covers the other kinds of saved battle in the packaged game. Existing comparisons already hold the original's results for rooms, expeditions, trips and hunts by characters with at most 5 Vitality. We gave each character 107 instead, with level 100, 5,000 older kills and two supplied awards to pay for them. Extra Vitality changes only health, so whenever the original character won every fight, our save had to hold the same numbers with only the extra HP from those points. All 390 outings did. They include all seven kinds of saved battle, and one hunt and several ambushes that follow a player's own template. Each report was the same after a restart. This check raises Vitality alone. From the achievement record it compares only payments and claims, so counters, sightings and new unlocks are not covered here.

We left out 167 outings from those comparisons. More health could change a loss or a draw and everything after it, so each campaign stops there. It also stops at a wait, a recovery or any other action the check does not repeat. We skipped whole campaigns that start in an older save format, knocked out or with health still returning, and the 167 include their outings.

The same script tries two limits. A claim may fill a save to exactly 65,536 bytes. With one byte more it is refused and the file stays as it was. The other is the point budget of an old fight. A named character spent 108 points and fought at level 100. We then lowered the saved XP by one, so that the fight would have started at level 99 with one point too many. The game refused to open that character and still opened the unchanged one.

## What the verifier checked

The native contracts constrain credit and debit arithmetic, valid budgets, invalid inputs, resource bounds and combat helpers. The whole browser interaction, event routing, payment serialization and storage transaction are tested. No single proof establishes that every campaign transition is correct.

Fourteen new deliberate faults were refused. Thirteen had at least one concrete witness. They include removing payment, reusing the earlier Luck cap and offering points without credit. The first diagnostic run exposed the solver's branch-specific goal labels and an exact-boundary rejection without an example. The corrected checks preserve those distinctions. Test development also required explicit combat bounds, a probe proof file and a legal character upgrade instead of changing a private test flag. A cleanup pass reused combat dispatch, the catalogue size and parsed balance fields.

## Measured cost

The final game build took 562.52 seconds and reached 6,708,912 KiB. All 634 tests across 47 targets passed, including 214 application tests. The 2,526,984-byte binary matched its verification output with no outstanding axiom file. The [manifest](build.json) binds 773 inputs and the records of the [rules](reward_replay.json), [campaigns](reward_restart.json) and [earlier path](arrival_compare.json).

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 40 parts and ran up to 5 at once. They finished in 1,815.57 seconds. Added together, the parts ran for 8,028.86 seconds. The largest process reached 1,659,764 KiB. Together they rejected all 320 deliberate faults across the native game and completed the historical replays with the same executable.

This release follows Achievements. Merging that release changed only guides, reports and their checkers. All 773 inputs still match the manifest, so we publish the measured executable without another build. The [private-group check](../../badges/results/group.py) from that release also ended with the [same four saves](../../badges/results/group.json) on this executable. That run has no checked-in record.

Builds used the existing compiler and action cache and could overlap other compilation. The work included separate rule, service comparison, private game and workload tasks. Build cost excludes design, review and repair time.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/rewards_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Open achievements (ms) | 128 | 0.4771 | 0.6295 | 0.4816 | 0.5761 |
| Claim three points (ms) | 128 | 3.6656 | 3.9900 | 3.6625 | 4.1987 |
| Review attribute balance (ms) | 128 | 0.4920 | 0.6788 | 0.4780 | 0.5952 |
| Allocate 108 Strength (ms) | 128 | 3.6984 | 4.1269 | 3.7047 | 4.1225 |
| Reload character (ms) | 128 | 0.3858 | 0.4683 | 0.3857 | 0.4544 |
| Ready (ms) | 8 | 0.6717 | 0.9733 | 0.6624 | 0.8691 |
| First achievements response (ms) | 8 | 1.4251 | 2.9618 | 1.3847 | 2.6584 |
| Process elapsed (ms) | 8 | 680.6132 | 697.3447 | 654.0862 | 661.3052 |
| Server peak (KiB) | 8 | 2800.0 | 2808 | 2800.0 | 2804 |

Each of eight Linux processes uses twenty supplied veterans. Four warmups leave sixteen measured cycles per process. Each claim pays three points. Each allocation spends 108. The workload checks replies, complete file contents and the final restart. The local request cost includes the storage transaction. It is not a measurement of an isolated proof or a comparison with a deployed server.
