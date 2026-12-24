# Spend quest tokens

[Launch the game](../README.md#build-and-launch) · [Earn tokens](../quests/README.md) · [Choose talents](../talents/README.md) · [Visit the Forge](../forge/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Open **Quest board**, collect completed objectives and follow the link to the **Token shop**. Each character has a separate balance. The board and shop show what you can still spend. Check the effect and then confirm a purchase. A scroll takes effect immediately.

| Scroll | Cost | Weekly limit | Effect |
|---|---:|---:|---|
| Talent Reset | 40 | 1 | Return spent talent points without paying turns. |
| Forge Luck | 35 | 2 | Double the adjusted success chance for three upgrades, up to 100%. |
| Forge Protection | 75 | 2 | Save the target on the next failed upgrade. |

**A reset with an empty talent book still costs 40 tokens and returns zero points.** A reset clears all four trees. You keep your training, attributes and templates. Actions that require a talent stop working until you learn it again. You can also pay the normal turn price on the Talents page.

## Using both Forge scrolls

You can keep Luck and Protection active together. Finish the charges on a scroll before buying another copy of the same type. Weekly purchase limits reset on Monday at 00:00 UTC. Your tokens and unused charges carry over.

| Outcome | Sacrifice | Target | Luck charge | Protection charge |
|---|---|---|---|---|
| Upgrade succeeds | Lost | Improved | Used if active | Kept |
| Upgrade fails with Protection | Lost | Unchanged | Used if active | Used |
| Upgrade fails without Protection | Lost | Lost | Used if active | — |
| Reroll | Lost | Bonuses replaced | Kept | Kept |
| Refusal | Kept | Unchanged | Kept | Kept |

If Protection saves a numbered target, the receipt takes you back to that exact copy in the Forge. A counted world drop stays in its original stack.

A discounted upgrade that costs zero turns still uses the sacrifice and applicable charges. Check the quote before you confirm. With [achievement tracking](../badges/README.md), the shop also sells Questmaster for 500 tokens and Token Hoarder for 1,000 tokens. Each title can be bought once. Open Achievements to equip it. Five of the original eighteen products are available here.

## Saves and reproduction

A first purchase adds a `PR23` record alongside the board's `PR22` record. Stop the game and copy the entire save directory before switching versions. An older executable cannot read the new record.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/505d3c2cbe72c064ef517154c2070b0fcd51cea7), check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/tokens/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/tokens/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/token_replay.mjs --reference-only
python3 -B realm/checks/token_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/tokens/results/check.py --timings ordered/realm/tokens
```

To repeat the protected-item navigation check on this release, use the directory printed by the [build script](../../scripts/build-realm.sh) for `GAME`.

```sh
python3 -B realm/tokens/results/protected.py "$GAME/pocketrealm" "$GAME/assets"
```
