# Raids for one player

A guild raid needs several members of one guild. Since January 2027 the TypeScript server also has raids that one player fights with
hired companions, and this server has the same ones. They share their rows, so a raid can begin on one website and go on at another.
This page is the contract for every server that shares the database, like the one for a [shared world](SHARED.md).

## The two tables

`companions` holds who can be hired, and `companion_raids` every raid with its rooms, its party and its log. A migration of the
TypeScript server creates both. For a database that no such server migrates, [companions.sql](companions.sql) makes the same tables.
Never use that file where the migration still has to run, and [repeat the `GRANT` commands](HOSTING.md#roles-and-tables) after either of them.

A server without the tables answers all four addresses with 404 `NOT_FOUND` and `Raid not found`. Everything else works, and the
raids are there as soon as the tables are. No server needs a restart, also not when somebody changes the price or the strength of a companion.

## Rules

1. There are the four raids of the first tier, with the rooms, the monsters and the [strength](NUMBERS.md#monsters-of-a-raid) that a guild finds there.
2. A start costs the gold of the companions and the turns of a sign-up (`EXPEDITION_CONSTANTS.SIGNUP_TURN_COST`). It needs the level of the first tier, and nobody can start while recovering or during another raid of this kind.
3. Nobody has to hire anybody, and four different companions are the most.
4. Everybody begins at full health, stamina and mana.
5. The fight is the one of a guild raid, with the bonuses of the [raid sets](NUMBERS.md#bonuses-of-a-raid-set). But nothing is kept for a whole room: each order reads the gear, the plan and the potions of the player and the numbers of the companions again. A companion whose row has gone stays behind and can't hold a room alone.
6. An order plays one round or the rest of the room. It can name one enemy for everybody and one member for all heals, and both count for this order only.
7. An order names the raid, attempt, room and round that the player has seen, and whoever gives up names the raid. If that is not where the player stands by then, the answer is 409 `CONCURRENT_MODIFICATION` and nothing happens. So an order that arrives twice is fought once, and an old page never touches a newer raid.
8. A room is lost when nobody stands any more, or after 100 rounds. It begins again with its monsters and the whole party at full strength. The third lost room of a raid ends it, and so does giving up.
9. After a won room everybody gets up and gets back 20 percent of the health and 30 percent of the stamina and the mana. The next slot of each plan goes on where the last room ended.
10. A won room pays a quarter of what a guild gets for it, because one player has four raids a week and a member of a guild has one. A guild gets the tokens of the first tier, a quarter more if one order fought the whole room from its first round, and for the last room also what all rooms together are worth without that extra. The pay of each room is a whole number, and half a token counts as one.
11. Whoever has won a room can begin the same raid again a week after its start. Without a won room it stays open.
12. Every fallen monster counts in the raid bestiary of the player, also those that a boss called and that fell within the same order. There is no experience, no loot and no share for a guild.
13. The row keeps the rounds of the current room. Until the first round of a new room these are the ones of the last room, and a raid that is over keeps none.

## Two websites at once

A change locks the player before it touches the raid. The TypeScript server works a fight out before it locks, and gives a raid up
without the lock. So every save of a fight names what it has seen: the raid is still in progress, with the same attempt, room and round.
If not, the TypeScript server answers 409, and this server begins again with what it finds.

Both servers draw the same dice from the same seed. An answer shows every hit roll in full, but the saved log of the TypeScript server
keeps fewer digits of it, and this server saves the same ones.

## How it is checked

- The TypeScript server has played [five raids](../../online/reference/later/README.md#what-the-raids-for-one-player-show), and every other server must give the same answers and the same rows.
- [`companions`](../../online/together/scenarios/companions.mjs) plays one raid on two servers in turns and sends the same order to both in the same moment.
- [companions.py](trial/companions.py) tries a world without the tables, two orders at once, an order from an old page, a connection that breaks at `COMMIT`, a companion whose row has gone, and the end of a season.
- The [tests of the fight](shared/hand/raidfight/solo_tests.rt) resume a room in the middle.
