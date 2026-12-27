# Trade boss trophies with Vex

A player who has Alpha Wolf Fangs or Spirit Essences can visit Vex, see six fixed offers, choose a piece where one is needed, pay once and receive exactly that shield, reinforcement or boss stone. Follow the original [exchange service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/vexExchangeService.ts), [definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/vexExchangeDefinitions.ts), [route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/vex.ts), [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/VexScreen.tsx) and [tables](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma). Every purchase must keep working in later fights, repairs, sales and at the Forge. Two readers of finished boss fights belong to the same increment: the boss pages of the bestiary and the Boss Damage ranking.

## Six offers

| Offer | Gold | Trophies | Needs | Result |
|---|---|---|---|---|
| Wayfarer Aegis | 750 | 4 Alpha Wolf Fang | A free backpack slot | A common soulbound shield with 100 durability |
| Spiritbound Aegis | 2,500 | 6 Spirit Essence | A Wayfarer Aegis | The same item as a soulbound Spiritbound Aegis with 140 durability |
| Vex Temper | 1,000 | 2 Alpha Wolf Fang | A weapon or armor piece of tier 1 to 3 with durability | A higher maximum and a full repair |
| Vex Temper | 3,000 | 2 Spirit Essence | A weapon or armor piece of tier 4 or 5 with durability | A higher maximum and a full repair |
| Fangstone | 1,500 | 3 Alpha Wolf Fang | A Wolfsbane Blade or an Alpha Pelt Chest | Attack +2, Accuracy +2, Armor +1, Health +3 |
| Spiritstone | 3,500 | 3 Spirit Essence | A Spirit Staff or Ethereal Robes | Magic Power +3, Accuracy +2, Magic Defence +2, Health +4 |

The original has no stock, rotation, timer, purchase limit, random result or turn cost here. Do not invent one. The only limit is one tempering and one boss stone for each piece. Vex asks for no town, zone or level, and also trades with a player who is recovering.

List the offers in this order, in the categories Gear, Upgrades, Tempering and Boss Stones. Count carried and stowed trophies together. Offer only pieces outside the storage as targets. Worn pieces are allowed. Show one reason when a trade is impossible, in this order: not enough gold, not enough of the trophy, no suitable piece, only pieces that already have the augment. A full backpack is not a reason on this list. The original finds it only at the purchase.

## One purchase

Check in the order of the service. An unknown offer comes first. Then a new shield needs a free slot, even if paying would free one. Then the target must be chosen, owned, outside the storage, suitable and without that augment. Then the gold must suffice, and last the trophies. The first failure decides the message, and a refused purchase changes nothing at all.

A successful purchase takes the exact gold and trophies and applies the effect in one commit. Use the oldest trophies first, whether carried or stowed. A repeated or stale form, a lost reply or a restart must never pay or deliver twice.

- **Shield upgrade.** Keep the item, its rarity, its place on the body and an earlier tempering. Remove all its bonus stats. A shield that is already worn stays worn, even below level 16.
- **Tempering.** The new maximum is the larger of the current maximum and the template's durability times 1.2, rounded up in binary64. Fill the piece to that maximum.
- **Boss stone.** Add the stats to the bonus stats the piece already has.

## The piece afterwards

A shield from Vex can be worn from character level 8, or 16 for the stronger one, repaired, stowed, tempered, thrown away and used at the Forge on either side. It cannot be sold. The original checks for a soulbound item before it checks for a missing price.

An upgrade at the Forge keeps the stats of a stone. A reroll replaces all bonus stats and so removes them, but the original still counts the piece as having its one stone. Keep that, and keep the upgraded shield's old tempering mark for the same reason. A destroyed, sold or discarded piece takes its augments with it.

Wear, breakage, repair decay and sale prices use the same formulas with the higher maximum. A working piece adds the stats of its stone to health, attack, defence and accuracy in hunts, ambushes, sites, boss fights and on every page. A broken one adds nothing. A finished fight keeps the equipment it was fought with, including stones and shields that are gone since.

Establish the largest possible total of each stat from the original templates, bonus ranges and stones, and widen every native limit that is too low. An earlier study found 129 bonus health with a shield alone. A stone on both the staff and the robes adds eight, which makes 137 and up to 1,037 HP.

## Boss pages and Boss Damage

Port the [boss bestiary](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossBestiaryService.ts) and the World Bosses tab of its [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx). Count the finished fights that ended in a victory and in which the player took part, one for each fight. One victory shows the health per participant, three show Accuracy and Defence, five show the rotation. The health is the value a fight starts with, not a measured share. Show an unbeaten boss by name with question marks instead of its picture.

The page of an ordinary [monster](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts) that is also a boss shows the rounds this player has survived. The original counts the number of the highest survived round, so the figure can exceed the length of the rotation. It shows nothing before the first kill of that monster, and a boss victory is no such kill.

Add Boss Damage to the Combat group of the [rankings](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts). The score is all damage a player ever dealt to world bosses, also in lost fights. A player appears from the first paid place on, even with zero damage. Order, ties, privacy and the visible rows follow the existing [Rankings contract](../standings/CONTRACT.md).

## Local adaptations

Trophies come only from [shared boss fights](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/boss.ts), and those exist only in a private group. A single campaign can therefore never pay Vex.

One save file holds the character. Gold, trophies, item and augment change in one replacement of that file. The original checks the backpack before its transaction and can be overtaken by a second request. The local game checks it inside.

Review one offer and its target before confirming a trade. The review spends nothing. A form names its offer, its target and the revision it was made for. Identical unnumbered copies appear as one choice, and the chosen copy gets its own number. The list follows the order of the local backpack, because old copies have no creation time.

Never let a record claim more than its history allows. Gold, revisions, trophies, issued shields and marked pieces must agree with the number of purchases and victories. Older saves stay readable without a rewrite, and a character who never traded keeps the old bytes.

## Outside this increment

Seasons and their purchase guard, raid trophies, expedition shops, salvage, live updates to open pages and weekly ranking changes. The original reads the soulbound mark also for salvage, which the local game does not have.

## Evidence

Run the original list and purchase functions on supplied players for every offer, every refusal and every order of two failures. Cover one gold and one trophy too few, exact amounts, trophies split between backpack and storage, every weapon and armor template as a target, worn, stowed, foreign and stacked targets, repeated augments and a failure after each write. Compare tempering for every durability in the catalogue and for maxima below, at and above the result. Follow a stone through upgrades and rerolls at the original Forge, and shields as target and sacrifice.

Compare the stats of stoned and upgraded pieces, working and broken, with the original equipment service. Compute the bounds independently. Compare the boss pages around one, three and five victories and the ranking with players at zero damage. Challenge every formal rule with a deliberate fault. Play a purchase of every offer over HTTP with earned trophies, including refusals, a stale form, a lost reply, a restart, damaged records and later fights with the purchased item. State which trophies, victories or histories a test supplied, and keep proof, comparison and played behavior apart.

## Corrections of 25 December 2026

A review of the finished exchange found three statements above that ask for more than the game checks or than the evidence shows. The rules for a purchase stay as they are.

- *Gold must agree with the number of purchases.* The game does not check that. A character also earns gold from sales and in the casino, and loses it with letters, bets and defeats. No save keeps all these sums, so an altered balance is not noticed. Of the price, only the trophies are checked. What a character holds and has paid can be at most four for each victory over that boss.

**Salvage amendment, 26 December.** A character can now recover trophies from gear, including pieces found in a site chest. In the check above, allow the lifetime returns of that kind recorded in [PR51](../salvage/CONTRACT.md) in addition to four per victory. Without those returns the earlier limit still applies.
- *Play a purchase of every offer with earned trophies.* The new shield and both temperings are bought with trophies from a boss fight that the test plays from the first round to the last. The better shield costs more essences than one victory can leave. Both stones need a craft that a boss teaches only by chance. The trophies for these three offers are supplied.
- *Run the original with a failure after each write.* The database that stands in for the original's cannot take writes back, so such a run would show nothing. The local game replaces a single file. The test kills the game in the middle of a purchase instead.

## Later areas, 27 December 2026

The text above stays as it was agreed. Several areas that "Outside this increment" names are part of the game now.

- **Salvage** refuses both of Vex's shields with `ITEM_SOULBOUND`, as in the original.
- **Seasons.** A character whose season has ended cannot trade with Vex (`SEASON_ENDED`). Each character has trophies of its own.
- **Guild expeditions** pay tokens for a shop of their own. They give no trophies, as in the original.
- **Weekly crowns** also count the damage dealt to world bosses.

An open page of the exchange still does not change by itself.
