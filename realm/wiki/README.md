# Look up the rules

[Contract](CONTRACT.md) · [What we found in the original](results/REPORT.md) · [Play alone](../arrival/README.md) · [Start a private party](../friends/README.md)

The game explains its own rules. Its wiki has 34 pages about combat, bosses, the Arena, progression, resources, items, crafting and exploration. Reading costs no turns and changes nothing.

1. Choose **Wiki** at the bottom of any page. You can also open **Game Wiki** next to your characters, or before you sign in or create an account.
2. Choose a page. On a small screen the list of all pages is folded up under **All pages**.
3. **Back to the game** at the top leads to your characters. In a private party it leads to your own character.

## What the pages tell you

The numbers are the ones that this game uses. The wiki computes them from the same rules as the game, so you can check a fight, a price or a chance with them. Every formula stands in a box of its own, and the text around it says what each part means.

Some pages describe a part of the game that you cannot play yet. They say so and explain the rule of the original game. At the moment these are salvaging, choosing what to look for while exploring, encounter sites fought by hand, guild expeditions and the Arena.

The wiki of the original game is wrong in several places. If you know it, look at the [list of differences](results/REPORT.md#what-the-original-wiki-gets-wrong).

A page never shows anything about you or your party. The same address gives the same page to everybody, with or without a character.

## Reproduce the comparison

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/wiki_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/wiki/results
bash scripts/verify-realm.sh
```
