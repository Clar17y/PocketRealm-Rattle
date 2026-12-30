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

A migration of the original creates it and fills in the original's numbers. A server only reads it.
The check refuses a mistyped number while somebody is still looking at it.

| Key | Original | Lowest | Highest | Whole | What it does |
| --- | ---: | ---: | ---: | --- | --- |
| `EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN` | 0.04 | 0 | 0.15 | no | Chance of an ambush on each turn of a road |
| `EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.1` | 10 | 1 | 95 | yes | Level for signing up to a raid of tier 1 |
| `EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.2` | 16 | 1 | 95 | yes | The same for tier 2 |
| `EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.3` | 23 | 1 | 95 | yes | The same for tier 3 |
| `STATIC_DATA_REVISION` | 0 | 0 | 9007199254740991 | yes | Not a number of the game, see [Rows that servers keep](#rows-that-servers-keep) |

A key is the place of the number in the original's `gameConstants.ts`. Here the last part of a level is the tier, counted from 1.
Bots for testing a raid are five levels above the required level, and nobody is above level 100. So the level ends at 95.

## Reading

1. Read all rows in one statement. Ignore keys that you do not know.
2. A value counts if it is within the limits **on this page**, the limits themselves included, and whole where the page says so. The limits in a row only help the person who edits it. A program keeps its own, because its rules are proved or tested for them and for no other values.
3. In place of a value that does not count, use the original's number. Do the same if the row or the whole table is missing. What a server plays with then depends on the table alone, and not on what it read earlier.
4. Read before the first action. After that no action may begin with a reading that is older than ten seconds. If a reading fails, keep the last one and try again within ten seconds.
5. An action uses one reading from its beginning to its end.

With the numbers of the original in the table the game is exactly the original's.

## What has already begun

- A journey is one action. All its turns have the same chance.
- The level counts when a player signs up. Whoever is on the list stays there.
- The rooms of a raid are made when it is launched, and again after a lost attempt. The monsters in them keep their health and strength until then. A monster that is called during a fight has the strength of that moment.

## Rows that servers keep

Monsters, items, loot, recipes, places and roads have always been rows. The original keeps copies of them for 24 hours,
so a changed row used to need patience or a restart.

`STATIC_DATA_REVISION` grows by at least one with every transaction that changes `zones`, `zone_connections`, `mob_templates`,
`item_templates`, `drop_tables`, `chest_drop_tables`, `crafting_recipes`, `resource_nodes`, `mob_families`,
`mob_family_members` or `zone_mob_families`. Triggers do this inside the same transaction, whoever makes the change.

1. A server that keeps copies of such rows for more than ten seconds forgets them when the revision differs from the one it had.
2. A copy that several servers use, for example in Redis, has the revision in its key. Otherwise a server that has not noticed the change could put an old copy back.
3. Read the revision first and the rows after it, never the other way round.
4. A sum for one player in `equipment:stats:PLAYER` has no revision. After a change of an item it can be old for up to ten minutes, or until the player changes clothes.

The Rattle server keeps no copies. It reads the rows for each action.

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
take the one without a season.

## The answer for the website

`GET /api/v1/game-numbers` needs no sign-in and answers `{"numbers":{KEY:VALUE}}` with every number of the table above except the
revision. These are the numbers that this server uses right now. A website shows them in place of the ones it was built with.
If the server has no such answer, the website shows its own.

## What this does not do

- For up to ten seconds after a change, two websites can use different numbers.
- A server that does not know this page keeps the numbers it was built with. Update all servers before you change the first number.
- A new kind of number needs a new version of every server. After that its value can change freely.
- The rules stay in the programs, only their numbers move.
- `seasons.constant_overrides` is something else. Administrators can fill it when they create a season, but no rule of the original reads it.
- `npm run db:seed` writes all monsters, items and loot anew with the original's values. It does not touch this table.
- The raid tab of the bestiary keeps the numbers of the program. Nobody can see them, because it [counts no victory](../../findings/ORIGINAL.md).
