# What survives an interrupted journey?

**The player kept the earlier finds and paid only through the losing ambush.** In one browser run, an Elite Web Spinner forced a wounded escape on turn 1,777. The game refunded 723 of the 2,500 turns offered. The player kept two discovered sites, a new copper deposit, three cut gems, Rat Hide Gloves and the loot from the earlier fights.

[Play and reproduce](../README.md) · [Journey rules](../CONTRACT.md) · [Native resolution](../../app/src/journey.rt) · [Saved observations and build](build.json)

## A browser run

A synthetic adventurer began at Forest Edge with 125 HP, 64,800 turns and 105 gold. The journey found a two-room spider site on turn 737 and a two-room vermin site on turn 1,219. They held seven and nine enemies respectively. A new deposit had 62 units of copper. A later cache yielded one Cut Ruby, two Cut Resin and a common pair of Rat Hide Gloves.

The final escape left one HP, 90 gold and 63,023 turns. The journey awarded 13 Melee XP and three character XP. We opened both rooms of the spider listing and checked Inventory. A subsequent 30-turn gather reduced the new deposit to 61 and brought the copper stack to three. All three starter deposits still had 80 units. The desktop and 360-pixel layouts showed the controls, and the phone view of the journey, site, inventory and gathering pages had no horizontal overflow or missing images.

## Three independent comparisons

| Comparison | Inputs and observations |
|---|---|
| [Tape and selections](trail_replay.json) | 9,284 queries, including 1,114 journeys covering 1,008,083 turns and 5,579,737 draws. 168 journeys had no events. Twelve turns had simultaneous outcomes. The site comparison examined 13,056 occupant slots in 12 layouts. |
| [Ordinary and elite ambushes](ambush_replay.json) | 2,424 fights, 32,085 rounds, 199,152 draws, 1,106 victories and 1,318 defeats. No draw occurred on this grid. Fractional stamina and mana at handoff were compared by their binary64 bits. |
| [Caches and events](finds_replay.json) | 14,028 caches plus 1,054 event choices. The cache sample included all four gear templates and five rarities. 12,213 caches gave no gear. |

The [selection harness](../../checks/trail-reference.mjs) uses the original probability model, family selection and site helpers. It stops the ambush service after extracting the selection. The [combat harness](../../checks/wild-reference.mjs) applies the original role modifiers after prefixes. The [cache harness](../../checks/finds-reference.mjs) runs the pinned service with synthetic inventory and space for every reward. It uses seed order where the database specifies no ordering. World events are projected only through the template choice. There is no shared effect, broadcast or boss activation.

The [Rattle probe](../probe/src/main.rt) agreed with every recorded row. These are selected inputs. Counts and victory rates do not estimate player outcomes.

## One saved campaign across many actions

The [campaign harness](../../checks/journey-reference.mjs) composes the pinned services with local orchestration and in-memory storage. It applies the actual turn bank, resource, reward, XP and refund operations. The [loopback comparison](../../checks/journey_compare.py) checked the expected bytes and revision after every action, including refusals.

* [318 submissions in 159 games](journey_compare.json) comprised 159 journeys, one recovery, one return trip and 157 refusals. The refusals included 131 stale forms and two attempts to exceed the 64 KiB save limit.
* Of the journeys, 142 used the full offer and 17 ended early. The player won 593 of 610 ambushes, suffered eight knockouts and escaped nine times. Thirty ambushes involved an elite. We recorded 176 sites, 63 resource discoveries, 27 caches, 39 exit events and eight local world-event choices.
* [Twelve lifecycle checks](journey_restart.json) include two simultaneous attempts with the same form, an unread reply, a separate direct hunt, surviving a five-year gap and 50 malformed or future-dated saves that failed to open. The [restart driver](../../checks/journey_restart.py) checks two Oak Log discoveries with different capacities. Repeated gathers applied decay once. Exhausting one could not redirect another request to its neighbor. The Oak Logs were later used to make 16 planks in town.

A review identified a missing case in the opposite direction. We already tested exploring after a direct hunt. We added a direct hunt after a journey, including one that replaced an empty direct log with a returning enemy. At tier four, an elite Tough Great Boar retained 119 of 120 HP. The next direct hunt reused 119 HP even though the new unprefixed maximum was 50. The second defeat removed that injury because the enemy still had at least the new maximum. Both logs reopened, the previous journal remained byte-identical and the old submission could not charge again. These two cases ran on the same measured binary after the full script run.

The rules separate drawing from resolution. Generating the entire outcome tape consumes the random words of later turns, even if defeat prevents any further awards. The player pays for the full offer before starting. On an abort the journey credits the unused portion, including the aborting turn in the amount spent. The turn balance and fractional carry are evaluated at one instant. The current local write cannot reproduce concurrency between separate original database transactions.

## Proof and build

[Rules recorded first](https://github.com/Clar17y/PocketRealm-Rattle/commit/9ee2e86e33da16f76a6df879be0cf026dd1d48c4) · [Initial native rules](https://github.com/Clar17y/PocketRealm-Rattle/commit/c9c24df33a2225d4109aaf35d2d772f2b1fdae50) · [Application integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/4207602bdd745594f10a266ef3b301c1c0417f53)

The [journey library](../src/lib.rt) checks tier thresholds, progress and exact refund arithmetic, and calls the checked [tape traversal](../../../traversal/CONTRACT.md). The [site](../../dens/src/lib.rt), [find](../../finds/src/lib.rt) and [combat](../../wilds/src/lib.rt) libraries check additional selection, reward and scaling properties. The tests cover their composition. A successful proof of these numerical predicates does not certify the complete HTTP application, inventory policy or event order.

We kept 15 new [negative controls](../../checks/controls.py), covering elite modifiers, tier thresholds, refund, gating, site selection and cache rewards. Each was rejected at the expected obligation. Seven mutations produced a solver witness. The runner also refused 60 altered diagnostics. An initial run expected a witness for the tier cutoff and another for a fallback member. Both failed their proof obligations without printed assignments. Correcting the evidence classification left the required goals intact. Two packages first lacked separate specification directories for the mutation runner. We added exact predicates for the half-range selection and cache rarity, and challenged them too.

Early native builds rejected indexed assertions without length checks in the test log and the tape fixture. The final app and 12 test targets built with a warm cache in 33.84 seconds with a peak of 1,942,644 KiB. All 98 native tests passed. The full campaign script, including all 45 proof controls and the earlier service and save comparisons, took 449.81 seconds. The 670,864-byte O3 executable matched its checked verdict. The [manifest](build.json) lists 272 inputs and binds each of the five comparisons to its result bytes and program. The first selection, site and ambush workers took approximately 315, 294 and 384 seconds respectively with overlapping execution. The campaign comparison worker took 602 seconds. These are elapsed assignments, excluding host integration, and provide no human productivity baseline.

## Timing the local service

[Driver](../../checks/journey_bench.py) · [First run](timing.json) · [Repeat](repeat.json) · [Offline reader](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Explore (ms) | 128 | 2.9354 | 3.1822 | 2.9003 | 3.1405 |
| Replay (ms) | 128 | 0.2500 | 0.3183 | 0.2489 | 0.2989 |
| Ready (ms) | 8 | 0.6490 | 0.9275 | 0.6364 | 0.8263 |
| First explore response (ms) | 8 | 0.9733 | 2.3876 | 0.9598 | 2.0019 |
| Process elapsed (ms) | 8 | 189.8571 | 202.3617 | 186.6035 | 193.3648 |
| Server peak (KiB) | 8 | 886.0 | 896 | 886.0 | 892 |

Each run used eight new processes on CPUs 14 and 15. Each started at 5,400 turns of Forest Edge progress and completed twenty 500-turn offers. We excluded four warmup journeys from each latency distribution. Every process recorded 11 victories, 14 aborted journeys and 3,848 refunded turns. Progress reached 11,552. The final revision was 90 with 56,028 turns left. Each run records one complete sequence of synthetic saves and the matching per-process hashes.

Request timing includes connecting, receiving the generated page and reading the response through its end. The separate replay reads the same result without a write. Recovery, travel, rest and validation are outside request timing. Process elapsed includes this extra work. The nearest-rank 95th percentile of eight observations is the maximum. Server memory is approximate Linux VmHWM. None of these measurements includes browser painting, a matched TypeScript deployment, remote networking or a multiplayer database.
