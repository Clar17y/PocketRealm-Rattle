# Announced attacks

Every monster in a camp, an ambush or a practice fight tells one round ahead when its strong attack comes. Whoever counters or
wards it also takes the monster's next move away. A combat template can react to what is announced, and each of its steps can
choose whom to hit.

In the original at `49b2bb4e` only mini-bosses, raid monsters and world bosses announce a blow, and no template can react to it.
A later version of it has the rest. Its page [Announced Attacks][rules] is the contract for every server that shares the database:
the moves, what is announced, reactions, targets, tables, requests, answers and logs. This page says how the Rattle server joins in.
"Server" and "the original" mean the same as in [One world, several servers](SHARED.md).

## The two tables are the switch

| Table | Content |
| --- | --- |
| `combat_template_slot_aims` | Whom a step hits. A step without a row hits the weakest enemy |
| `combat_template_reactions` | The reactions of a template in their order, at most five |

A migration of the later original makes both. For a database that it never migrates, [template_parts.sql](template_parts.sql)
makes the same tables. Never use that file where the migration still has to run.

A server plays by the new rules as soon as both tables are there and its role may `SELECT`, `INSERT` and `DELETE` in both. Without
the tables, or if one of these rights is missing, it fights as before: the same moves, dice, answers and logs as the original at
`49b2bb4e`. It looks for the tables whenever it reads a template, until it has found them. So nobody has to restart it.

Until then it refuses a template with a reaction or a target with 400 `INVALID_INPUT` and changes nothing, because it has no place
for them. `GET /api/v1/templates/active` has no `reactions`, and by that the website knows that it must not offer them.

The [endless dungeon](parts/battle/CONTRACT.md#the-endless-dungeon) came after these rules. So its monsters announce their attacks in every
world, and only the reactions and the targets of a template wait for the tables.

A fight by hand that began before keeps the moves of its monsters to the end of the room. The next room, and every other fight,
follows the new rules. Reactions and targets count at once.

The same tables let a player pick moves and targets round by round in a camp. [Moves by hand](parts/battle/CONTRACT.md#moves-by-hand) says how.

Update every server of a world before you make the tables, or soon afterwards. [An earlier server](HOSTING.md#from-a-version-without-announced-attacks)
knows neither, so on its website monsters announce nothing and a template plays only its steps.

## The dice

A server draws one number more for each monster, for the move with which it starts. It does so before all other draws of the fight.
In a camp that is when the player enters the room, in the order of the room. Everything else draws the same words as before. Raids,
world bosses and duels draw nothing more.

## Where the rules are

| Part | Code |
| --- | --- |
| What a template does in the next round and whom it hits | [shared/plans](shared/plans/CONTRACT.md) |
| Reading templates with both tables | [shared/fighters/src/template.rt](shared/fighters/src/template.rt) |
| Camps and the dungeon | [parts/battle/siteplay/announced.rt](parts/battle/siteplay/announced.rt) |
| Single monsters on trips, in open fights and in practice | [shared/hand/tactics/announced.rt](shared/hand/tactics/announced.rt) |
| Raids | [shared/hand/raidfight/announced.rt](shared/hand/raidfight/announced.rt) |
| World bosses | [parts/rounds/src/boss_resolve.rt](parts/rounds/src/boss_resolve.rt) |
| Duels, where nobody announces anything | [shared/hand/pvp/reactions.rt](shared/hand/pvp/reactions.rt) |

The crates of the fights in `realm/` stay as they are, with their proofs. The build adds the new rules to the copies that this server
uses, and stops if the text that they replace is gone.

## How it is checked

- The later original recorded [a game with announced attacks](../../online/reference/later/README.md#what-the-announced-attacks-show):
  three rooms of a camp for each of four templates, some of them with moves by hand, fights with single monsters, trips, practice, a duel
  with a friend, the Arena, three raids and a world boss. The Rattle server plays it again without a difference.
- [The worked examples](shared/plans/examples/src/examples.json) of the contract. The later original writes them with its own code, and the
  tests of each kind of fight here play them.
- It also recorded [a visit to the dungeon](../../online/reference/later/README.md#what-the-dungeon-shows), with reactions of a plan and with
  one that changes in the middle of a fight. [dungeon.py](trial/dungeon.py) tries the same with and without the two tables.
- [announced.py](trial/announced.py) plays on the Rattle server alone: the tables come while it runs, each right is missing once, templates
  are saved, changed and refused, a reaction is tried at its threshold and one below, and a monster loses a move.
- [by_hand.py](trial/by_hand.py) tries the moves by hand: what counts as one, what it costs, and what a player can't pick.
- All recordings and trials that are older than these rules run without the two tables. So they still check the original's rules.

None of the new rules has a proof.

[rules]: https://github.com/Clar17y/PocketRealm/blob/11acde48c120cd06863487e961d810690eaa931a/docs/reference/announced-attacks.md
