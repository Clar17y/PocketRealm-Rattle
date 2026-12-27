# Clearing a wilderness site

[Build and launch](../README.md#build-and-launch) · [The map](../atlas/README.md) · [Rules](CONTRACT.md) · [Battle results](results/REPORT.md)

Start at [Forest Edge](../rooms/README.md). Once you discover a path to Deep Forest, travel there and choose **Explore**. When you find a site, open **Sites** in the same zone. Other regions work the same way.

1. **Check your opponents.** A site has one to four rooms, each with up to five occupants. The next room shows fight order, starting HP and your first target. A mini-boss may appear in a large site. Check your own health and [equipment](../outfit/README.md) before you commit.
2. **Pay for one room.** Each living enemy costs 50 turns when the fight starts. Three enemies cost 150 turns even if you lose. Every four hours after discovery one living enemy leaves in discovery order. The game skips empty rooms. The next room and price can therefore change while the page is open.
3. **Read the room log.** Expand a round to see your health, stamina and mana and each opponent's remaining HP. A win earns XP. On a defeat you keep the kills, lose the XP for that attempt and risk gold or a knockout. Survivors return at full HP. Recover at home if necessary, then travel back for another attempt.
4. **Open the chest by clearing the last room.** Its contents depend on the family, site size, automatic clears, elite and mini-boss kills and recipes you already know. Look in [Inventory](../pack/README.md) for materials, gear and learned recipes. Claim overflow within ten minutes. You can make one selection, and unclaimed items are lost.

If the last enemy leaves on its own there is no chest. **Abandon site** removes an unwanted site permanently after confirmation. Opening a saved room log never starts a new fight.

## Saves and limits

Keep a backup before upgrading. Earlier campaigns open without a conversion step. The first accepted room fight outside Forest Edge adds a `PR10` record around the existing world save. It retains the last wider-zone room, learned recipes and progress for changed sites. Older executables cannot read that format. The most recent Forest Edge or wider-zone room appears in the log, even if both happened at the same timestamp.

You fight alone, with [a sword, bow or staff](../styles/README.md) or with [your own combat template](../tactics/README.md), automatically or [round by round](../siteplay/README.md). Guilds enter rooms together on an [expedition](../raids/README.md). The campaign file is limited to 64 KiB.

## Reproduce

Python 3.11 or later can check the saved comparisons and recompute the timing table offline. Use `--verify-sources` at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/4923b23fa87e7d30c822137efdfb3bf226651150) to check the source files as well. Omit that flag on a later checkout.

```sh
python3 -B realm/vault/results/check.py
python3 -B -m unittest discover -s realm/vault/results
```

For new results, follow the [Linux setup](../../README.md#reproduce-from-source) with the pinned game and Rattle compiler. The first command checks the catalog, proofs, fault controls, comparisons and saved games. The second records two local runs in `ordered/realm/vault`.

```sh
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/vault/results/check.py --timings ordered/realm/vault
```
