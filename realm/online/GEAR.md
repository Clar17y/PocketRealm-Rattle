# What gear gives with its rarity

The values of an item are a row of the shared database, so all servers have the same ones. The bonuses that come on top with
its rarity are rolled by the programs, and this page says how. It is a contract for every server of a world, like the one for the
[shared numbers](NUMBERS.md). "Server" and "the original" mean the same as in [One world, several servers](SHARED.md).

The original at `49b2bb4e` has other rules. Monsters and the forge can put a stat on a piece that it has no use for, and nearly
every bonus is a share of what the piece has of this stat, so most of them are 1. A later version of the original changed that,
and this server follows it.

## The bonuses

Uncommon gear has one bonus, rare two, epic three and legendary four. It does not matter whether the piece comes from a monster,
a hidden cache, the workshop, the forge or an administrator.

| Slot | What it can get, in the order of the draw |
| --- | --- |
| Main hand, gloves | Power, critical chance, critical damage, accuracy |
| Off-hand | Armour, magic defence, health, accuracy |
| Head, chest, legs, boots | Armour, magic defence, health, dodge |
| Belt | Armour, magic defence, health, space in the backpack |
| Neck, ring, charm | Luck, critical chance, critical damage, health, accuracy |
| Backpack | Space in the backpack, Luck |

| Bonus | Size |
| --- | --- |
| Power, armour, magic defence, health | `required_level` × 0.06, 0.2, 0.28, 0.15 |
| Accuracy, dodge, Luck, space | `required_level` × 0.1, 0.05, 0.07, 0.07 |
| Power of a main hand | 5 to 10 percent of its own |
| Space of a backpack | 10 to 30 percent of its own |
| Critical chance | 0.02 to 0.04 |
| Critical damage | 0.15 to 0.25 |

1. Each bonus takes two draws, first the kind and then the size. Only the kinds that are left take part, each with the same chance.
2. No stat comes twice while the slot still offers another one. The bonuses that the piece already has count for this, its own values do not. After that two sizes add up.
3. Power means `attack`, `rangedPower` and `magicPower`: those of them that the row of the piece has. If it has none, heavy gear gets `attack`, medium gear `rangedPower` and light gear `magicPower`. Anything else gets all three, each with the same size from the same draw.
4. A size that follows the level is multiplied with 0.7 to 1.3. It is rounded to a whole number, a half upwards, and it is at least 1. The two sizes of a critical hit are rounded to hundredths.
5. A piece without one of these slots gets nothing and takes no draw.
6. Speed, Spirit and Perception come only from the points of a character. No item, set or bonus gives them.
7. An item keeps the bonuses it has. They only change at the forge.

Two or three pieces of a [jewellery set](NUMBERS.md#jewellery-sets) give something on top. That doesn't depend on their rarity.

## The forge and the workshop

- A successful upgrade adds one bonus. The answer and the log name it in `addedBonusStats`, an object like `bonusStats`, because power can be three stats at once. The original has `addedBonusStat` and `addedBonusValue` in its place. A reroll replaces all bonuses.
- One draw decides the rarity of a crafted piece, and the bonuses come after it. The original takes two more draws for a better piece than a common one and throws the result away.

## What two lists show

- The power of an opponent in the Arena counts only the strongest of the three powers that the gear adds up to, because an attack uses one of them. The original counts all three, so jewellery for every fighting style would look three times as strong.
- Vex tells what the two shields of the exchange give. This server reads it from their rows. The original has it as a text in its program.

## How it is checked

- The [tests of the rule](shared/bag/src/bonus.rt) try every slot, every size at both ends of its range, power with and without a weight class, and a piece that has everything.
- The later original recorded [every way to a piece of gear with bonuses](../../online/reference/later/README.md#what-the-bonuses-of-gear-show). The Rattle server plays this
  game again without a difference.
- The original's recordings have other bonuses. Every such step is listed one by one among the [known differences](../../online/server/differences.json).
  The later original has played these games with the same dice too. In the 23 steps that can be compared it rolled the same bonuses.
- [repairs.py](trial/repairs.py) works out from the dice of long trips what the caches hold, with the bonuses of each piece. The workshop has the same check in [world.py](trial/world.py).
