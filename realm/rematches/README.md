# Try your build for free

[Launch the game](../README.md#build-and-launch) · [Build a template](../rotations/README.md) · [Rules](../siteplay/CONTRACT.md#training-against-known-creatures-added-25-december-2026) · [Test results](results/REPORT.md)

Open **Training grounds** in a town. The page lists creatures you’ve beaten in hunts and ambushes, by zone, with the variants you have met. Choose one and press **Train**.

You start with your current health, stamina, mana, equipment and talents. Your active template sets the moves. A fight still going after 100 rounds ends in a draw. Without a template you use Light Attack. The creature starts with full health. Afterwards you can read every round, until your next training fight.

Training costs no turns and earns nothing. Your health, potions and equipment stay as they are. Wait a minute between two fights.

- Rest first if you want to see your build at full strength. Without any health you cannot train.
- Potions stay in your bag. A template step that asks for one plays its other action or Defend.
- Finish an open site fight or expedition before training.
- Guild bonuses stay outside training, and [world events](../worldevents/README.md) do not change the creature.

The practice fighter with three opponents is still there, further down on the same page. Both kinds of training share the same minute and **Battle log** shows the more recent fight. In a group each character has its own cooldown and report, including a character in an active season. After a season merges, you can also train against the creatures your seasonal character beat.

## Saves

Older characters open unchanged. After your first training fight against a creature, older versions of the game can't open that character. Back up the directory first. A save keeps only the last of these fights, in a record that begins with `PR55`.

## Reproduce the study

Follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/training_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/rematches/results
bash scripts/verify-realm.sh
```

The comparison plays every creature in every variant through the original training service and through the rules of this game, with the same random words, and compares every round. `training_restart.py` plays a new character over HTTP, restarts the game after every fight, repeats old forms and stops the process during a save. It also plays two members together, one in an active season.
