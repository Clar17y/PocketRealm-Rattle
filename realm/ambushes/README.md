# Take a combat template on the road

[Launch the game](../README.md#build-and-launch) · [Build a template](../rotations/README.md) · [Journey rules](CONTRACT.md) · [Test results](results/REPORT.md)

Your active combat template now works on solo exploration and paid wilderness travel. The same template also works in a [direct hunt](../tactics/README.md). Each ambush starts at step one. The second opponent gets a fresh fight, but you keep your remaining health, stamina, mana and potions.

## Try a journey

1. Choose **Hunt → Preview templates**. Save a template and check which one is active. An opening Light Attack followed by a Normal Attack is enough to try the log.
2. Check **Inventory**. Put any potions you want available in your backpack before leaving. The game checks what you carried at departure. It cannot draw from the stash or use a new drop in a later fight on this trip.
3. From Forest Edge choose **Explore**, tier one, and offer 100 turns. You might meet several enemies, one or none. A defeat or draw can cut the journey short. Check how many turns you actually spent.
4. Open the journey report. Look for an **Ambush**, then expand the rounds to see action choices, costs and remaining resources. Compare the XP on individual fights with the total. An action that consumed the last eligible potion in one fight may fall back to Defend in the next.
5. Once you [discover another region](../atlas/README.md), compare the Travel log. Travelling back along the previous route is free and safe. Paid departures from town are also safe. A paid departure from the wilderness can include ambushes.

You can change your template after a trip. Earlier results keep the choices and skill points from departure. A weapon can finish broken without changing the battle that broke it. A character with no saved rotation continues to fight automatically. [Site rooms](../siteplay/README.md) use the active template too. The training screen still has its own combat choices.

## Saves and reproduction

Stop the game before backing up its campaign directory. A journey with an active template adds `PR20` history. Older saves still open. An earlier executable cannot read the new record. The 64 KiB limit includes the saved combat choices and report data. Reduce a very large template if an order would cross that limit.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/4ccd325d21dd8ce7e947490b1168c899cad03b77), check the stored results using Python 3.11 or later. Omit `--verify-sources` on later versions.

```sh
python3 -B realm/ambushes/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/ambushes/results
```

For a new run, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/patrol_replay.mjs --reference-only
python3 -B realm/checks/patrol_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/ambushes/results/check.py --timings ordered/realm/ambushes
```
