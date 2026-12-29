# Trade boss trophies with Vex

[Fight world bosses](../encounters/README.md) · [Manage equipment](../outfit/README.md) · [Visit the Forge](../forge/README.md) · [Rankings](../standings/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

A defeated world boss leaves trophies with everyone who fought it. The Alpha Wolf leaves two to four **Alpha Wolf Fangs**, the Ancient Spirit two to four **Spirit Essences**. **Vex's Camp** is on the page of your current place, in town and in the wilderness, and below the latest boss under **Bosses**. He trades everywhere, even while you recover, and a trade costs no turns.

| Offer | Price | What you get |
|---|---|---|
| Wayfarer Aegis | 750 gold, 4 fangs | A shield for level 8 with accuracy +10, armor +4 and health +8. |
| Spiritbound Aegis | 2,500 gold, 6 essences | Your Wayfarer Aegis becomes a shield with accuracy +14, armor +5, magic defense +8 and health +12. |
| Vex Temper | 1,000 gold, 2 fangs | A fifth more maximum durability and a full repair for a piece of tier 1 to 3. |
| Vex Temper | 3,000 gold, 2 essences | The same for a piece of tier 4 or 5. |
| Fangstone | 1,500 gold, 3 fangs | Attack +2, accuracy +2, armor +1 and health +3 for a Wolfsbane Blade or an Alpha Pelt Chest. |
| Spiritstone | 3,500 gold, 3 essences | Magic power +3, accuracy +2, magic defense +2 and health +4 for a Spirit Staff or Ethereal Robes. |

World bosses appear only in private groups. Even in a solo game, you can get trophies by [salvaging site gear](../salvage/README.md). Check the preview before you give up a piece.

Trophies in your storage count too. The piece Vex works on must be in your backpack or on your body. If you put it on straight from your storage, withdraw it first. The two boss weapons and the two boss armors are crafts that a boss can teach you.

## Before you trade

- **Each piece can be tempered once and can hold one boss stone.** Both stay with the piece until you lose it.
- **A reroll at the Forge removes the bonuses of a stone, and the piece cannot get another one.** An upgrade keeps them. The Forge warns you before the reroll.
- An upgraded Aegis stays on your arm even below level 16. Once you take it off, you need that level to put it on again.
- Upgrading the Aegis removes bonuses that the Forge gave it. An earlier tempering still counts as its one tempering, so temper the Spiritbound Aegis instead of the Wayfarer Aegis.
- Tempering also repairs the piece in full, whether you wear it or carry it. Later repairs can lower the new maximum again, as for every other piece.
- Neither shield can be sold. You can stow it, throw it away or use it at the Forge.
- A Wayfarer Aegis needs a free backpack slot.

## What you know about the bosses

Open **Hunt → Bestiary → World Bosses**. One victory shows a boss's health for each participant, three show its accuracy and defence, and five show what it does each round.

**Boss Damage** in the [Rankings](../standings/README.md) adds up all damage you ever dealt to world bosses, also in lost fights. You appear there as soon as you pay for a place in a fight.

## Saves and reproduction

The first trade adds a `PR30` record to that character. Characters who never trade keep their files unchanged. The record keeps an entry for every Wayfarer Aegis you ever bought, also after you lose it. A save holds at most 65,536 bytes, so after roughly a thousand shields it is full, and the game refuses further changes before it writes anything. If the game stops during a trade, you have paid and own the goods, or nothing has happened. Stop the game and copy the entire save directory before switching versions. An older executable cannot read the new record.

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/vex_replay.mjs --reference-only
node realm/checks/vex_outfit.mjs --reference-only
node realm/checks/vex_forge.mjs --reference-only
python3 -B -m unittest discover -s realm/vex/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/vex/results/check.py --timings ordered/realm/vex
```

To play only the trades over loopback HTTP, use the directory printed by the [build script](../../scripts/build-realm.sh) for `GAME`.

```sh
python3 -B realm/checks/vex_restart.py "$GAME/pocketrealm" "$GAME/assets"
```
