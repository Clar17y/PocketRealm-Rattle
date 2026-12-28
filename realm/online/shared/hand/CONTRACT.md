# The weapon in the hand

The original server asks for the skill of a weapon only when a player puts it on (`equipmentService.ts:186`). After that it
fights with the skill that is there, even when the desk has taken levels away or an old database holds such a hero.
The rules of the local game ask in every fight. They stay as they are, and this service goes around that one question.

- `chosen` and `rewarded` ask the rules first. Only when these refuse the level of the weapon do they ask again with enough
  skill, and take attack and accuracy from the real one. Every other refusal stays.
- `tactics` and `pvp` are the fights with monsters and between heroes, built once more from the files of the rules with
  this check in place of theirs. Contracts, proofs and tests are the same. The build stops when the replaced text is gone.
- A room takes the values of its hero from here. Bosses and expeditions never ask for the skill.

The unit cases cover the real skill, a broken weapon and the refusals that stay. The gear trial fights with such a blade in
practice, rooms, a zone and an ambush, the people trials in a friendly duel and in the Arena.
