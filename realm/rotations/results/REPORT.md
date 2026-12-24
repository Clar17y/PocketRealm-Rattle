# Choosing an action can change while the template stays the same

We saved a two-step rotation for an adventurer with 18 stamina out of 103. The first step tried Normal Attack. That costs 20 stamina, so the preview chose Defend. The second step tried Heavy Attack unless stamina was below half, in which case it used Light Attack. The preview picked Light Attack for ten stamina.

We moved the second step up, rested for ten turns and returned to the same template. Stamina now read 71. The preview showed Heavy Attack followed by Normal Attack. The character had 64,790 turns left. Only resting spent turns. This browser check used a separate campaign, a fixed clock, the name “Night & Day” and both desktop and 360-pixel widths.

[Editor guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Template library](../../app/src/playbook.rt) · [Build and observations](build.json)

## What a preview means

The [action chooser](../src/lib.rt) looks up the slot for a one-based round, wrapping after the final step. If the condition matches it selects the second branch. A pin forces Defend. If the selected action is unavailable or too expensive, the ordinary resolver also returns Defend. An affordable alternative is a separate result used during potion handling. A stamina potion can be selected even at zero stamina.

The player screen evaluates each step against current integer HP, stamina and mana with no active effects. It does not run earlier steps, check actual potion stock, roll hits or change anything. In this release the editor saves the active rotation for use in the preview. Direct fights, travel and sites still use their earlier automatic combat paths. The [pinned resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/actionResolver.ts) is only one part of fighting.

The [condition evaluator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/conditionEvaluator.ts) divides before multiplying by 100. With 29 of 100 HP, the intermediate result is 28.999999999999996. The condition “below 29%” can therefore succeed. A named debuff check also accepts a matching positive effect, while a named buff check requires a positive modifier. We retained both behaviors from the source and tested them in the fixture.

## Resetting talents leaves a template in place

The original [template service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatTemplateService.ts) validates both action IDs when supplied with slots. A later talent reset changes which IDs are available. The old slots still exist. Renaming or activating a saved template does not validate its slots again. A subsequent replacement must leave every step available.

The local editor lets the player fix one unavailable step. If more than one step contains a locked action, the player can relearn the required talents or replace the entire list with a single available action. Active templates cannot be deleted. A free player is limited to five templates and an active Champion to twenty. Only creation uses that limit. The expiry test retained twenty earlier templates, edited one, removed another and confirmed that a free character with nineteen remaining still could not create one.

## What matched

| Recorded check | Coverage |
|---|---|
| [Original service and resolver](choice_replay.json) | 2,749 rows, 2,312 choices, 401 validations, 33 creation requests, 3 deletion requests |
| [Choice branches](choice_replay.json) | 50 actions, 8 conditions, 149 pinned, 632 affordable alternatives, 438 wrapped indexes |
| [Restart checks](rotations_restart.json) | 8 scenarios passed, 39 original and 39 named corruptions rejected |

The [catalogue check](../../checks/rotations.mjs) verifies all 50 [definitions](../src/data.rt), including the six consumable actions, twelve defaults and 38 unique talent unlocks. The [service fixture](../../checks/choice-reference.mjs) runs original functions with synthetic player data, a transaction substitute and expiration dates well before and after the run. The [comparison](../../checks/choice_replay.mjs) records success and refusal results. Both branches of every condition run. One of its 438 wraparound cases uses the largest unsigned 32-bit round number, 4,294,967,295. The [native probe](../probe/src/main.rt) tests admission and selection. It does not implement an online session or a database transaction.

The [HTTP campaign](../../checks/rotations_restart.py) uses exact expected file contents and form order. It creates, renames, extends, replaces, moves, removes, activates and retires choices. It covers two tabs, missing replies, stale revisions and characters at the same revision. It tests text containing punctuation, angle brackets, non-Latin characters and emoji. An input of 32 supplementary-plane characters occupies 64 UTF-16 units. An additional character exceeds the server's name limit. The [request reader](../../http/src/lib.rt) accepts a 4,096-byte body and refuses 4,097 bytes. The local game still limits the entire save to 64 KiB.

The same 39 malformed template records were tried against the original save and a named save. They include impossible identifiers, timestamps, encodings and conditional slots. The original save refuses startup on corruption. A damaged named character returns an unavailable response without stopping play in the other campaigns. A known action that has since become locked is valid history.

## Proof and repairs

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/7295714a4d32b210e8edbaea53769937712f8ade) preceded [the checked library](https://github.com/Clar17y/PocketRealm-Rattle/commit/817b87b8b08247f04102efb3c2f7aece49a10455) and [playable editor](https://github.com/Clar17y/PocketRealm-Rattle/commit/bf8f910f140d37e27cfeaaef96392156f4b4a49e). The [specifications](../specs/Lib.antt) cover fields, admission, creation limits, deletion priority, cyclic indexing and branch choices. The implementation reuses the [condition and resource logic](../../../actions/src/lib.rt). The complete HTTP editor, rendering, file replacement and original service comparison are tested empirically.

The first integration rejected a newline in a template name as a malformed form. We now distinguish invalid name content from broken form encoding. A control character in an effect name also fails on submission and on reload. The first diagnostic reader expected the same obligation names on both return paths. We corrected the expected names and witness checks using the preserved diagnostics. All thirteen new deliberate faults were refused and twelve produced at least one concrete example. An equivalent change passed.

The final cleanup builds the available choices once for both menus, borrows the active template once for display and remembers whether there are zero, one or several locked steps. It still checks every slot in a proposed edit. We did not measure the isolated effect of those changes.

## Build and verification cost

The first checked library took 36.07 seconds to build and the probe took 28.31 seconds. Four application builds took between 171.49 and 237.75 seconds each. The last used a peak of 4,472,564 KiB and produced a 1,685,872-byte game. The executable matched its verification output and had no outstanding axiom file. All 36 test targets passed 381 native tests, including 84 application tests. We reran 29 earlier campaign checks as well as the new editor scenarios.

The [full verification script](../../../scripts/verify-realm.sh) took 2,170.91 seconds with peak resident memory of 1,445,328 KiB. It rejected 172 deliberate faults across the game. The runs used a shared Linux build cache. Other compilation could run at the same time. These figures show what it cost to check this change in an existing checkout. They cannot estimate a clean bootstrap or isolate authoring effort. Separate automated workers covered the rules, original service replay, player pages and restart checks. We did not time a human implementation.

## Local editor requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/rotations_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| New template (ms) | 128 | 3.3097 | 3.9500 | 3.2998 | 3.6858 |
| Add condition (ms) | 128 | 3.3096 | 3.6509 | 3.3017 | 4.0138 |
| Swap steps (ms) | 128 | 3.2968 | 4.4038 | 3.2881 | 5.0112 |
| Open step (ms) | 128 | 0.3715 | 0.4843 | 0.3757 | 0.4691 |
| Replace condition (ms) | 128 | 3.3013 | 4.0781 | 3.3095 | 3.8447 |
| Remove step (ms) | 128 | 3.2944 | 4.1424 | 3.2842 | 3.8833 |
| Activate (ms) | 128 | 3.2724 | 3.5907 | 3.2560 | 4.0432 |
| Active preview (ms) | 128 | 0.3681 | 0.4639 | 0.3587 | 0.4712 |
| Open previous (ms) | 128 | 0.3634 | 0.4652 | 0.3622 | 0.4398 |
| Delete previous (ms) | 128 | 3.2959 | 3.8453 | 3.2772 | 4.7773 |
| Ready (ms) | 8 | 0.6055 | 0.7662 | 0.6437 | 0.7556 |
| First templates response (ms) | 8 | 1.0468 | 2.3463 | 1.0802 | 2.0932 |
| Process elapsed (ms) | 8 | 1149.6760 | 1212.7741 | 1141.5936 | 1208.3256 |
| Server peak (KiB) | 8 | 1552.0 | 1556 | 1552.0 | 1556 |

Each run started eight fresh Linux processes pinned to CPUs 14 and 15. Each process opened an existing template and ran twenty cycles, with four for warmup. In a cycle the player created a replacement, added a condition, moved the step, opened it, replaced its condition, removed the other step, activated the new template, checked the preview, reopened the old one and deleted it. This keeps at most two templates in the library.

The driver checked the returned choices and compared all 140 writes per process with its predicted bytes. The last revision was 142. The stored starting grant stayed at 86,400, with 64,800 shown on screen. The original campaign and an observer character were untouched. After measurement the driver resubmitted two stale forms and checked both refusals.

A request includes the loopback connection and complete response. Elapsed time also includes checking the page and files. Server peak is Linux VmHWM. The p95 for eight fresh processes is the largest observation. The page timing excludes painting it in a browser. These runs do not measure long libraries, an online database, multiplayer contention or a speedup over TypeScript.

## Final page changes

The [recorded build](https://github.com/Clar17y/PocketRealm-Rattle/tree/500648ae60747821cbdfabacea2064a3992d97af) above precedes two small edits. We removed a style for a template link that never appeared in the main navigation. We also shortened the instructions for removing a condition. The editor ignores any effect name left in the field once both choices are None. The release build took 203.04 seconds and reached 4,535,624 KiB. The 36 test targets, editor campaign, packaged launcher and ten-operation workload passed again. The release executable had SHA-256 `1ef2f2f70dd990b22477d601327df86272387461e6ee40eb21df6087f1f96cb1`. We kept the timings paired with their original source and executable.

A further test used a 65,413-byte save. The active template had one Light Attack and the second had 497 identical steps, each with a 60-byte effect name. One more step would have produced 65,544 bytes. The request returned `CAMPAIGN_LIMIT` and the old bytes stayed intact. We removed a step, restarted the server, added the step back and cleared its condition with the effect name still filled in. The final file matched the expected bytes. A long rotation can leave too little space for actions that grow the campaign. Removing steps makes room again.
