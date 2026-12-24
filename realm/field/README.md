# The first journey outside Millbrook

[Build and launch](../README.md#build-and-launch) · [Measured results](results/REPORT.md) · [Travel and gathering rules](CONTRACT.md) · [Rattle implementation](src/lib.rt)

A player can now **travel to Forest Edge, gather materials, gain levels, return to town and sell inventory**. These actions run in the same native process as recovery and training. Each accepted action updates the local campaign once.

## Try the route

This example uses **Existing adventurer**. A [new named character](../arrival/README.md) already starts at Forest Edge with six ore, six logs and no sage available to gather.

1. Recover if needed. Travel from Millbrook to Forest Edge for 50 turns.
2. Offer 480 turns for Copper Ore. A new free character makes 16 mining actions and gains 80 Mining XP, enough for level two. A fresh local draw stream also gives two Rough Rubies.
3. Visit Skills and Inventory. The supplies remain in the pack when you change screens. Sales are available in town.
4. Return to Millbrook. Sell seven ore, then travel out again. Both moves are free because the destination is the previous location.
5. Offer 319 turns at level two. With enough remaining capacity, the ten actions cost 300 turns and yield eleven ore.

The original adventurer starts with two connected zones and one known node of each kind on the first visit. Each starts with 80 units and decays with time. **Revisiting does not refill a node.** The [exploration update](../trail/README.md) lets you discover additional spots. Gem draws are deterministic for replay. The example assumes a new stream and enough capacity. A prior action can change later results.

## What carries forward

An [old-save adapter](LONG_SAVES.md) keeps campaigns usable when a discovery or skill clock is older than the one-year input limit of the numerical libraries. A clock running backwards still causes a refusal. The game preserves the actual timestamps on reads and on clocks untouched by a write.

The new snapshot format adds locations, the previous zone, discovery time, node balances, draw state, inventory, gold, XP and skill clocks. Opening a previous save does not change it. The first successful write upgrades the same campaign. The [restart checks](../checks/upgrade.py) include a saved battle, repeated old forms, a twelve-hour XP reset and malformed snapshots.

Use a separate directory for each campaign. A newer save cannot be opened by the earlier binary. Stop the game before manually copying a save, and keep a backup when testing an older build. The application still serves one synthetic character on loopback. There is no production data or deployment.

## Reproduce

Use the [Linux game setup](../README.md). The first two commands read the saved evidence and run its tests offline. For the original source comparison, run the first at [the checked game and report revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/ba426f9bae30aa9d0deb6e3976c2928ef1742d74). Omit `--verify-sources` when inspecting the report from a newer checkout.

```sh
python3 -B realm/field/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/field/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```

The full scripts run both the first campaign checks and this extension. Node 24.24.0 is required for reference tests only. The native application uses the same [build](../../scripts/build-realm.sh) and [launcher](../../scripts/play-realm.sh). New timing files go under `ordered/realm/field`. The earlier campaign’s [published results](../results/REPORT.md) remain a separate historical record.
