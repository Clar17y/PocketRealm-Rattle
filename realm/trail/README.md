# Exploring Forest Edge

[Build and launch](../README.md#build-and-launch) · [Rules](CONTRACT.md) · [Findings and timings](results/REPORT.md) · [Application](../app/src/journey.rt)

## Start a journey

1. Recover and rest in Millbrook. Travel to Forest Edge and choose **Explore**. Check your health before you start. Losing an ambush can cost gold or send you home. [Set your combat template](../ambushes/README.md) and move any potions you want to use into your backpack before the trip.
2. Choose an unlocked tier and offer 100 to 2,500 turns. The whole offer must be available. If a fight ends the journey, you get the unused turns back.
3. Open **Last journey** to see what happened in order. Every find before an escape or knockout is retained. Stamina and mana carry from one fight to the next. Melee and character XP are awarded after each win.
4. Check **Location** for newly discovered gathering spots. Each has its own capacity and age. Taking ore from one leaves nearby deposits alone. Return to Millbrook to sell your findings and use the [workshop](../workshop/README.md).

Forest Edge takes 30,000 turns to explore completely. A new tier opens at each quarter. Only the highest available tier advances exploration. You can find paths to Deep Forest and Cave Entrance after starting at 40% and 60% respectively. Reaching 100% reveals any remaining exits.

## What persists

The first successful journey extends the same save to PR5. Training, direct hunting and exploration have separate logs. The game retains site occupants, individual deposits, XP, loot and a tally of cache gear by rarity. Older files remain readable. Earlier executables cannot open PR5. Keep a backup before an upgrade.

This study recorded rooms and exits. The [site update](../rooms/README.md) now lets you fight in those rooms and abandon old sites. Use the [world map](../atlas/README.md) to travel to a discovered destination. [Equipment](../kit/README.md) now lets you wear and repair individual cache finds. [Storage](../pack/README.md) holds excess rewards for ten minutes. A discovered world event appears in the journey log without changing other characters or applying shared modifiers. Saves are limited to 64 KiB. An action that would exceed the limit is refused as a whole. **Sites accumulated in the original exploration release.** An expired deposit also stays in the save. Only gathering the last available unit removes a deposit. In the example journey, two sites used 78 and 94 bytes and the copper deposit used 23 bytes. With sites of that size, several hundred can fit alongside a campaign. Exact capacity depends on the occupants, other finds and the latest log. Once little space remains, further discoveries can be refused even with enough turns. In the current build you can abandon a site to free space. A save that would pass the limit also loses its expired sites and deposits by itself.

## Reproduce

Use Python 3.11 or later. The first two commands read the saved records offline. For the source comparison use [the measured version](https://github.com/Clar17y/PocketRealm-Rattle/tree/7755cb64225593f97e46db37cb88d77982a2e630). Omit `--verify-sources` to inspect this report after subsequent changes. Full verification and timing use the [pinned Linux setup](../../README.md#reproduce-from-source).

```sh
python3 -B realm/trail/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/trail/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```

The fresh timing runs are under `ordered/realm/trail`. [The application comparison](results/journey_compare.json) and [restart cases](results/journey_restart.json) are independent of the [selection](results/trail_replay.json), [ambush](results/ambush_replay.json) and [reward](results/finds_replay.json) probes.
