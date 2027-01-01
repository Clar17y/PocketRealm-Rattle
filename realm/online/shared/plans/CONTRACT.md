# What a template does (`onlineplans`)

What a hero does in the next round and whom it hits: the step of the template, or the first of its reactions that applies.
The rules are in the contract for all servers: [Reactions][reactions], [Whom a move hits][aims] and
[A potion that can't be drunk][potions]. Every kind of fight asks this package, so a template does the same everywhere.

- `Wits` is what a template has besides its steps: the aim of each step, and the reactions. `simple()` has neither. Then the step of
  the round comes as from `tactics::pick`, and hits the weakest enemy.
- `Sight` is what the hero sees: the enemies that still stand, in their order, what they have announced for this round, and the one that
  the player points at. `Warning::damage` is `None` for a move that does no damage to this hero.
- `Me` is the hero before the move. `potions` has a bit for each drink that would do something now. A `bound` hero can't react.
- `decide` gives the move for a round counted from one. A step that is too expensive comes back as it is, and the fight then defends and
  names the reason, as before. `Choice::refused` is a potion that can't be drunk while there is nothing else to do. What that costs
  depends on the kind of fight.
- `target` picks the enemy for an aim. `expected` is the damage that a warning tells.

Nothing here draws a number or changes a fight. Each kind of fight fills in what it knows, and plays the choice by its own rules:

| Fight | Code |
| --- | --- |
| Rooms of a camp | [siteplay/announced.rt](../../parts/battle/siteplay/announced.rt) |
| Single monsters | [tactics/announced.rt](../hand/tactics/announced.rt) |
| Raids | [raidfight/announced.rt](../hand/raidfight/announced.rt) |
| World bosses | [boss_resolve.rt](../../parts/rounds/src/boss_resolve.rt) |
| Duels | [pvp/reactions.rt](../hand/pvp/reactions.rt) |

## The worked examples

[examples.json](examples/src/examples.json) is a copy of `apps/api/src/services/announcedAttacksExamples.json` of PocketRealm, which its own
tests write. [The contract][examples] explains the lists. The tests here play `choices` and `expectedDamage`, and those of the fights play
the others. To take over newer rules, copy the file again. Whatever differs then fails by the name of its example.

Nothing here has a proof.

[reactions]: https://github.com/Clar17y/PocketRealm/blob/11acde48c120cd06863487e961d810690eaa931a/docs/reference/announced-attacks.md#reactions
[aims]: https://github.com/Clar17y/PocketRealm/blob/11acde48c120cd06863487e961d810690eaa931a/docs/reference/announced-attacks.md#whom-a-move-hits
[potions]: https://github.com/Clar17y/PocketRealm/blob/11acde48c120cd06863487e961d810690eaa931a/docs/reference/announced-attacks.md#a-potion-that-cant-be-drunk
[examples]: https://github.com/Clar17y/PocketRealm/blob/11acde48c120cd06863487e961d810690eaa931a/docs/reference/announced-attacks.md#the-examples
