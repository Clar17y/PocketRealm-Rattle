# Fight with your own rotation

[Launch the game](../README.md#build-and-launch) · [Edit a template](../rotations/README.md) · [Talent trees](../talents/README.md) · [Results and measurements](results/REPORT.md) · [Frozen rules](CONTRACT.md)

Open **Hunt** in any wilderness. The active template tells your character what to do each round. Fighting costs 50 turns. A character with no saved template uses Light Attack and defends when exhausted.

## Try a spell and a weapon attack

1. Start a [new character](../arrival/README.md) or travel to Forest Edge. Open **Skills → Talents → Magic** and learn Fire Bolt if you have the points.
2. Open **Hunt → Preview templates**. Create a template called **Ember & Steel** with Fire Bolt as its first action. Add Heavy Attack as the second step. Make the template active if you already had one.
3. Return to **Hunt**. Check your health and available potions. Choose **Fight Field Mouse**. The first round uses Fire Bolt if it is available and affordable. If both sides survive, the next round tries Heavy Attack. The rotation wraps to the start.
4. Expand the rounds in **Last encounter**. Check which actions actually fired, the changes in resources and which skills earned XP. The outcome depends on the character, prefix and rolls. [One example earned two skills and no character XP](results/REPORT.md).

## Reading a result

Expand a round to follow both fighters in initiative order. Each line shows health against the original maximum and your remaining stamina and mana. Read the d20 alongside the chance and sample. A natural 1 misses and a natural 20 hits without another sample. Counter and Ward can prevent the roll entirely. The damage line shows the raw strike, any critical multiplier, the defence used and the final damage. The displayed reduction rounds separately, and Defend can reduce damage further.

A drink shows the amount restored after the cost and cap. A new effect shows its target, strength and starting duration. Each ongoing damage or healing tick has its own line. If your opponent defeats you before you can act, the final balance can include a cost that was still unpaid on the defeat line.

The preview uses your current resources for every slot. A fight checks conditions again against the live effects and fractional pools each round. A locked or unaffordable action can become Defend. When a selected potion is unavailable the character can instead use the affordable alternative on the step. Only carried supplies count. The [expanded workshop](../artisan/README.md) offers fourteen potion recipes across the map. A missing item is never supplied by the action.

A weapon still influences weapon attacks. A spell can earn Magic XP in the same fight as a sword swing earns Melee XP. A victory divides its combat XP among the contributors. Each skill applies its own efficiency window and character XP rounding. A defeat or draw pays no XP.

The saved encounter keeps the rotation, talent choices, equipment, supplies and rewards from the fight. Editing or retiring the template, resetting talents or changing equipment affects later choices. It leaves the earlier result readable. Your active rotation also applies to [exploration and travel ambushes](../ambushes/README.md). [Site rooms](../siteplay/README.md) use it as well. [Training](../rematches/README.md) against a creature you have beaten uses it too. The practice fighter has choices of its own.

## Storage and reproduction

Stop the game and back up the entire save directory before upgrading. A direct fight with a saved template uses a `PR17` history record. Earlier files remain readable. Older programs cannot open files with this prefix. A file is limited to 64 KiB. Keep this single-player server on loopback.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/e0cf7b444765c3931f86a12e1e099b2643939693), run these commands from the repository root with Python 3.11 or later. Omit `--verify-sources` on a later checkout, including the [release cleanup](results/REPORT.md#release-check). A very large template can leave too little room for a copy in a battle report. Shorten it or delete other inactive templates if a hunt reaches the file limit.

```sh
python3 -B realm/tactics/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/tactics/results
```

For fresh comparisons with the [pinned source and compiler](../../README.md#reproduce-from-source), run on Linux.

```sh
node realm/checks/tactics_data.mjs
node realm/checks/tactics_replay.mjs --reference-only
node realm/checks/shares_replay.mjs --reference-only
python3 -B realm/checks/tactics_restart.py --reference-only --game game
bash scripts/verify-realm.sh
node realm/checks/fightlog_replay.mjs bazel-bin/realm/tactics/probe/probe bazel-bin/realm/pvp/probe/probe
bash scripts/benchmark-realm.sh
python3 -B realm/tactics/results/check.py --timings ordered/realm/tactics
```
