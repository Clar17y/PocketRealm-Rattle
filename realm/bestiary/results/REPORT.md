# A Bestiary that shows only what was earned

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Rules](../src/lib.rt) · [Order and texts](../src/guide.rt) · [Pages](../../app/src/bestiary_page.rt) · [Shared knowledge](../../app/src/known.rt)

## One place for what a character knows

Every save already holds the victories for each creature and variant. Until now the achievements, the rankings and the quests each added them up for themselves. They now ask the same [function](../../app/src/known.rt) as the Bestiary, so a later source of knowledge has one place to go. The [Bestiary Tome](../../shop/README.md#travel-and-knowledge), the [training](../../rematches/README.md) against creatures you have beaten and the [journeys](../../journeys/README.md) for one family came later and use it too. No save format changes, and there is no new record.

The function returns victories over the creature, victories over each variant and a record of variants met. The original keeps the two counts apart, and a tome can make them disagree.

The original records a variant even on a lost hunt. A lost ambush leaves no mark. Local saves mark both. The Bestiary uses the achievement record where it exists, so the page and the achievement use the same rule for "Mastered". If tracking began late, an earlier lost hunt may be missing.

A returning seasonal character adds its victories and meetings to the permanent book. This can unlock assignments with variants without recording a local hunt. Tests open the quest board before and after a return and check that an invented local sighting still makes the save invalid.

## The server keeps the secret

The original sends the name and all values of an unbeaten creature as soon as its tier is open, and the browser hides them. Here the server sends "???". The page of an unbeaten creature answers exactly like an address that does not exist.

## Compared with the original

The [comparison](../../checks/bestiary_replay.mjs) runs the pinned route on the pinned creatures, items and drops. Victories, marks, explored turns and survived rounds are supplied. Its answer goes through the pinned mapping into the pinned screen, whose elements a small reader turns into plain function calls. The lines of that screen are the expected values. Only the database, the session, frames and icons are replaced.

| Recorded check | Coverage |
|---|---|
| [Questions](bestiary_replay.json) | 2,849 to the native rules, each with the answer of the pinned screen |
| Creatures | 2,703 questions about all 107, on both sides of every limit and of every tier |
| Boss moves | 128 revealed, with up to nine survived rounds |
| Lists | 40 sets of victories with the order of all tiles and both numbers of the heading |
| Variants | 90 cards at every limit, with victories over one creature and over all |
| [Served pages](bestiary_restart.json) | 1,039 checked, including 835 creature pages compared line by line |
| Tiles | 983 beaten, 2,814 unknown and 3,479 locked creatures |
| Pages that must not exist | 1,996 of unbeaten creatures, all answered like an unknown address |
| Real fights | 31 hunts won, 4 lost and 6 ambushes. The campaign checks the book after hunts and journeys. |
| Interrupted play | 2 members, 3 stale requests refused, 1 forced stop between hunts |
| Starts of the game | 25 |

The proved rules cover the state of a tile, seven fields on a creature's page, the three thresholds and countdown of a variant, the level of a zone, the frame of a drop, the number of beaten creatures and the number of variants met. The kernel also proves bounds on the sums of 11 form counts and 107 creature counts from a single source. The application combines permanent and seasonal counts and sums the resulting 64-bit counts for the variant cards. Tests cover those additions.

The [recorded comparison](bestiary_replay.json) checks the order of the list, names, descriptions and factors of the variants, and their spells. These rely on comparison and tests. The driver also rejects an altered answer and a truncated one.

The checker rejected all 20 [deliberate faults](../../checks/controls.py) for the expected clauses, 15 of them with a printed counterexample, and accepted a rewrite with the same meaning. The [report on the seasons](../../seasons/results/REPORT.md#measured-cost) describes the build, its size and the full check, which repeated the comparison and the played game of the table with the released program. The times of the pages are [below](#measured-cost).

## Read over HTTP

The [campaign](../../checks/bestiary_restart.py) compares the tiles, creature pages and variant cards with the same screen. It checks the pictures, drop frames and warnings on telegraphed moves. It also checks that the World Bosses tab carries the same discovery count. The [Vex campaign](../../checks/vex_restart.py) checks that tab's health, stats, countdowns and rotations against the original boss service.

- **A new game** knows nothing. All 107 creature pages are unknown addresses.
- **A veteran alone** beats the same creature until all its limits are passed, with a comparison after every fight, then restarts and begins to track achievements.
- **A beginner alone** loses hunts and an ambush to variants, with and without tracked achievements.
- **A group of eight** knows very different things in all nine zones. Its counts lie on both sides of every limit and reach the largest number a save can hold. One member hunts, and only that file changes.
- **One member** has defeated a Shaman Alpha Wolf ten times. A fresh seasonal character sees an empty book. Switching back restores the permanent character's entry and spell.
- **Two members** hunt at once. A repeated order and two stale orders after a forced stop must fail. A second hunt changes only its own book.

The driver checks that reads preserve the save files. The Bestiary has no write of its own, so the forced stop falls between hunts.

The [earlier character campaign](arrival_compare.json) visits the empty encounter page. Its link to Hunt now says “Go to Hunt” because the Bestiary has its own page. This record comes from the build that added the Bestiary. Only its HTTP replay digest differs from the [record before it](../../siteplay/results/arrival_compare.json). The initial saves, original answers and game results agree. Later areas changed these pages again, and the [record of the joined game](../../chat/results/arrival_compare.json) lies with the chat.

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
- Focused Mana Potion shares the Mana Potion picture because the roster has no separate sprite for it.
- Pages show the present numbers. A browser of the original can keep an answer for five minutes.

## Measured cost

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/bestiary_bench.py) · [Recompute the table](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| List of creatures, 2 members (ms) | 40 | 0.4365 | 0.5865 | 0.4408 | 0.5583 |
| List of creatures, 8 members (ms) | 160 | 0.4300 | 0.6347 | 0.4361 | 0.5501 |
| List of creatures, 32 members (ms) | 640 | 0.4381 | 0.5537 | 0.4366 | 0.5440 |
| One creature, 2 members (ms) | 40 | 0.3958 | 0.4963 | 0.4004 | 0.5071 |
| One creature, 8 members (ms) | 160 | 0.3826 | 0.5278 | 0.3824 | 0.5038 |
| One creature, 32 members (ms) | 640 | 0.3835 | 0.5403 | 0.3804 | 0.4938 |
| Variants, 2 members (ms) | 40 | 0.3806 | 0.4954 | 0.3951 | 0.4950 |
| Variants, 8 members (ms) | 160 | 0.3837 | 0.4728 | 0.3889 | 0.4771 |
| Variants, 32 members (ms) | 640 | 0.3919 | 0.5187 | 0.3899 | 0.4954 |

We took these times with the second of the two builds. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. Each member of a group of 2, 8 or 32 has beaten every creature in every form, so each page shows all it can. Each opens the list, one creature and the variants 20 times. These are local requests, one after another. They say nothing about a public server.

## Limits

The [shared descriptions](../../wiki/CONTRACT.md) supply the three parts of each entry. The campaign checks the full descriptions and the short setting.

The comparison uses in-memory rows in place of the original database. An agent opened the Bestiary of an earlier build in a real browser, 390 and 1,280 pixels wide, and found nothing cut off. That is not among the recorded checks. A save from before this version can mark a variant after a lost ambush, and without tracked achievements nobody can tell that apart from a lost hunt. The deliberate faults change one rule at a time and do not cover mistakes in several places at once.
