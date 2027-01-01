# A better balanced version

The Rattle server plays by the original's rules, and so do the rows that it starts with. In the original the best mages win
58 to 83% of their fights against the best heroes of all three styles, and monsters never drop gear. Raids open at level 10,
but even at level 15 five heroes with a plan win only 0 to 69% of their first ones.
The two files here change that with other values in the same tables. A server that reads the shared numbers needs no new
code for them and no restart.

- [balanced.sql](balanced.sql) puts the new values in place.
- [original.sql](original.sql) takes them back.

Nobody has to use them. Without them everything stays as faithful as before.

The newest version of PocketRealm has the same values since [its pull request 391](https://github.com/Clar17y/PocketRealm/pull/391). In a database
with its migrations everything is balanced already. `balanced.sql` refuses there, and `original.sql` brings back the faithful values.
PocketRealm went on from there. Since [its pull request 413](https://github.com/Clar17y/PocketRealm/pull/413) 92 pieces of gear have yet other
values, some at another level, and the [numbers for attributes](../../realm/online/NUMBERS.md#what-attributes-give) are not the original's either.
`original.sql` knows only the rows of this page. After it, 44 of these pieces, all new levels and those numbers keep PocketRealm's values.

## How to use it

1. Update every server of the database first. They must know the [shared numbers](../../realm/online/NUMBERS.md) with the points
   that gear asks for, the [bonuses of the raid sets](../../realm/online/NUMBERS.md#bonuses-of-a-raid-set) and the
   [items of the raid shop](../../realm/online/REPAIRS.md). The migrations of the later original bring both tables up to date.
   Without them use [numbers.sql](../../realm/online/numbers.sql) and [raid_shop.sql](../../realm/online/raid_shop.sql).
   In a world that is already open they come in [this order](../../realm/online/HOSTING.md#from-a-version-without-the-shared-numbers).
2. Make a backup.
3. `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f balanced.sql`. It takes about a second, and people can go on playing.
   All servers follow within ten seconds, with the two exceptions below.

Each file is one transaction, so it does everything or nothing. `balanced.sql` compares each row with the original's value.
If some are different or missing, it changes nothing and names up to ten of them.
So it never overwrites a value that somebody chose, and a second run is refused. `original.sql` writes the original's values
whatever the rows hold now. That discards chosen values too.

Both files first wait until nobody else is changing these rows, at most 30 seconds, and then hold back all other changes.
If somebody holds one of the rows without having changed it, for example with `SELECT ... FOR UPDATE`, the file waits for that row too,
at most 30 seconds for each such row. Should that person then change something in these tables, one of the two gets an error and can try again.

Both files find the rows by name, in the permanent world and in every season. A season that begins later copies the new values.
Only don't prepare a new season in the same moment, because it could copy the old values.

Gear has its values in these rows and not in each item, so what people own and wear changes too. Two things take longer:

- A TypeScript server remembers the sum of what somebody wears for up to ten minutes. The Rattle server reads it for each action.
- A raid keeps the monsters that it was launched with until its party is wiped, and a room that has begun keeps the gear of its first round.
  Only a monster that a boss calls during a fight has the values of that moment.

## What changes

| Part | Change | Original | Balanced |
| --- | --- | --- | --- |
| Arena | Gear asks for attributes, plate and leather stop some magic, bows hit harder, and the rarest staffs hit less | One style wins up to 83% | From level 12 on each style wins 36 to 63% |
| Loot | Each ordinary monster drops a piece of gear of its own level in 0.4% of the fights, with the usual chances for rare gear | 1.6 to 2.2 pieces a day, and none better than the own gear from level 30 | 3.0 to 3.7 pieces a day, and from level 10 a better one every three to five days |
| Late monsters | From level 20: 10% more health and 25% more damage, because heroes have better gear | A fight costs 9, 8 and 7% of the health in the twenties, thirties and forties | 11, 7 and 5% |
| Roads | An ambush in 3% of the turns instead of 4% | 22% of the walks to the Sunken Ruins arrive | 38% |
| Raids | They open at level 15 instead of 10, and three of them have weaker monsters | Five heroes of level 15 with a plan win 0 to 69% | They win 70 to 99% |
| Sets of the raid shop | Values that suit the style of each set | From level 30 on Vanguard wins 74 to 89% against the best heroes without a set, and Sharpshooter only 7 to 24% | Each wins 62 to 81% |

All values are in [make.py](make.py). It writes both files from the original's rows. [measure.py](measure.py) measured the Arena and the
raids with the later original's own rules, and [results](results) has what it found.

### Gear asks for attributes

Armour asks for 0.75 points for each level that it needs, a weapon for 0.5. Plate and melee weapons ask for strength, leather and
bows for dexterity, cloth and staffs for intelligence. So plate of level 30 needs 22 points of strength. A mage can still wear it,
but then has fewer points for magic and for health. Shields and jewellery ask for nothing.

The rule itself is in [the page of the shared numbers](../../realm/online/NUMBERS.md#gear-that-asks-for-an-attribute). It counts when somebody
puts a piece on. What people already wear stays on.

### Armour

These are the changes of a chest piece. As before, legs have 90% of its values, a helmet 80%, boots 60%, gloves and a belt 50%, but at least 1 of each.
Rare pieces have values of their own, and they gain the same share of the change.

| Tier (level) | Plate | Leather | Cloth |
| --- | --- | --- | --- |
| 2 (5) | +6 magic defence, +5 health | +1 magic defence | +4 magic defence, −1 dodge |
| 3 (12) | +6 magic defence, +3 health | +2 magic defence, +2 health, −1 dodge | +1 magic defence, −2 dodge |
| 4 (20) | +6 magic defence | +3 magic defence | +1 health, −1 dodge |
| 5 (30) | +8 magic defence | +2 armour, +3 magic defence, +3 health | +2 health |

### Weapons

| Weapon | Skill it needs | Original | Balanced |
| --- | --- | --- | --- |
| Willow Warbow | ranged 12 | 12 | 15 |
| Harpy Talon Bow | ranged 16 | 14 | 17 |
| Bogwood Longbow | ranged 20 | 19 | 27 |
| Wraith Bow | ranged 25 | 22 | 30 |
| Ancient Bow | ranged 30 | 27 | 35 |
| Spirit Staff | magic 16 | 24 | 20 |
| Crystal Staff | magic 20 | 26 | 28 |
| Witch's Sceptre | magic 25 | 32 | 30 |
| Lich Staff | magic 30 | 38 | 32 |

The Lich Staff had 38 magic power, and the best sword has only 30 attack. A hero who only fights can use that staff from level 17.

### Who wins in the Arena

The first number is for melee, then ranged, then magic. Each is the share of fights in percent that the best hero of a style wins against
the best heroes of all three styles. All of them wear the armour of their own style. In a fair game all three numbers are 50. The arrow leads from the original's values to the balanced ones.
Talents begin at level 16 of a skill.

| Level | Light Attack, ordinary gear | Talents, ordinary gear | Light Attack, also rare gear | Talents, also rare gear |
| ---: | --- | --- | --- | --- |
| 10 | 34/35/82 → 49/45/57 | 36/46/69 → 55/50/45 | 25/44/82 → 36/50/65 | 29/46/74 → 43/55/51 |
| 12 | 27/41/83 → 42/45/62 | 31/44/74 → 49/52/49 | 29/40/81 → 38/49/63 | 27/50/73 → 45/55/51 |
| 15 | 28/41/82 → 48/44/58 | 32/46/73 → 52/51/47 | 29/40/81 → 44/50/57 | 30/47/73 → 50/54/46 |
| 18 | 32/43/75 → 61/48/41 | 41/52/58 → 60/52/36 | 24/44/81 → 55/43/54 | 26/49/74 → 57/49/44 |
| 20 | 35/44/73 → 49/50/51 | 41/51/59 → 52/55/44 | 31/38/81 → 45/45/60 | 36/45/70 → 48/51/49 |
| 25 | 43/34/74 → 54/51/46 | 41/47/63 → 54/55/40 | 36/33/81 → 47/45/59 | 37/40/72 → 51/50/48 |
| 30 | 37/39/75 → 43/54/53 | 40/47/64 → 48/56/44 | 33/37/80 → 41/53/56 | 34/44/72 → 46/56/47 |
| 40 | 40/34/77 → 49/51/49 | 42/43/64 → 53/55/43 | 38/31/80 → 48/49/53 | 39/39/71 → 52/53/45 |
| 50 | 45/28/76 → 55/47/49 | 47/39/63 → 56/52/42 | 44/25/81 → 51/46/52 | 45/34/70 → 54/51/45 |
| 60 | 46/27/76 → 56/46/48 | 49/38/63 → 57/51/42 | 46/24/80 → 55/44/52 | 47/34/70 → 57/50/42 |

At level 10 they win 36 to 65%. Nobody wins more than 57% in the armour of another style. That limit belongs to mages: at level 60 they win
57% in plate with Light Attack, and 48 to 52% in cloth. In the original it was the melee fighters who gained most from other armour. In cloth
they won up to 60%.

### Raids

| Raid | Health and damage of its monsters | Five of level 15 | Five of level 20 | Eight of level 15 | Five of level 15 in raid sets |
| --- | --- | --- | --- | --- | --- |
| Wolf Pack | 85% and 100% | 0/40/9 → 17/94/80 | 75/100/100 → 91/100/100 | 74/100/100 → 99/100/100 | 39/100/100 → 90/100/100 |
| Spider Nest | 70% and 90% | 0/0/0 → 0/93/93 | 0/84/75 → 72/100/100 | 0/94/95 → 90/100/100 | 0/95/89 → 70/100/100 |
| Bandit Camp | 75% and 100% | 1/12/6 → 47/87/70 | 86/98/96 → 100/100/100 | 99/100/100 → 100/100/100 | 47/100/99 → 99/100/100 |
| Corrupted Grove | as before | 0/39/69 → 0/99/98 | 20/100/100 → 53/100/100 | 52/100/100 → 93/100/100 | 22/100/100 → 42/100/100 |

Percent of 500 first tries: fixed roles with a healer, a plan with a healer, a plan without a healer. A plan means that all hit the most dangerous
monster, block announced blows and drink a potion in time. The groups wear ordinary gear or raid sets.

So five heroes of level 15 need a plan. Eight heroes, level 20 or raid sets win 70 to 100% without one too. Only the Corrupted Grove
stays hard for five heroes without a plan: they win 53% at level 20, and 42% in raid sets.

### The sets of the raid shop

Again the chest piece. The other pieces have their share.

| Set | Original | Balanced |
| --- | --- | --- |
| Vanguard | armour 18, health 50 | armour 23, magic defence 7, health 8 |
| Sharpshooter | accuracy 12, critical chance 5%, critical damage 8% | armour 18, dodge 5, magic defence 4, accuracy 3, critical chance 4% |
| Arcanist | magic defence 16, magic power 10 | armour 7, dodge 3, magic defence 16, magic power 5 |

A complete set costs 420 tokens. A won raid gives 86, and a hero can finish one a week. So its first owners are above level 30.
There a hero with a set wins 62 to 81% against the best heroes of all three styles without one, and if everybody wears one, each style wins 43 to 57% of its fights. Below level 30 the sets are much stronger, up to 100%. The bonuses for two and four pieces only count in raids.

## A hero's way

We let 120 heroes play from level 1 to 46 with the rows of each version, 45 minutes of attention a day.

| Levels | Health lost in a fight | Fights lost | Gear a day | Better gear a day | Sites cleared |
| --- | --- | --- | --- | --- | --- |
| 1 to 9 | 20 → 19% | 5.3 → 5.0% | 2.2 → 3.7 | 0.65 → 0.99 | 32 → 33% |
| 10 to 19 | 16 → 20% | 2.8 → 5.3% | 1.8 → 3.0 | 0.20 → 0.34 | 24 → 20% |
| 20 to 29 | 9 → 11% | 0.3 → 0.6% | 1.8 → 3.3 | 0.06 → 0.36 | 35 → 30% |
| 30 to 39 | 8 → 7% | 0.2 → 0.1% | 1.7 → 3.3 | 0.00 → 0.33 | 38 → 34% |
| 40 to 45 | 7 → 5% | 0.1 → 0.0% | 1.6 → 3.0 | 0.00 → 0.22 | 42 → 40% |

They reach level 10, 20, 30 and 40 after 3.0, 11.1, 23.8 and 41.4 days, instead of 3.0, 10.9, 23.6 and 41.2.

Two things get harder. Between level 10 and 19 they lose 5.3% of their fights instead of 2.8%. Without the points that gear asks
for, it would be 3.9%. And from level 10 on they clear fewer monster sites.

## What these numbers can't say

- They come from simulations with the original's rules and simple habits. Real people play differently.
  So these are good starting values and not the last word.
- The Arena numbers are for heroes of the same level whose gear has no random bonuses.
- The best heroes come from three rounds of searching among all tiers of gear and five ways to spend the free points. There could be better ones.
- The simulated heroes of the last table only fight. Whoever also gathers and crafts has less skill with weapons at the same level.
- The scripts of the simulated ways and their single results are not part of this repository, only the table above.
