# Hunting at Forest Edge

[Build and launch](../README.md#build-and-launch) · [Rules](CONTRACT.md) · [Campaign measurements](results/REPORT.md) · [Combat engine](src/lib.rt) · [Saved encounter](../app/src/hunt.rt)

Hunt spends 50 turns to fight one of eleven creatures using your adventurer's own health, stamina and mana. Training in Millbrook is still free practice. Each has a separate saved replay.

## First hunt

1. Recover and rest in Millbrook. For your first trip, aim for 125 health. Take a Minor Health Potion if you have one.
2. Travel to Forest Edge and open **Hunt**. A Field Mouse has eight base HP. The prefix is rolled when you fight, so the mouse you meet can be tougher.
3. The default rotation uses Light Attack until too tired, then defends. A [saved template](../tactics/README.md) takes its place on the next direct hunt. Open individual rounds to see both attacks. The bestiary keeps a kill count for each creature and variant.
4. A win gives [combat skill](../styles/README.md) and character XP subject to the usual efficiency window. Use the same Inventory to find loot and drink a health potion between fights. Return to town to sell the five additional materials or craft with ore, logs, sage and gems.

You can escape a defeat wounded or cleanly. A knockout costs 30% of your gold, rounds the loss down and sends you home. Recovery costs 125 turns. An injured enemy can return with some of its health restored. A 100-round draw still costs 50 turns but leaves the stored resource pools alone.

## Continue an older campaign

Use the same private directory and keep a backup with the server stopped. Earlier PR1, PR2 and PR3 files remain readable. The first accepted hunt opens PR4. It records the Melee clock, loot, per-species injuries and bestiary, and enough information to rebuild the last encounter. An old form cannot charge the same fight a second time. Older executables cannot open the new format.

The original measurements here used the default unarmed template. The local game now includes [random journeys](../trail/README.md) and [individual equipment](../kit/README.md). [The world map](../atlas/README.md) extends hunting to nine wilderness zones. Network accounts and shared world state remain separate work.

## Reproduce

The first two commands run offline with Python 3.11 or later. Use [the measured source and report](https://github.com/Clar17y/PocketRealm-Rattle/tree/fdff33e35f63b6a7d34e66f43423a48b69002af4) for the source check. Omit `--verify-sources` to read the evidence from a later revision. The last two commands require the pinned Linux [setup](../../README.md#reproduce-from-source), including the original game and Node 24.24.0 for comparison.

```sh
python3 -B realm/wilds/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/wilds/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```

New timings go to `ordered/realm/wilds`. The public results keep the [direct fight grid](results/wild_fights.json), [campaign cases](results/hunt_compare.json) and [restart checks](results/hunt_restart.json) separate.
