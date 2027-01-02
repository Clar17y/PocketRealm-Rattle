# Numbers that can change while the game runs

Most numbers of the game are part of the programs. The numbers on this page live in the shared database instead.
Change one there, and within about ten seconds every website plays with it. No server needs a new program or a restart.

This page is the contract for every server that shares the database. "Server" and "the original" mean the same
as in [One world, several servers](SHARED.md).

## The table

```sql
CREATE TABLE game_numbers (
  key     VARCHAR(100)     PRIMARY KEY,
  value   DOUBLE PRECISION NOT NULL,
  lowest  DOUBLE PRECISION NOT NULL,
  highest DOUBLE PRECISION NOT NULL,
  whole   BOOLEAN          NOT NULL,
  note    VARCHAR(300)     NOT NULL,
  CHECK (value >= lowest AND value <= highest AND (NOT whole OR value = trunc(value)))
);
```

A migration of the original creates it and fills in the original's numbers. The check refuses a mistyped number while
somebody is still looking at it. For a database that no later original migrates, [numbers.sql](numbers.sql) makes the same table.
Never use that file where the migration still has to run. A table that an earlier version of the file made has no rows for newer keys.
Servers then use the original's numbers for them, and `online check` names the keys. [One command](HOSTING.md#from-a-version-with-the-shared-numbers) adds the missing rows, so that somebody can change them.

A server only reads the table. Its role needs `SELECT` on it, or nearly every action fails. Even the page of a character shows
a maximum health that [depends on it](#what-attributes-give). Whoever changes the
[rows that servers keep](#rows-that-servers-keep) also needs `UPDATE` for the triggers. That is a person with SQL,
but also a server when an administrator creates a season.

| Key | Original | Lowest | Highest | Whole | What it does |
| --- | ---: | ---: | ---: | --- | --- |
| `EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN` | 0.04 | 0 | 0.15 | no | Chance of an ambush on each turn of a road |
| `EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.1` | 10 | 1 | 95 | yes | Level for signing up to a raid of tier 1 |
| `EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.2` | 16 | 1 | 95 | yes | The same for tier 2 |
| `EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.3` | 23 | 1 | 95 | yes | The same for tier 3 |
| `EQUIPMENT_CONSTANTS.ARMOR_ATTRIBUTE_PER_LEVEL` | 0 | 0 | 1 | no | Points that armour asks for, see [Gear that asks for an attribute](#gear-that-asks-for-an-attribute) |
| `EQUIPMENT_CONSTANTS.WEAPON_ATTRIBUTE_PER_LEVEL` | 0 | 0 | 1 | no | The same for weapons |
| `EXPEDITION_SET_CONSTANTS.VANGUARD_MAX_HP_PERCENT` | 10 | 0 | 100 | yes | Two pieces of Vanguard, see [Bonuses of a raid set](#bonuses-of-a-raid-set) |
| `EXPEDITION_SET_CONSTANTS.SHARPSHOOTER_CRIT_CHANCE_PERCENT` | 10 | 0 | 100 | yes | Two pieces of Sharpshooter |
| `EXPEDITION_SET_CONSTANTS.SHARPSHOOTER_DOUBLE_HIT_PERCENT` | 15 | 0 | 100 | yes | Four pieces of Sharpshooter |
| `EXPEDITION_SET_CONSTANTS.ARCANIST_MANA_REGEN_PERCENT` | 15 | 0 | 100 | yes | Two pieces of Arcanist |
| `EXPEDITION_SET_CONSTANTS.ARCANIST_HEAL_SPLASH_PERCENT` | 30 | 0 | 100 | yes | Four pieces of Arcanist |
| `EXPLORATION_CONSTANTS.AMBUSH_CHANCE_PER_TURN` | 0.005 | 0 | 0.02 | no | Chance of an ambush on each turn of exploring, see [What exploring finds](#what-exploring-finds) |
| `EXPLORATION_CONSTANTS.ENCOUNTER_SITE_CHANCE_PER_TURN` | 0.0015 | 0 | 0.01 | no | The same for an encounter site |
| `EXPLORATION_CONSTANTS.RESOURCE_NODE_CHANCE` | 0.0005 | 0 | 0.01 | no | The same for a resource node |
| `EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE` | 0.0002 | 0 | 0.01 | no | The same for a hidden cache |
| `EXPLORATION_CONSTANTS.SCENE_CHANCE_PER_TURN` | 0 | 0 | 0.01 | no | The same for a scene at the end, see [Scenes on the road](ROADS.md#who-meets-a-scene) |
| `EXPLORATION_CONSTANTS.TRAVEL_SCENE_CHANCE_PER_TURN` | 0 | 0 | 0.01 | no | The same for each turn of the price of a road |
| `COMBAT_CONSTANTS.ENCOUNTER_TURN_COST` | 50 | 1 | 1000 | yes | Turns for each monster in a fight, see [What actions cost](#what-actions-cost) |
| `GATHERING_CONSTANTS.BASE_TURN_COST` | 30 | 1 | 1000 | yes | Turns for each action of gathering |
| `WORLD_EVENT_CONSTANTS.BOSS_SIGNUP_TURN_COST` | 200 | 1 | 10000 | yes | Turns for one round against a world boss |
| `EXPEDITION_CONSTANTS.SIGNUP_TURN_COST` | 300 | 1 | 10000 | yes | Turns for signing up to a raid |
| `SPAR_CONSTANTS.TURN_COST` | 200 | 1 | 10000 | yes | Turns for sparring with a friend |
| `PVP_CONSTANTS.SCOUT_TURN_COST` | 100 | 1 | 10000 | yes | Turns for scouting an opponent in the Arena |
| `PVP_CONSTANTS.CHALLENGE_TURN_COST` | 500 | 1 | 10000 | yes | Turns for a fight in the Arena |
| `PVP_CONSTANTS.REVENGE_TURN_COST` | 250 | 1 | 10000 | yes | Turns for a fight in the Arena that is a revenge |
| `PVP_CONSTANTS.K_FACTOR` | 32 | 0 | 100 | yes | The most points that one fight can move a rating, see [The rating of the Arena](#the-rating-of-the-arena) |
| `HP_CONSTANTS.HP_PER_VITALITY` | 5 | 0 | 20 | yes | Maximum health for each point of Vitality, see [What attributes give](#what-attributes-give) |
| `HP_CONSTANTS.HP_PER_LEVEL` | 0 | 0 | 20 | yes | The same for each level of the character |
| `HP_CONSTANTS.REST_HEAL_SHARE` | 0 | 0 | 1 | no | Share of the maximum health that a turn of rest brings back |
| `CHARACTER_CONSTANTS.CRIT_CHANCE_PER_LUCK` | 0 | 0 | 0.05 | no | Chance of a critical hit for each point of Luck |
| `CHARACTER_CONSTANTS.PROFESSION_LUCK_PER_LUCK` | 0 | 0 | 1 | no | How much a point of Luck counts in the workshop and for gathering |
| `COMBAT_CONSTANTS.GLANCING_BLOW_DAMAGE` | 1 | 0 | 1 | no | What a dodge leaves of an attack that always hits, see [Glancing blows](#glancing-blows) |
| `WORLD_EVENT_CONSTANTS.BOSS_ATTACKS_CAN_MISS` | 0 | 0 | 1 | yes | 1 if players can dodge a world boss |
| `WORLD_EVENT_CONSTANTS.BOSS_DAMAGE_MULTIPLIER` | 1 | 0 | 10 | no | The damage of a world boss is multiplied by this |
| `CHARACTER_CONSTANTS.STAMINA_AND_MANA_PER_SPIRIT` | 0 | 0 | 20 | yes | Maximum stamina and maximum mana for each point of Spirit |
| `CHARACTER_CONSTANTS.REGEN_PER_SPIRIT` | 0 | 0 | 2 | no | Stamina and mana that a point of Spirit brings back in a round and for a turn of rest |
| `CHARACTER_CONSTANTS.DOUBLE_HIT_CHANCE_PER_SPEED` | 0 | 0 | 0.05 | no | Chance for each point of Speed that a hit lands twice |
| `CHARACTER_CONSTANTS.INITIATIVE_PER_SPEED` | 0 | 0 | 2 | no | Initiative for each point of Speed |
| `CHARACTER_CONSTANTS.FIND_BONUS_PER_PERCEPTION` | 0 | 0 | 1 | no | How much more often somebody finds something for each point of Perception |
| `CHARACTER_CONSTANTS.MAX_FIND_BONUS` | 0.6 | 0 | 1 | no | The most that Perception can add to that |
| `JEWELLERY_SET_CONSTANTS.MIGHT_SMALL_BONUS` | 0 | 0 | 100 | yes | Power for two pieces of Might, see [Jewellery sets](#jewellery-sets) |
| `JEWELLERY_SET_CONSTANTS.MIGHT_BIG_BONUS` | 0 | 0 | 100 | yes | The same for three pieces |
| `JEWELLERY_SET_CONSTANTS.STONE_SMALL_BONUS` | 0 | 0 | 100 | yes | Health for two pieces of Stone |
| `JEWELLERY_SET_CONSTANTS.STONE_BIG_BONUS` | 0 | 0 | 100 | yes | The same for three pieces |
| `JEWELLERY_SET_CONSTANTS.WIND_SMALL_BONUS` | 0 | 0 | 100 | yes | Dodge for two pieces of Wind |
| `JEWELLERY_SET_CONSTANTS.WIND_BIG_BONUS` | 0 | 0 | 100 | yes | The same for three pieces |
| `JEWELLERY_SET_CONSTANTS.FORTUNE_SMALL_BONUS` | 0 | 0 | 100 | yes | Luck for two pieces of Fortune |
| `JEWELLERY_SET_CONSTANTS.FORTUNE_BIG_BONUS` | 0 | 0 | 100 | yes | The same for three pieces |
| `STATIC_DATA_REVISION` | 0 | 0 | 9007199254740991 | yes | Not a number of the game, see [Rows that servers keep](#rows-that-servers-keep) |

A key is the place of the number in the original's `gameConstants.ts`. The last part of a raid's level is the tier, counted from 1.
The pinned original has no `EQUIPMENT_CONSTANTS`. It asks for no attribute, and that is what 0 means.
It has no `EXPEDITION_SET_CONSTANTS` either. It shows these percentages in its raid shop, but nobody could buy a piece.
And it has no scenes on the road, so their two chances are 0.
Of the 14 numbers for attributes it only has the health for a point of Vitality. The others have the values with which nothing changes.
It has no jewellery sets, and at 0 none of them gives anything.
Bots for testing a raid are five levels above the required level, and nobody is above level 100. So the level ends at 95.

The [balanced version](../../online/balance/README.md) shows what the table is good for. It changes four of these numbers and many rows of gear,
monsters and loot, and another file takes everything back.

## Reading

1. Read all rows in one statement. Ignore keys that you do not know.
2. A value counts if it is within the limits **on this page**, the limits themselves included, and whole where the page says so. The limits in a row only help the person who edits it. A program keeps its own, because its rules are proved or tested for them and for no other values.
3. In place of a value that does not count, use the original's number. Do the same if the row or the whole table is missing. What a server plays with then depends on the table alone, and not on what it read earlier.
4. Read before the first action. After that no action may begin with a reading that is older than ten seconds. If a reading fails, keep the last one and try again within ten seconds. A server with several threads or processes may do this in each of them. Its [answer for the website](#the-answer-for-the-website) can then show a new number up to ten seconds before all its actions use it.
5. An action uses one reading from its beginning to its end.

With the numbers of the original in the table the game is exactly the original's, apart from raids and from the
[bonuses that gear gets with its rarity](GEAR.md). In raids the [sets](#bonuses-of-a-raid-set) give the bonuses that the original
only promises, and a member's maximum health follows the gear of each room.

## What has already begun

- A journey is one action, and so is an exploration. All its turns have the same chances.
- Whoever signed up to a raid or a round of a world boss has paid, and nothing is paid again. The automatic sign-up for the next
  round of a boss costs what the table says when the round before it is resolved, the same for everybody.
- A room of an encounter site that a player fights by hand keeps the price of its start and what the attributes of the hero gave then.
  Only a [glancing blow](#glancing-blows) differs: the Rattle server keeps its share from the start too, and a TypeScript server reads it for each round.
- A round against a world boss is resolved with the numbers of that moment. Stamina and mana are those of the sign-up.
- The level counts when a player signs up. Whoever is on the list stays there.
- An attribute counts when a player puts a piece on. What somebody wears stays on, except after an
  [Attribute Reset Scroll](#gear-that-asks-for-an-attribute).
- A room of a raid keeps the pieces, the bonuses and the attributes that every member had when its first round began. The server that played this round
  remembers them for two hours. A round after that time counts what is worn and what the table says at that moment. So does a round at
  a [server of another kind](SHARED.md#what-others-keep-in-redis) or after an update to a server that knows more about the fight.
- The rooms of a raid are made when it is launched, and again after a lost attempt. The monsters in them keep their health and strength until then. A monster that is called during a fight has the strength of that moment.

## What attributes give

In the original a point of Vitality is worth more than a point of anything else, and Luck does nothing in a fight. Fourteen numbers
can change that. They also open three attributes that the original does not know: Spirit, Speed and Perception.

| What | Rule |
| --- | --- |
| Maximum health | 100 + level × `HP_PER_LEVEL` + Vitality × `HP_PER_VITALITY` + health of the gear |
| Health for a turn of rest | Maximum health × `REST_HEAL_SHARE`, or as in the original if that number is 0 |
| Health for each second | A fifth of a turn of rest, or as in the original if that number is 0 |
| Chance of a critical hit | (Luck + Luck of the gear) × `CRIT_CHANCE_PER_LUCK` more |
| Luck in the workshop and for gathering | Luck of the gear + Luck × `PROFESSION_LUCK_PER_LUCK` |
| Initiative | Evasion / 10 + Speed × `INITIATIVE_PER_SPEED`, rounded down |
| Chance that a hit lands twice | Speed × `DOUBLE_HIT_CHANCE_PER_SPEED` |
| Maximum stamina and maximum mana | Spirit × `STAMINA_AND_MANA_PER_SPIRIT` more |
| Stamina and mana back in each round and for a turn of rest | Spirit × `REGEN_PER_SPIRIT` more |
| Chance of an encounter site, a resource node or a hidden cache | × (1 + Perception × `FIND_BONUS_PER_PERCEPTION`), with at most `MAX_FIND_BONUS` in place of the product |

1. They count wherever the game uses such a value: on the road, in rooms, duels, raids and against world bosses, on the page of the character and for an opponent that somebody scouts. All are calculated with doubles in the order of the table.
2. Rest: with a share above 0 it brings back whole points, rounded down. It takes as many turns as these points need, rounded up, and at least one. Stamina and mana keep their fractions, as in the original.
3. Critical hits: the base of 5 percent and the chance that the gear gives stay as they are. Luck comes on top, in every kind of fight.
4. At the forge and in hidden caches the Luck of a player counts fully, whatever `PROFESSION_LUCK_PER_LUCK` is. That is the original's rule. In the workshop and for gathering the Rattle server rounds a sum with a fraction down.
5. Second hit: after each hit of a player on an enemy that still stands, one more word is drawn if the chance is above 0. If it is below the chance, damage and critical hit are drawn once more against the same armour. This hit always lands, costs nothing and leaves no effect. In a raid the chance of a [set](#bonuses-of-a-raid-set) is added, and the same word decides for both. The log has an own line for it, such as `Aimed Shot (double hit)`, without a hit roll. Monsters have no second hit.
6. `STAMINA_AND_MANA_PER_SPIRIT` opens Spirit, `DOUBLE_HIT_CHANCE_PER_SPEED` Speed and `FIND_BONUS_PER_PERCEPTION` Perception. While such a number is 0, nobody can put a point into its attribute, and who tries gets 400 with the code `ATTRIBUTE_NOT_AVAILABLE`. Points from before stay, and an [Attribute Reset Scroll](#gear-that-asks-for-an-attribute) gives them back like all others.
7. The three are more keys in `players.attributes`. In its answers and in the row the Rattle server names one of them if it is open or has points. The later original always names all nine.
8. A server that only knows six attributes writes only those. The later original has a trigger on `players`, `keep_other_attributes`, that keeps the others then. In a database without it, update all servers before anybody spends a point on the three.

### Glancing blows

Some attacks of monsters always hit: special attacks in encounter rooms and raids, and the spells of a world boss. So dodging was worth
nothing against the strongest attacks.

1. While `GLANCING_BLOW_DAMAGE` is below 1, such an attack rolls to hit like every other one, before its damage. If the player would have dodged it, `max(1, floor(damage × GLANCING_BLOW_DAMAGE))` of the final damage is left. Its effect counts as always. At 1 nobody draws this word.
2. The log of the target then has `glanced: true` beside `dodged: false`, and `hitChance` and `hitRollValue` as for every roll.
3. In the original all attacks of a world boss hit. While `BOSS_ATTACKS_CAN_MISS` is 1, each of them rolls once for each target, before its damage and with the curve of a fight against a boss. Its blows can be dodged. Weaken and Arcane Storm only glance.
4. Both ends of a boss's damage are multiplied by `BOSS_DAMAGE_MULTIPLIER` and rounded when a round begins.

## Gear that asks for an attribute

In the original everybody can wear every armour of their level. A mage can put all points into intelligence and still
wear plate. With the two numbers of `EQUIPMENT_CONSTANTS` gear can ask for points, so that choice has a price.

| Piece | Asks for | Points |
| --- | --- | --- |
| Head, chest, gloves, belt, legs or boots of `weight_class` `heavy`, `medium` or `light` | strength, dexterity or intelligence | `required_level` × `ARMOR_ATTRIBUTE_PER_LEVEL` |
| Weapon with the `required_skill` `melee`, `ranged` or `magic` | strength, dexterity or intelligence | `required_level` × `WEAPON_ATTRIBUTE_PER_LEVEL` |

1. The product of the two doubles is rounded down. With 0.75 a piece of level 30 asks for 22 points. With 0 it asks for none. At exactly 1 even a weapon of level 1 asks for a point, such as the first one of the tutorial.
2. Nothing else asks for points: no shield, no jewellery, no bag, no armour without one of these weights.
3. The points are the ones in `players.attributes`. Bonuses from gear are something else, and points that a player has not spent do not count.
4. A server checks this when a player puts a piece on, after every check of the original. With too few points it answers 400 with the code `INSUFFICIENT_ATTRIBUTE` and the text `Insufficient strength to equip item (requires 22)`, and changes nothing.
5. The quest shop sells an Attribute Reset Scroll, which takes all points back. In the same transaction it also takes off every worn piece that asks for at least one point. The pieces are then in the backpack, even if that is full, and the answer stays the original's. Without this a player could put plate on, reset, and keep it without strength. The migration and [numbers.sql](numbers.sql) add this to the scroll's description.
6. Spending points, putting a piece on and using the scroll exclude each other for one player, on whichever servers they run. Each locks the player's row before it reads the points, and keeps the lock until it has changed them or what the player wears.
7. The website shows what a piece asks for only if that is more than 0.

## Bonuses of a raid set

The raid shop of the original promises a bonus for two and for four pieces of a set. No rule ever gave one.

| Set | Two pieces | Four pieces |
| --- | --- | --- |
| Vanguard | `VANGUARD_MAX_HP_PERCENT` more maximum health | Counter also works like Taunt |
| Sharpshooter | `SHARPSHOOTER_CRIT_CHANCE_PERCENT` points more chance of a critical hit | `SHARPSHOOTER_DOUBLE_HIT_PERCENT` chance that a hit lands twice |
| Arcanist | `ARCANIST_MANA_REGEN_PERCENT` more mana back in each round | A heal also gives `ARCANIST_HEAL_SPLASH_PERCENT` of itself to somebody else |

1. The bonuses count in raids, those of a guild and [those for one player](COMPANIONS.md), and nowhere else: not on the road, not in the Arena and not against world bosses.
2. A piece counts while a player wears it and it is not broken. Its row in `item_templates` says with `set_id` which set it belongs to: `vanguard`, `sharpshooter` or `arcanist`. Four pieces give both bonuses. With two pieces each of two sets a player has both small ones.
3. Health: whoever has `h` without the bonus has `h + floor(h × percent / 100)`. This counts at sign-up, when somebody comes back from a knock-out, and for every room from its first round to its last. A round and a return write the maximum they used into `guild_expedition_members.max_hp`, and the rest after a room heals up to that. Nobody begins a round with more health than this maximum. So a set that is worn at sign-up only gives nothing. In the original the maximum of the sign-up stayed for all rests, whatever a player took off or put on later. So this changes raids for all gear with health, not only for sets.
4. Critical hits: `percent / 100` is added to the chance that the worn gear gives.
5. Mana: whoever gets `r` back in each round without the bonus gets `r + (r × percent) / 100`. `r` can have a fraction, so every server calculates this with doubles and in this order. Then all of them get the same, and 0 percent changes nothing. After a round of the timer mana is stored in whole points, rounded down, as in the original. There the bonus is usually 1 or 2 points.
6. Counter: somebody with four pieces of Vanguard who uses Counter gets the threat and the two rounds of a Taunt, at the same moment as Taunt. A Counter in place of a refused potion comes too late for this, and so does a Taunt in the original.
7. Second hit: a hit of somebody with four pieces of Sharpshooter can land twice on an enemy that still stands after it. For each such enemy one more word is drawn, after the whole attack on it. If it is below `percent / 100`, damage and critical hit are drawn once more, against the same armour as before. It always lands, and it leaves no second effect. At 0 percent nobody draws this word. [Speed](#what-attributes-give) adds its own chance to this one, so there is never more than one second hit.
8. Splash: Minor Heal and Heal Ally of somebody with four pieces of Arcanist also reach a second member. It is the one with the least health among all who stand and miss some, except the one who was just healed. The healer can be this member. Of two with the same health the first at sign-up gets it. It restores `floor(heal × percent / 100)`, or less if less is missing, where `heal` is what the spell restores without a limit. It counts as healing and as threat of the healer. A heal in place of a refused potion only reaches the healer, as in the original, so it has no splash.
9. The log of a round has an own line for a second hit and for a splash. They are named after the action, such as `Aimed Shot (double hit)` and `Heal Ally (splash)`. The line of a second hit has no hit roll, because there was none, and no costs.
10. The shop writes the percentages of the table into the original's texts, such as `+10% max HP`.

## Jewellery sets

Eighteen rings, necklaces and charms belong to four sets. Unlike a raid set they count in every fight.

| Set | Gives | Rings | Necklaces | Charms |
| --- | --- | --- | --- | --- |
| Might | Attack, ranged power and magic power | Warlord's Signet, Death Knight's Ring | Wolf Fang Necklace, Coven Amulet | Storm Crystal Charm, Spectral Lantern |
| Stone | Health | Golem Band | Primordial Shard Necklace | Crystal Core Charm |
| Wind | Dodge | Sprite Dust Ring, Naga Queen's Ring | Windsong Necklace | Fae Crown, Windcaller's Charm |
| Fortune | Luck | Bandit's Lucky Ring, Pixie Dust Ring | Clover Pendant | Goblin Trinket Charm |

1. Two pieces of a set give its `SMALL_BONUS`. Three pieces give its `BIG_BONUS` in place of the small one. Might gives the same bonus to each of the three powers.
2. The name in `item_templates` says which set a piece belongs to. `set_id` is for the raid sets only.
3. A piece counts while a player wears it and it is not broken. There are three places for jewellery, so nobody has two sets.
4. The bonus is added to what all worn pieces together give, and from then on it is like a stat of a piece. So Luck also counts for critical hits, in the workshop, for gathering and at the forge, and an opponent's power in the Arena includes the sets.
5. A server counts the sets whenever it adds up the gear. What [has already begun](#what-has-already-begun) keeps what it has.
6. No answer has a new field for them. The website works out which set somebody wears. It shows a set only if its server names these numbers and one of the two is above 0.

## What exploring finds

The four numbers are chances for one turn. A server first multiplies them with what the player and the zone add:

| Find | Chance on a turn |
| --- | --- |
| Ambush | `AMBUSH_CHANCE_PER_TURN` × `spawn` |
| Encounter site | `ENCOUNTER_SITE_CHANCE_PER_TURN` × `spawn` × 1/3 for a prospector × `finding` |
| Resource node | `RESOURCE_NODE_CHANCE` × 3 for a prospector × `finding` |
| Hidden cache | `HIDDEN_CACHE_CHANCE` × 1.1 for a Champion × `finding` |

1. `spawn` comes from the world events in the zone and is 1 without one. On the trail of a monster family it is multiplied with 0.75. A prospector looks for a certain resource. The factors are the original's and stay in the programs. `finding` is what [Perception](#what-attributes-give) gives, and 1 without it.
2. The products are doubles, multiplied from left to right. Something is found if the draw is below its chance.
3. Every turn draws for all four, in this order, also at a chance of 0. A turn can find several things.
4. The way out of a zone and the start of a world event have chances of their own. They stay as they are.
5. The first exploration of the tutorial always has one ambush on turn 50 and nothing else. It uses none of these numbers.
6. The estimate before an exploration uses the same numbers. Like the original's it does not know what the player looks for.

At the highest numbers a player with 2,500 turns meets about 50 ambushes instead of 13, before any factor. So an exploration
can take a server several times as long.

## What actions cost

| Action | Turns |
| --- | --- |
| A fight against a monster | `ENCOUNTER_TURN_COST` |
| A room of an encounter site | `ENCOUNTER_TURN_COST` for each monster that stands when the room begins |
| One action of gathering | `BASE_TURN_COST`, or more during an event that lowers the yield |
| One round against a world boss | `BOSS_SIGNUP_TURN_COST` |
| Signing up to a raid | `EXPEDITION_CONSTANTS.SIGNUP_TURN_COST` |
| Sparring, scouting, a challenge, a revenge | `SPAR_CONSTANTS.TURN_COST`, `SCOUT_TURN_COST`, `CHALLENGE_TURN_COST`, `REVENGE_TURN_COST` |

1. An action has one price. It is checked, taken from the player, shown and written into the logs.
2. Gathering: the events of a zone multiply the yield with `m`. Below 1 the yield stays and an action costs `ceil(BASE_TURN_COST / m)` turns instead, a quotient of two doubles. Whoever offers fewer turns than `BASE_TURN_COST` gets 400 with the code `INVALID_TURNS` and the text `Minimum is 30 turns`, with the number of the table.
3. A room that is fought by hand is paid at its end, as in the original. Without enough turns the player loses what the room would have given, and nobody warns them at its start. The list of sites shows the price of this moment, also for a room that has already begun.
4. A revenge should not cost more than a challenge. The website cannot tell them apart before the fight, so its button shows and checks the price of a challenge.

## The rating of the Arena

After a fight the attacker's rating changes by `round(K_FACTOR × (score − expected))`. Halves are rounded up.

1. `score` is 1 for a victory of the attacker, 0.5 for a draw and 0 for a defeat.
2. `expected` is `1 / (1 + 10^((other − own) / 400))`, with the ratings of the defender and the attacker before the fight.
3. The defender's rating changes by the opposite.
4. No rating falls below 0. The match then names what a defender really lost, but the whole loss of an attacker.
5. With 0 no rating moves. Victories, defeats and streaks still count.
6. Fights with an administrator move no rating, whatever the number is.

## Rows that servers keep

Monsters, items, loot, recipes, places and roads have always been rows. The original keeps copies of them for 24 hours,
so a changed row used to need patience or a restart.

`STATIC_DATA_REVISION` grows by at least one with every transaction that changes `zones`, `zone_connections`, `mob_templates`,
`item_templates`, `drop_tables`, `chest_drop_tables`, `crafting_recipes`, `resource_nodes`, `mob_families`,
`mob_family_members` or `zone_mob_families`. Triggers do this inside the same transaction, whoever makes the change.
The new number is at least the time in milliseconds, so it was never used before.

Somebody who restores the database to an older state gets the old revision back too. Redis can still hold rows under it
that were read later. So raise the revision once in the restored database, after all its migrations. The first statement
changes no row, and the second must show the current time in milliseconds:

```sql
UPDATE zones SET name = name WHERE false;
SELECT value FROM game_numbers WHERE key = 'STATIC_DATA_REVISION';
```

All transactions that change such rows wait for each other at the revision. PostgreSQL can abort one of two that run at
the same moment. Nothing is lost then, and the aborted one can be repeated.

1. A server that keeps copies of such rows for more than ten seconds forgets them when the revision differs from the one it had.
2. A copy that several servers use, for example in Redis, has the revision in its key. Otherwise a server that has not noticed the change could put an old copy back.
3. Read the revision first and the rows after it, never the other way round.
4. A sum for one player in `equipment:stats:PLAYER` has no revision. After a change of an item it can be old for up to ten minutes, or until the player changes clothes.

The Rattle server keeps no copies. It reads the rows for each action, and a fight uses one reading of what a hero wears.

## Monsters of a raid

The names and the order of their attacks belong to the program. Health, accuracy, defence, magic defence, evasion,
damage and the kind of damage come from `mob_templates`.

| In the fight | In the row |
| --- | --- |
| `hp`, `maxHp` | `hp` |
| `attack`, `accuracy` | `accuracy` |
| `defence`, `magicDefence` | `defence`, `magic_defence` |
| `dodge` | `evasion` |
| `damageMin`, `damageMax`, `damageType` | `damage_min`, `damage_max`, `damage_type` |

The right row has `is_expedition_mob`, the name of the monster and the `season_id` of the guild. If the season of the guild has no such row,
take the one without a season. The original's starting data has one for each of the 32 monsters, and it has to stay: without it the Rattle server cannot make the rooms.
It also refuses a fight against a last boss with more than a million health. `online check` reports every monster with more, or with none.
The kind of damage is only stored and shown. Whether armour or magic defence stops a blow depends on the attack.

Before this page every server had these numbers built in, and the rows had no effect on a raid. The migration and
[numbers.sql](numbers.sql) write the built-in numbers into the rows once, those of the seasons included. So raids stay as they are,
also in a database whose rows were different. This raises the revision, so older copies no longer count.
A raid that is already under way goes on with the numbers in its rooms. An older Rattle server did not read them, so on such a database finish open raids first.

## The answer for the website

`GET /api/v1/game-numbers` needs no sign-in and answers `{"numbers":{KEY:VALUE}}` with every number of the table above except the
revision. These are the numbers that this server uses right now. A website shows them in place of the ones it was built with.
If the server has no such answer, the website shows its own.

## How it is checked

- The scene [`numbers`](../../online/together/scenarios/numbers.mjs) changes the table and the rows while two servers play, for every pair of the Rattle server and a later original. The [laboratory](../../online/together/README.md) has the results.
- The scene [`sets`](../../online/together/scenarios/sets.mjs) does the same with the bonuses of the raid sets, and [`costs`](../../online/together/scenarios/costs.mjs)
  with prices, the K-factor and the chances of exploring, also for a room and a boss that have already begun.
- The later original recorded [a whole raid in raid sets, everything that costs turns at other prices, what the nine attributes
  give, and four heroes in the jewellery sets](../../online/reference/later/README.md). The Rattle server plays these games again. Besides the
  [chests of camps](shared/ground/CONTRACT.md#who-fills-a-chest) only seven duels differ there, because its answer also says what the opponent wears.
- The two chances of a scene have [checks of their own](ROADS.md#how-it-is-checked).
- [raid_sets.py](trial/raid_sets.py) fights raids with other percentages, half a set, broken gear and gear that comes off or goes on during a raid.
- [shared_numbers.py](trial/shared_numbers.py) plays roads, sign-ups, raids and gear on the Rattle server alone: without the table, with each limit, with forbidden and missing values, and with other rows in the middle of a raid.
- [shared_costs.py](trial/shared_costs.py) tries each price with one turn too few and with some to spare, also the lowest and the highest one. It changes prices between two actions
  and in the middle of a room and a boss, and works out all finds of thirteen trips from their dice.
- [attributes.py](trial/attributes.py) changes the numbers for attributes between two actions and works out what each of them must give then: for health and rest, stamina and mana,
  trips, mining and the workshop, in every kind of fight, in a raid and against world bosses. One of its trials wears two and three pieces of each
  [jewellery set](#jewellery-sets), a broken one and pieces of three sets, and finds what they give in two fights, in the Arena, at a rock, at the forge and in the workshop.
- The Rattle rules have [proofs](shared/numbers/CONTRACT.md) for every value of the numbers that they concern: a road has exactly the ambushes of its dice, its chance, the levels and the points stay within their limits, and the price of gathering during an event and the points of a fight follow their rules. The chances of exploring and the number of gathering actions are tested and not proved. Tests also compare the exact chances, levels and points. The parts of a number for the [raid sets](shared/sets/CONTRACT.md), the draw for a second hit and what a [glancing blow](shared/stats/CONTRACT.md) leaves have proofs too. The other rules for attributes and those of the jewellery sets are tested.

## What this does not do

- For up to ten seconds after a change, two websites can use different numbers.
- A server that does not know this page keeps the numbers it was built with. Update all servers before you change the first number.
- A new kind of number needs a new version of every server. After that its value can change freely.
- The rules stay in the programs, only their numbers move.
- `seasons.constant_overrides` is something else. Administrators can fill it when they create a season, but no rule of the original reads it.
- `npm run db:seed` is for a new world only, because it deletes everything that players own. It writes all monsters, items and loot with the values of its version and does not touch this table.
- The raid tab of the bestiary keeps the numbers of the program. Nobody can see them, because it [counts no victory](../../findings/ORIGINAL.md).
