# Read the Bestiary

[Hunt](../wilds/README.md) · [World bosses](../encounters/README.md) · [Trade with Vex](../vex/README.md) · [Achievements](../badges/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Open **Hunt → Bestiary** to see all 107 creatures of the nine wild zones. The Monsters tab counts wins in hunts and ambushes. Site fights do not count. Each creature with a recorded win shows its picture, its name and the number of victories. Select it to open its page.

Every other creature shows **???**, or **Locked** with the name of its tier. The tiers of a zone open when you have explored 25, 50 and 75 percent of it. They are called Outskirts, Interior, Depths and Apex.

## What victories reveal

| Victories over a creature | Its page shows |
|---|---|
| 1 | Appearance, health, zone, tier and the variants you have met |
| 3 | Everything it drops, with quantity and chance |
| 5 | Accuracy |
| 10 | Defence and behaviour |
| 25 | Lore |

Turn off **Bestiary Lore** in Settings to keep just the appearance in the description.

**Zone level** is the same for every creature of a zone. The level a creature fights at is on the Hunt page.

The pages of Alpha Wolf and Ancient Spirit also show their moves as world bosses. Survive rounds against the boss to reveal them. A single campaign never meets world bosses, so there these moves stay hidden.

## World bosses and variants

**World Bosses** counts victories over each boss separately from victories over the ordinary creature of the same name. One win reveals health per participant, three reveal accuracy and defence, and five reveal the whole rotation. You can see both bosses' names before you win.

**Prefixes** explains the ten variants, from Weak to Spectral. It adds up your victories over a variant among all creatures.

| Victories over a variant | Its card shows |
|---|---|
| 1 | Name and description |
| 3 | What it changes, for example `HP 1.3x` |
| 10 | Its spell, if it has one |

A creature whose ten variants you have all met is **Mastered**. Meeting is enough for that, so a lost hunt counts too.

## Good to know

- Victories count from hunts and from ambushes while you explore or travel. Rooms of a site do not count, as in the original.
- The heading counts up to 139 creatures. 32 of them live only on guild expeditions and cannot be revealed here. In the original they stay hidden too.
- A variant that beats you in an ambush does not count as met in the original. This game counts it, unless you track [achievements](../badges/README.md).
- LOOT is shown because the original shows it. It would change the rarity of dropped equipment, but no creature drops any.

## Saves and reproduction

The Bestiary reads the victories that your save already holds, also those from before this version. It adds no record. A season character keeps a separate book. When that character comes home, the permanent book includes the returned victories and variants.

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/bestiary_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/bestiary/results
bash scripts/verify-realm.sh
```

To read only the Bestiary over loopback HTTP, use the directory printed by the [build script](../../scripts/build-realm.sh) for `GAME`.

```sh
python3 -B realm/checks/bestiary_restart.py "$GAME/pocketrealm" "$GAME/assets"
```
