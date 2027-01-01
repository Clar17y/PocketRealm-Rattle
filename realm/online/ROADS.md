# Scenes on the road

An exploration or a journey can end with a short scene that asks for a decision. An injured bandit lies at the roadside,
and the player helps, takes the purse or walks on. Some choices cost something, some change a zone for a day, and some
come back later.

The original at `49b2bb4e` has no such scenes. A later version of it has them, by the rules on this page. They are rows of
the shared database, so every website shows the same ones, and a new scene needs no new server.

This page is the contract for every server that shares the database. "Server" and "the original" mean the same
as in [One world, several servers](SHARED.md).

## The tables

| Table | Content |
| --- | --- |
| `road_scenes` | The scenes. `place` is `explore` or `travel`, or `NULL` for both. `zones` names the wild zones where the scene can happen, and `[]` means all of them. With `after_scene` and `after_option` it only follows from this decision. `options` is a list, see [Options](#options) |
| `player_road_scenes` | One row for each player and scene: the zone and the time of the last meeting, how often they met, and the choice. A scene without a choice waits for it |
| `player_zone_effects` | What a choice changes in a zone for some hours, only for this player. `source` is the key of the scene |

Migrations of the later original make the three tables, write the scenes and add the trigger `leave_road_scene` on `players`,
which ends a scene when the player [leaves the zone](#who-meets-a-scene). For a database that it never migrates,
[road_scenes.sql](road_scenes.sql) makes the same tables and the same trigger. Never use that file where a migration still has to run.

The role of a server needs `SELECT` on all three, and `INSERT`, `UPDATE` and `DELETE` on the last two. Without the tables
or without these rights the Rattle server works as before, and nobody meets a scene. The trigger runs with the rights of its
owner, so a server without them still moves players.

## Who meets a scene

1. The chance is `1 - (1 - each) ^ turns`. `each` is one of two [shared numbers](NUMBERS.md): `EXPLORATION_CONSTANTS.SCENE_CHANCE_PER_TURN` after an exploration and `EXPLORATION_CONSTANTS.TRAVEL_SCENE_CHANCE_PER_TURN` after a journey. `turns` are those that the exploration plays, or the price of the journey, both without the guild tax.
2. At a chance of 0 the server draws nothing. The free way back to the last zone has no chance.
3. Nobody meets a scene after a defeat, or while the tutorial is at the steps 0 to 11.
4. A journey has its scene in the wild zone where it ends, or else in the one where it began. Between two towns there is none.
5. A scene waits until the player decides or leaves the zone. Until then there is no other one, and the next hit shows the same scene again.
6. Every change of `current_zone_id` leaves the zone: a journey, also the free way back, a teleport, a hearthstone, or a knockout that ends at home. The trigger then deletes the row, whichever server moved the player. So the scene counts as never met. Chance can bring it again, and one that follows from a decision comes first again.
7. After a journey into a town the scene belongs to the wild zone behind the player. It waits until the player leaves the town, so a server must not compare the two zones.
8. If no scene waits, a server takes the scenes that fit the place and the zone. Those that follow from a decision come before all others, and once for each decision. Of the others only those count that this player has met least often. One draw chooses among them, in the order of their keys.

Zones, monster families and resources have names here and no ids, because every season has its own copies of them.

## Options

| Field | Meaning |
| --- | --- |
| `key`, `label` | The name for the request and the text on the button |
| `cost` | `gold` and `turns`. They are paid in any case, and the guild tax comes on top of the turns |
| `needs` | A `skill` and its `level` |
| `later` | `true` if a later scene follows from this choice |
| `outcomes` | What can happen. Their `chance` is in percent and adds up to 100 |

An outcome has a `text` and any of these:

| Field | Meaning |
| --- | --- |
| `gold`, `turns` | What the player gets. Turns follow the rules of every other gift, also at a full bank |
| `health` | This share of the maximum, lost if it is negative. At least 1 point is left, so nobody is knocked out |
| `cache` | `true`: the loot of a hidden cache of this zone |
| `camp` | The family whose encounter site the player finds |
| `effect` | `title`, `type`, `value`, `hours` and perhaps a `family` or a `resource` |

1. An effect has the types of a world event, except `drop_rate_up` and `drop_rate_down`, because no server applies them.
2. It counts for this player and in this zone, wherever an event for everybody counts: exploring and its estimate, the road, fights, encounter sites and gathering. It multiplies with the events and with the effects of other scenes. The same scene in the same zone replaces its earlier effect.
3. A scene needs at least two options. One of them has neither a price nor a needed skill, because the scene waits for a choice.
4. A server leaves out a scene with a field or a value that it does not know, and writes its key into the log. So a new kind of outcome needs a new version of every server before the first scene uses it.

## Answers

| Request | Answer |
| --- | --- |
| `POST /api/v1/exploration/start`, `POST /api/v1/zones/travel` | As before. With a scene they have `roadScene` |
| `GET /api/v1/road-scenes/current` | `{"scene":SCENE}` with the one that waits, or `{"scene":null}` |
| `POST /api/v1/road-scenes/choose` with `{"sceneKey":KEY,"option":KEY}` | What the choice brought |

`SCENE` has `key`, `title`, `text`, `zone` with its id and name, and `options`. It shows the prices, all outcomes and their chances.
The `text` of an outcome is missing, and comes only with the answer to the choice.

That answer has `text`, `gold`, `turnsWon`, `health`, `cache`, `camp`, `effect`, `turns`, `tax` and `stateUpdates`, and perhaps
`questProgress` and `pendingLootSessionId`. `health` is the real change. In the lists of events the player's own effects stand
beside those of everybody and have `"personal":true`.

A choice is refused in this order:

| Refusal | Status | Reason |
| --- | ---: | --- |
| `ENCOUNTER_SITE_LOCKED`, `EXPEDITION_LOCKED` | 400 | The player is in an encounter site or a raid |
| `IS_RECOVERING`, `OVER_ENCUMBERED` | 400 | The player is knocked out or carries too much |
| `SCENE_IS_OVER` | 409 | This scene does not wait. The player has already chosen, or has left the zone |
| `INVALID_OPTION` | 400 | The scene has no such option |
| `INSUFFICIENT_LEVEL`, `INSUFFICIENT_GOLD`, `INSUFFICIENT_TURNS` | 400 | The player lacks the skill or cannot pay |

Everything that a choice changes is one transaction under the lock of the player. A refusal changes nothing. Two requests at the
same moment, also on two websites, pay once.

## The order of the draws

A server draws for the scene after all other draws of the exploration or the journey: first whether there is one, then which.
Later a choice draws the outcome, then the size and the monsters of a camp, then the family and the loot of a cache.

## Switching it on

Both chances are 0 in the original's table, so nobody meets a scene at first. Update every server of the world before you
raise them. A server from before this page does not apply the effects, so a player would lose them by changing the website.

```sql
UPDATE game_numbers SET value = 0.0002 WHERE key = 'EXPLORATION_CONSTANTS.SCENE_CHANCE_PER_TURN';
UPDATE game_numbers SET value = 0.0005 WHERE key = 'EXPLORATION_CONSTANTS.TRAVEL_SCENE_CHANCE_PER_TURN';
```

With these numbers an exploration of 2,500 turns brings a scene in 39% of all cases and a journey of 150 turns in 7%.
Both back at 0 end it within ten seconds. Scenes that wait can still be decided, and effects last until their time is over.

## How it is checked

- The later original recorded [a game with scenes](../../online/reference/later/README.md#what-the-scenes-show): explorations and journeys that meet them, every kind of outcome, nine refusals, scenes that a journey leaves behind, and two players in one zone under different effects. The Rattle server plays it again without a difference.
- [scenes.py](trial/scenes.py) plays on the Rattle server alone: without the tables, without one of the rights and without a chance, two choices at the same moment, every refusal and what it leaves as it was, every kind of outcome with its dice, effects wherever they count, every way out of the zone while a scene waits, and scenes that only a newer server understands.
- Tests of the rules try the chance, what makes a scene valid, and the choice among the scenes that fit. They have no proofs.
