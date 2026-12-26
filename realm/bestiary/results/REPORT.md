# A Bestiary that shows only what was earned

This is a draft. It describes a local build that has not been released or measured.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Rules](../src/lib.rt) · [Order and texts](../src/guide.rt) · [Pages](../../app/src/bestiary_page.rt) · [Shared knowledge](../../app/src/known.rt)

## One place for what a character knows

Every save already holds the victories for each creature and variant. Until now the achievements, the rankings and the quests each added them up for themselves. They now ask the same [function](../../app/src/known.rt) as the Bestiary, so a later source of knowledge, such as the Bestiary Tome, has one place to go. No save format changes, and there is no new record.

The function returns three things: the victories over the creature, those over each variant, and the variants met. The original keeps the first two apart, and a tome can make them disagree.

The third needs care. The original notes a variant when a hunt meets it, but not when an ambush is lost. The local saves mark both. Only characters with tracked achievements keep the exact marks, so the Bestiary reads those where they exist. "Mastered" on a creature's page and the achievement for it therefore always agree.

## The server keeps the secret

The original sends the name and all values of an unbeaten creature as soon as its tier is open, and the browser hides them. Here the server sends "???". The page of an unbeaten creature answers exactly like an address that does not exist.

## Compared with the original

The [comparison](../../checks/bestiary_replay.mjs) runs the pinned route on the pinned creatures, items and drops. Victories, marks, explored turns and survived rounds are supplied. Its answer goes through the pinned mapping into the pinned screen, whose elements a small reader turns into plain function calls. The lines of that screen are the expected values. Only the database, the session, frames and icons are replaced.

The comparison and campaign totals are open until both records are available.

The exact clauses cover the state of a tile, the seven limits of a creature's page, the four of a variant, the level of a zone, the frame of a drop, both sums of victories, the number of beaten creatures and the number of variants met. Each sum has a bound for every possible input count. The application combines the permanent and seasonal counts in 64 bits. Tests cover that addition.

Not proved but compared with the original: the order of the list, names, descriptions and factors of the variants, and their spells. Tests cover the shared function and the pages.

The deliberate fault results are open. Release timings and binary sizes are also open.

## Read over HTTP

The [campaign](../../checks/bestiary_restart.py) compares each served page line by line with the same screen, including the pictures, the frames and the warning on a boss's strongest move.

- **A new game** knows nothing. All 107 creature pages are unknown addresses.
- **A veteran alone** beats the same creature until all its limits are passed, with a comparison after every fight, then restarts and begins to track achievements.
- **A beginner alone** loses hunts and an ambush to variants, with and without tracked achievements.
- **A group of eight** knows very different things in all nine zones. Its counts lie on both sides of every limit and reach the largest number a save can hold. One member hunts, and only that file changes.
- **One member** has defeated a Shaman Alpha Wolf ten times. A fresh seasonal character sees an empty book. Switching back restores the permanent character's entry and spell.
- **Two members** hunt at once. A repeated order and two stale orders after a forced stop must fail. A second hunt changes only its own book.

The driver checks that reads preserve the save files. The Bestiary has no write of its own, so the forced stop falls between hunts.

## Surprises in the original, kept

- The heading counts 139 creatures. 32 of them live only on guild expeditions. No screen offers a hunt for one, so nobody can complete the list.
- The level on a creature's page is five times the difficulty of its zone. None of the 107 creatures fights at that level.
- LOOT is one of the factors of each variant. It changes the rarity of dropped equipment, but no creature drops any.
- "Encounter this prefix to learn about it." is not enough. The card opens after a victory.
- Victories in the rooms of a site do not count.

## Different here, on purpose

- A creature has a page of its own instead of a window above the list. The Hunt page links to it.
- The zones follow the world map. The original sorts them by identifiers that each installation draws anew.
- One sentence replaces the tiles of the 32 expedition creatures. The tab for expeditions is left out, because the original stores those victories under one identifier and looks for them under another.
- Drops show their quantity and tier. Below three victories the page says how many are needed, where the original shows nothing.
- Pages show the present numbers. A browser of the original can keep an answer for five minutes.

## Limits

The [shared descriptions](../../wiki/CONTRACT.md) supply the three parts of each entry. The campaign checks the full descriptions and the short setting. The Bestiary Tome, training against known creatures and journeys for a creature family are separate increments.

The comparison does not run the original's database or a browser. A save from before this version can mark a variant after a lost ambush, and without tracked achievements nobody can tell that apart from a lost hunt. The deliberate faults change one rule at a time and do not cover mistakes in several places at once.
