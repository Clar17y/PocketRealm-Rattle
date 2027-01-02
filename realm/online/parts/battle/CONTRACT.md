# Battle

Writes lock the player and turn bank rows that exist. Database faults can stop or restart
the action. A local SQL refusal can cancel just the rare-loot announcement.
Refusals that keep cleanup, allocation or lockout changes are marked for commit.
Live messages leave with the action. What an action owes to the guild is settled once, as the last step of `run`.
Refusals and losses without a room clear owe nothing. Clears count new kills for contracts but give no direct guild XP.

Wrong fields of a fight or a practice fight count after the activity: inside a site or an expedition the player hears
about that, and the lock on a site that is gone or lies in another zone is cleared. The list of sites is a plain read.
It retries as a write to save decay or delete a matching site with no living enemies.

## Fights

Open combat checks activity, recovery, encumbrance, HP, location and opponent before play.
Read the zone, family, mob, events, equipment and plan in the transaction. A zone whose exploration
tiers hold the JSON value null, as a town of a season does, has the ordinary tiers. Resolve through
tactics and render its journal without drawing more words. Charge the [price of a fight](../../NUMBERS.md#what-actions-cost) before settlement.
Settle potion use, wear, resources, loot, XP, sightings, quest progress, achievements and history.
After defeat use the escape result for remaining health, gold and recovery. The original takes
any gold lost and potions used. Carried gear stays, and a durability shield prevents wear.
For returning enemies, the adapter caps both regenerated HP and the stored maximum at 787 for combat.
The response and log show the capped `mobMaxHp`. The original has no such limit.
Only expedition bosses exceed 787 base HP in the seed. Players can fight expedition enemies by ID in `Forest Edge`.
Fresh enemies start at full health.
On an unprefixed victory a negative reward gives zero XP. History keeps the signed value in `baseXp`.
Prefixes and room roles still apply their minimum reward of one.
Victory deletes a returning enemy's wound only if the whole row still matches. After a loss, clear all wounds
for that player, creature and zone if the enemy has at least its newly rolled maximum HP. A fresh injury uses
the new prefix. Players see only their own combat logs. The `/fights` route requires an `encounter_site` summary.
History returns an empty page if the offset exceeds the signed 64-bit limit. Commit
2097ee21 reports a 500 from the original for oversized offsets.
Stored history keeps 16 significant digits for fractions, as the original driver does.
The immediate reply keeps full precision.

## Rooms

List sites after decay. Each filter keeps the first occurrence of each ID, then sorts by name.
Filters and results scan sites separately. Each scan fetches labels per surviving site.
Sites appear newest first with ties in database order. The `danger` sort then puts sites with more living enemies first.
Decay keeps slot order. The next enemy, the room preview and the party entering combat use role order
(ordinary, elite, mini-boss), then slot. So the website shows the enemies where they will stand. The original lists the preview
in slot order, and a later version of it like here. A target still names its original slot. After a chest grant the
locked site is deleted by player and site ID, even if decay changed its occupants.
Starting manual play resumes a stored room or snapshots its party,
equipment, guild combat bonuses, pools, supplies, the price of each enemy (`turnCost`) and what the
[attributes](../../NUMBERS.md#what-attributes-give) give then (`edge`). A room that an older version
has stored names no price and costs the original's 50 turns for each. Without `edge` it goes on by the original's rules.
Both modes use enemy stats from the table.
With the two tables of the [announced attacks](../../ANNOUNCED.md) the snapshot also draws the move with which each enemy begins (`start`).
Enemies without it keep the original's moves to the end of their room, and only a mini-boss announces its finishing blow. An older server
can go on with a room that has `start`, by the original's moves. It answers 500 while an enemy is staggered.
Apply the prefix, then zone events, then the role. A saved enemy keeps those values even if its template
or events change later. Refresh the plan each manual round. Automatic play keeps the
starting plan. A private snapshot expires 84 hours after the last save. Manual play
continues past round 1,000 while both sides live. All its rounds are one stored value,
and the server cannot read a value over 4 MiB. We estimate that this takes many hundreds of rounds. Further manual
rounds then fail. The player can finish with automatic play or abandon the site.
Only a terminal round charges turns. Automatic play first discards manual state and stops after at most 100 rounds.
The board serializes a player's rounds. In the original, two ongoing rounds can read the same Redis state.
The last save then wins. A terminal round deletes the session.
Both modes use `siteplay`. If enemies survive, only automatic play records fallen enemies.
A second hit has a line of its own after the first one, without a roll and without a cost. A sure blow that somebody dodges
has `glanced` beside its roll.
Each tick of a player's lasting attack names the skill that earned its damage, even on the last tick.
Enemy poison has no player skill.
An enemy left without a target after a knockout still names its move according to its damage type.
A manual double knockout counts as a clear even when the reply says `defeated`.
Settlement checks decay again before charging. A clear with new kills awards their XP and advances or grants a chest, which [the beaten monsters fill](../../shared/ground/CONTRACT.md#who-fills-a-chest).
If all defeated slots have decayed, the player still pays but gets no XP, progress or chest.

Overlapping automatic orders for one player and site pay at most once per server. The original can charge twice.
In `recovery`, `resolve-twice`, the original returns 500 for the first order and settles the second.
Here an automatic order waits behind a pending automatic order or manual round for the same player and site.
It then costs nothing and returns 404 if the site is gone or 409 if it remains.
The overlap check cannot prevent a second charge after a lost response.
A round without a manual session on any website returns 400. Alone it clears the lockout.
A terminal refusal can end the session at no cost.
If a login outlives its player, fresh entry returns 404. Alone, a manual start can still resume a saved fight.
Abandoning that site deletes the fight and reports zero sites. The original returns 500 on entry and abandonment
because it cannot update the missing player.

In a shared world any Rattle server can finish a fight by hand saved in PostgreSQL.
A round without a fight and a single abandonment clear only the lock of the named site.
A live fight of ours in the current room and zone blocks manual and automatic starts at another site with 409.
A fight that an original holds at another site does not.
Under the player lock, before a start can set the site again or a round can use the saved pools,
we check that the player is still locked into that site. If the lock has gone or changed, we forget
the displaced fight and return 400 `NO_COMBAT_SESSION` without changing pools, turns or the new lock.
If the room alone has changed, `start-room` can begin the next one.

An original keeps a separate fight in Redis under `encounter-combat:PLAYER:SITE`. Before a manual start or
round we ask for that key. With no fight of our own in that room a live key gives 409 `COMBAT_SESSION_ELSEWHERE`.
Automatic play checks under the player lock (up to 500 ms), refuses a live key with 409 and an unanswered
check with 503 `COMBAT_SESSION_UNAVAILABLE`. After a successful terminal round or single-site abandonment
we ask Redis once to delete the fight, only after confirmed commit. Redis compares the byte length
and the first and last 2,000 bytes with those read before the transaction. A change confined to the
middle that preserves the length can go unnoticed.
An unknown commit or a missed deletion can leave the fight there until expiry. We never queue a blind deletion.
An original cannot see our fights. A site that has gone
while the player is still locked into it ends the fight only in its last round, as in the original (recording `rooms`, `gone-round-1`).
If two fights in one room end one after the other, the second one finds the room gone or its enemies dead, and nobody pays for it
again. Only if both end in the same moment can an original pay twice, because it changes the site without a condition.
Two of its own requests can do that too. [PocketRealm's newer server](../../SHARED.md#pocketrealms-newer-server) refuses the
second one with 409 `ENCOUNTER_SITE_UNAVAILABLE`. If Redis is away, no other fight is seen.
Then `start-room` can begin a second fight. A round without a fight here gets 503 `COMBAT_SESSION_UNAVAILABLE`, as in the original.
Nothing is saved, and the player stays locked into the site. A fight that began here goes on.
`trial/beside.py` tries this with a small Redis.

The original gives up with 409 `TURN_STATE_CHANGED` when somebody else changes the turn bank at each of its
attempts to settle the last round. Here the bank is held, so the other one waits and the room is settled
(recording `rooms`, `concurrent-round-3` and `concurrent-check`).

## Moves by hand

With both tables of the [announced attacks](../../ANNOUNCED.md#the-two-tables-are-the-switch) a room follows a later version of the
original. In each round the player can pick a move or a target, or leave it to the template. Its page [Rounds by Hand][rounds] is the contract
for every server: what makes a fight one by hand, what that costs, requests, answers and refusals. What it changes here:

- A new room stores a `course`: whether the player has decided anything, the steps and reactions of the template in the last round, and
  what was announced for the first one. Its stored rounds are those of automatic play. It goes by the rules of automatic play too,
  so fallen enemies stay down after a defeat and the enemies win after 100 rounds.
- A room without a `course` goes on as above to its end, whatever tables come. Nobody can pick a move there.
- Automatic play takes our open fight out of the table and plays the rest. It answers with all rounds. The same statement looks, like
  `start-room`, whether the player has left the site or cleared this room elsewhere. Then that fight is dropped and the next room begins.
- A manual start stores all potions of the bag, and not only those that the plan drinks.
- The reply names the next move of the template by the same code that then plays it. An action of the player becomes a plan of one step for
  that round.

`trial/by_hand.py` tries each of these, and the later original has recorded
[three camps](../../../../online/reference/later/README.md#what-the-announced-attacks-show) with moves by hand.

[rounds]: https://github.com/Clar17y/PocketRealm/blob/16803c940ce66e98469706b6fc670f4d9bcc2714/docs/reference/rounds-by-hand.md

## The endless dungeon

`/api/v1/dungeon` follows the [rules of a later original](https://github.com/Clar17y/PocketRealm/blob/main/docs/reference/endless-dungeon.md).
`dungeonExamples.json` is a copy of the examples beside that original's engine, and the tests of `numbers.rt` go through all of them.
All servers share the tables `dungeon_floors`, `dungeon_runs` and `dungeon_records`. The original makes them. Without that original
run [dungeon.sql](../../trial/dungeon.sql) once. Nothing checks them at the start, so only the dungeon fails without them.

A floor is a room with a `course`, which runs through the same code as [moves by hand](#moves-by-hand) in a camp. So a double knockout
clears the floor, and after 100 rounds the monsters have won. The bonuses of the run change the hero before the fight, after the
bonuses of the guild, and the rounds know nothing about them. HP, stamina and mana of the run stay in the dungeon. Potions come
from the backpack, which is read again at every request. As in a world raid, one with an amount that the rules don't know stays
there. `nextAction` names what the round will play, also if a potion is no use or the plan reacts.

The monsters [announce their strong attacks](../../ANNOUNCED.md) in every world, also without the two tables for reactions and targets.
There no plan has any, and the rest is the same. The first numbers that a fight draws are the moves with which the monsters
start, in the order of the floor. `telegraphs` of a fight and of its rounds name what was announced before the first one. Everything later is in
the log of the round before. A move of the player takes the place of the whole plan, so nothing reacts in that round. A target
alone leaves the reactions.

A fight keeps what the plan does, without the IDs of its parts. Another plan after the first round counts like a move by hand.
Otherwise somebody could write a new one before every round and still be paid for a plan. The same one saved again is no
other one, and a look at the fight keeps nothing. So whoever puts the old plan back before the next round has changed nothing.
As in a room, it also keeps what the [attributes](../../NUMBERS.md#what-attributes-give) gave at its start. Between two floors the numbers of
that moment count.

The fight by hand is in `dungeon_runs.fight` with `"server": "rattle"`, and only this form is read here. A fight of another server is
shown without its rounds, can't go on here (409 `DUNGEON_FIGHT_ELSEWHERE`) and can be left. So it is with a fight of an older
version that kept it in another form, because unlike the fight in a room it never expires. Turns are paid when a fight begins.
Its hits wear the gear when it ends or the player leaves it. Only a fight of another server that is left here doesn't, because
nobody here knows its hits.

Every request that changes a run checks and raises its `step`. Of two requests of one player at the same moment the second gets
409 `DUNGEON_CHANGED`, here already because it waits behind the first one. Two that come through different servers meet
at the player's row.

The history keeps every decided fight with the source `dungeon_floor`. An unknown source is refused with a list that names it too.

The monsters of a cleared floor drop what their rows in `drop_tables` name, one monster after the other and its rows in the order of
their IDs. So the same dice find the same on every server. These monsters belong to the permanent realm, and a player of a season gets
the season's items of the same names. `boss` is an older name of the role `mini_boss`, and the live database still has it.

What a run leaves behind goes through the same steps as a chest. Loot without room waits in `rattle.pending_loot`, saved
together with the end of the run. A monster that the roster doesn't know fails here, as in the rooms. The player can still leave.
In a world without any ordinary monster 503 `DUNGEON_EMPTY` saves nothing of the request, also of one that has won a fight.

## Plans and practice

The first template is active. After field validation, check the creation limit or edit
ownership before checking each action and alternative for availability.
A place above 2147483647 is refused last, with 400 `INVALID_INPUT`. The original fails to write it and answers 500.
Both servers return 400 for an action ID inherited from JavaScript's `Object.prototype`, such as `constructor`.
This server reports `UNKNOWN_ACTION`. The original reports `ACTION_UNAVAILABLE`.
Replacement edits delete old slots together. A player can only edit or activate their own plans
and cannot delete their active plan. Without a plan use a light attack.
The targets of the steps and the reactions are in [two tables of their own](../../ANNOUNCED.md#the-two-tables-are-the-switch). New steps bring
their own targets and leave the reactions alone. A list of reactions replaces the old ones. Actions of reactions are checked after those of
the steps. Without the tables answers have neither, and a request with a reaction or a target gets 400 `INVALID_INPUT` before the first write.

Town training checks cooldown and bestiary first. At zero HP it returns 400 `NO_HP` without starting a cooldown.
The original lets the player act at zero HP, which the combat kernel cannot do.
If a seen prefix is unknown, practice and initial room snapshots use the base creature's name and stats.
Site labels can still show the stored prefix.
With positive HP training plays the current plan without carried potions or guild
bonuses. The 60 second cooldown starts after the fight, so time spent preparing it does not shorten the wait.
In a shared world it also counts in Redis under `training:cooldown:PLAYER`, as in the original. The longer of the two waits
counts, and without Redis only our own. `trial/shared_world.py practice` checks it.
Training never pays turns, grants XP or persists wounds.

## Integration and limits

Startup installs `rattle.cooldowns` for practice and checks `rattle.room_fights`.
It adds missing indexes on `encounter_sites(source_log_id)` and `player_equipment(item_id)`.
Rooms admit up to five living enemies. Admin sites can draw eligible members of one family across zones.
Ordinary monsters use their home zone's roster entries for identity. Unlisted ordinary monsters fail lookup.
Expedition monsters use roster entry `0` with their own stats. Room sessions saved before enemy stats were
included keep the catalogue values and event marks they started with.
The kernel must support the gear, effects and consumables.
The log of a room names the shortage behind an exhausted action and what a potion without healing does.
If a blow misses, each enemy that it jumps to has its ID in `targetMobId`, like the first target. Several enemies can have
the same name. The original leaves the ID out, and a later version has it. It is stored with the fight and with its history.
A room that an older server has stored keeps its first rounds without it, and an older server can go on with a room that has it.
In ordinary combat the defence scroll is applied
after the guild bonus rounds. The kernel shares one multiplier for physical and magical defence. While
a scroll raises armour this can also raise magical defence, unlike the original. Practice has no scrolls.

In interruptions the fixture puts an invalid list in Redis. Room sessions here use PostgreSQL.
The first start can allocate skills, the round can advance and the next start resumes that round.

In rechecks, abandon-in-progress starts auto-resolution before abandonment. Holding the player
through settlement lets the first command finish and pay once. In the recording the concurrent
abandonment lands between site reads and resolution returns 409.
