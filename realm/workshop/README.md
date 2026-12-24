# The Millbrook workshop

[Build and launch the game](../README.md#build-and-launch) · [Results and measurements](results/REPORT.md) · [Seven recipes](CONTRACT.md) · [Native logic](src/lib.rt)

This guide covers the first seven workshop recipes. The [expanded catalogue](../artisan/README.md) includes Tanning, Weaving and all fourteen potions. You can use three Copper Ingots to [make a Copper Helm](../smith/README.md). The workshop is part of the existing Rattle application. It shares one turn bank, inventory and save with the [Forest Edge journey](../field/README.md).

## Try it

1. Travel to Forest Edge. Offer 180 turns for Forest Sage and another 180 for Copper Ore. A new free character with enough capacity gets six of each.
2. Return to Millbrook and open Workshop. Craft three Copper Ingots. The order consumes six ore and 15 turns.
3. Brew two Minor Health Potions. The remaining two sage can make one Minor Stamina Potion. Both recipes consume the same stack.
4. In Inventory, use a health potion if injured. It heals up to 50 HP. Stamina potions are reserved for combat. You can sell either potion for two gold in town.

All seven outputs stack. The [stash](../pack/README.md) can supply ingredients. A new output requires a free slot before crafting starts. The complete order must fit the materials and turn balance. A rejected order does not charge for the part you could afford. The new two skill records track refining and alchemy separately. A level increase in one changes neither the other’s reset clock nor its award.

## Continuing a campaign

The server opens both earlier save formats. It keeps an existing Forest Edge save unchanged on reads and refusals. The first successful craft writes PR3, with seven product counts and two additional skill records. When reopening, use the same private directory and an application at least as recent as the last successful write. The older binary cannot open this format.

The measurements here used a synthetic player and two zones. The [current game](../PROGRESS.md) also supports named characters and travel across the map. Web forms use local item numbers, and the original TypeScript application is unchanged.

## Reproduce

Use Python 3.11 or later for the stored [service comparisons](results/work_compare.json), [restart cases](results/work_restart.json) and timing summaries. The first two commands run offline. The last two use the pinned game fixture, Node 24.24.0 and the existing Rattle build as described in the [Linux setup](../../README.md#reproduce-from-source).

```sh
python3 -B realm/workshop/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/workshop/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```

Run the source comparison at [the measured Workshop revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/a18b0d7f78f8960784660cdf04dba15258bbb4d6). Omit `--verify-sources` to inspect the report after later game changes. Each fresh benchmark writes separate records under `ordered/realm/workshop`. To limit parallel proof checks set `RATTLE_CONTROL_JOBS` to one or two. Set `RATTLE_CONTROL_SERIAL=1` to run the earlier separate-build path.
