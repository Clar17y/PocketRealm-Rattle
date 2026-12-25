# Travel beyond Forest Edge

[Build and play](../README.md#build-and-launch) · [Measured journeys and failures](results/REPORT.md) · [Travel rules](CONTRACT.md) · [Combat and exploration rules](../frontier/CONTRACT.md)

Open **Map** to see places you know and the paths leading out of them. A question mark shows an undiscovered path. Its percentage is the earliest point at which exploration can reveal it. Finishing an area reveals its remaining exits.

## A first trip

1. Recover in Millbrook and travel to Forest Edge. Rest to replenish health and stamina. [Equipment](../kit/README.md) can help you survive longer journeys.
2. Choose **Explore** and offer 100 to 2,500 turns. The highest unlocked tier advances exploration. A lower tier pauses it. At each quarter of a zone a new tier opens.
3. Deep Forest becomes discoverable at 40% of Forest Edge. Cave Entrance becomes discoverable at 60%. Once you find either path, choose its card on the map and review the fare.
4. Travel from the forest costs 50 turns and can trigger several ambushes. Your [active template](../ambushes/README.md) starts again for each opponent. Open **Travel log** to check how many turns you used. A defeat can end the trip early. You keep earlier rewards and get back unplayed turns.
5. In the new zone you can hunt, explore, gather and check your [backpack](../pack/README.md). Check the required skill before gathering. New nodes belong to their discovery zone.

## How much does travel cost?

| Departure or destination | Turns | Full exploration | New forward paths |
|---|---:|---:|---|
| Millbrook | Town | — | Forest Edge |
| Forest Edge | 50 | 30,000 | Deep Forest, Cave Entrance |
| Deep Forest | 150 | 45,000 | Ancient Grove, Whispering Plains |
| Cave Entrance | 150 | 45,000 | Deep Mines |
| Ancient Grove | 300 | 60,000 | — |
| Deep Mines | 300 | 60,000 | — |
| Whispering Plains | 250 | 60,000 | Thornwall |
| Thornwall | Town | — | Haunted Marsh, Crystal Caverns |
| Haunted Marsh | 400 | 80,000 | Sunken Ruins |
| Crystal Caverns | 400 | 80,000 | — |
| Sunken Ruins | 600 | 100,000 | — |

**Returning along the last path is free and safe.** It also swaps the two endpoints. You can keep going back and forth for free. In all other cases, town departures charge the destination rate and have no ambushes. Wilderness departures charge the origin rate. Each paid wilderness turn has a 4% chance to trigger an ambush. Reaching a town makes it your home and reveals every neighboring location. A knockout sends you home and clears the free return.

## Keeping a campaign

Old campaigns retain their discoveries. Back up your file before upgrading. The first accepted trip beyond the old two-zone map adds a PR9 record. An older program cannot open that file. The game keeps separate zone progress, resource deposits and encounter sites, plus history for travel, hunting and exploration. It checks that each new world save reopens before publishing the write.

You can discover, [fight](../vault/README.md) and abandon sites throughout the world. You can [wear and repair later equipment](../outfit/README.md) as you reach the required levels. A discovered world event is only a record until [world events](../worldevents/README.md) begin. In a solo campaign a discovered boss is only a record too. The 64 KiB campaign limit still applies. A save that would pass it first loses the sites and gathering spots that time has emptied.

## Reproduce

Use Python 3.11 or later for the offline checks. Check source bytes at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/1f359992749011d7d0da8340e67ca6b1722716f0). On later revisions omit `--verify-sources` to read the saved evidence without comparing current files.

```sh
python3 -B realm/atlas/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/atlas/results
python3 -B -m unittest discover -s realm/checks -p test_art.py
```

For new runs use the [pinned Linux setup](../../README.md#reproduce-from-source). The two catalog checks read the original Git objects and verify the native tables. The full run builds the game and checks earlier campaigns too. Timings appear in `ordered/realm/atlas`.

```sh
node realm/checks/roster.mjs
node realm/checks/relics.mjs
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```
