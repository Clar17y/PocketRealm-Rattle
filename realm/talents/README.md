# Learn a talent

[Build and launch](../README.md#build-and-launch) · [Rules](CONTRACT.md) · [Results](results/REPORT.md) · [Start another adventurer](../arrival/README.md)

Open **Skills → Talents**. The number at the top is available across all four trees. Learning a talent is permanent until you reset the whole set. Check what it unlocks and how much it costs before you choose **Learn**.

## What your first five points buy

Each character starts with five talent points. These are separate from the five [attribute points](../attributes/README.md). You can learn any one of fifteen first-tier talents, including actions from a different weapon style. You need no equipment to learn a talent.

| Tree | Action choices at the start | Passive choices at the start |
|---|---|---|
| Melee | Power Strike, Rending Slash | Iron Skin, Endurance Training |
| Ranged | Aimed Shot, Barbed Arrow | Quick Draw, Keen Eye |
| Magic | Fire Bolt, Enfeeble, Minor Heal | Arcane Focus |
| Survival | None | Improved Defend, First Aid, Toughness |

A learned action becomes available in the [combat template editor](../rotations/README.md). Use it in a [direct hunt](../tactics/README.md) by adding it to the active template. Passive choices count toward prerequisites. Their advertised stat bonuses are inactive. See the [comparison with the original game](results/REPORT.md).

## Opening the next tier

Each skill level gained adds one point to your shared balance. Gathering can pay for a combat talent. Raising a character level earns a separate attribute point. Each tree has five tiers costing 5, 10, 20, 35 and 50 points per talent. The three combat trees require the matching skill at levels 15, 35, 60 and 85 after the first tier. Survival has no skill-level requirement.

Follow the links on a locked talent to find its prerequisites. When two are listed you need both. For example, learning **Fortify** requires **Taunt** and **Resourceful**. You also need 20 unspent points.

## Changing your choices

**Reset all talents** clears every tree. Confirming costs **50,000 turns** and returns every point you invested. From a full free bank this leaves 14,800 turns. Your skills, attributes and inventory stay intact. A reset is unavailable if the character has no investments or cannot pay.

[The guide](../tutorial/README.md) lets you learn a talent, save a combat template and go on with your first steps. You can skip the guide and play normally. Both new and existing characters can use the talent screens. Each file stores its own choices in a `PR15` record. Back up the save directory before upgrading. Older executables cannot open that record.

## Reproduce

Use Python 3.11 or later. At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/35ee7ad1824c2a2064a66d023c920962d63f886b), include the source check below. On later revisions omit `--verify-sources` to read the saved results.

```sh
python3 -B realm/talents/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/talents/results
```

Use the [pinned Linux setup](../../README.md#reproduce-from-source) for a new build. From the repository root run the following commands.

```sh
node realm/checks/talents.mjs
node realm/checks/lessons_replay.mjs --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/talents/results/check.py --timings ordered/realm/talents
```
