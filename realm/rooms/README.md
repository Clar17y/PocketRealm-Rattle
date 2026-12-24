# Clearing an encounter site at Forest Edge

[Build and launch](../README.md#build-and-launch) · [First room and chest](results/REPORT.md) · [Behavioral contract](CONTRACT.md) · [Combat order](ORDER.md)

See [sites across the map](../vault/README.md) for the later regions, including larger encounters with mini-bosses.

1. [Named characters](../arrival/README.md) can open **Sites** immediately for a one-mouse encounter. With the original adventurer, travel to Forest Edge, [explore](../trail/README.md) and open **Sites**. A small site has one room. A medium site has two.
2. Check your HP and the price on the button. Auto-fight resolves one room. Every living opponent at entry costs 50 turns, even on defeat. The ordinary creatures act in slot order before the elites in the raid roster. One living opponent leaves every four hours, starting at discovery.
3. Open the room log to inspect the player and enemy HP after each round. A successful room earns [combat skill](../styles/README.md) and character XP. A failed attempt keeps the kills without granting XP. The survivors return at full health on a retry.
4. Clear the final room to open the site chest. It can contain family materials, potions, an advanced recipe or a piece of gear. Check [Storage](../pack/README.md) for items that did not fit. [Wear or repair your equipment](../kit/README.md). Learned recipes unlock [equipment orders](../smith/README.md) when you have the ingredients and training.

The game offers automatic battles for a single adventurer. Manual round controls and shared activities are separate work. Once the final opponent has decayed the site cannot pay a chest. Use **Abandon site** to discard an unwanted listing without spending turns. This removes it permanently. There is a separate confirmation button.

## Save history

The first accepted Forest Edge site battle or abandonment writes PR6. Older saves still work. If a final poison tick takes your last HP on a winning round, the win stands. Rest, drink a health potion or wait for passive regeneration before your next fight. The server only writes progress for changed sites, so abandoning a site frees space even near the 64 KiB limit. Earlier discovery entries remain visible in the last journey. The latest room battle remains readable after later activity, including removal of its site.

## Reproduce

Use Python 3.11 or later for the first two commands. Compare source hashes from [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/087bcb6ebc3431791bb653d4b6bf42d6038f1690) or omit `--verify-sources` to inspect the evidence on later revisions. Full verification and timing use the [Linux setup and pinned original game](../../README.md#reproduce-from-source).

```sh
python3 -B realm/rooms/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/rooms/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```

New measurements go under `ordered/realm/rooms`. See the original [battle](results/room_replay.json) and [chest](results/coffer_replay.json) grids, [application outcomes](results/site_compare.json) and [restart checks](results/site_restart.json).
