# What a hero fights with

The original server adds up the stored numbers of everything that a hero wears, once for each action, and fights with these
sums. It asks for the skill of a weapon only when a player puts it on (`equipmentService.ts:186`). The rules of the local
game know each piece by its number in their catalogue and ask for the skill in every fight. That catalogue has no numbers
for a family reward with bonuses of the forge, or for a piece that somebody added to the table of the templates.

- The rules stay as they are. Their fights take a mask and twelve numbers for the gear, and this service sends the sums
  through the same two values. `packed` fills them, with a mask that no catalogue has.
- `chosen`, `awarded`, `rewarded_maximum` and `rewarded` stand in for the rules of the same name. With sums they calculate
  as the original does and never ask for the skill. All other numbers go to the rules, so a room that was saved before
  this change can be fought to its end.
- `tactics` and `pvp` are the fights with monsters and between heroes, built once more from the files of the rules with
  these four in place of theirs. Contracts, proofs and tests are the same. The build stops when a replaced text is gone.
- The bits of the two critical numbers arrive unchanged, so no rounding is added. The rules take only whole numbers for all
  others, so the caller has cut off a fraction before (`../fighters`). A fraction of health has ended the action even earlier.
- Health of zero or above the maximum, a skill outside of 1 to 100 and attributes above their limit are still refused. The
  rules of the fights take no gear with attack, power or accuracy above 1,000 in a duel and 1,000,000 elsewhere.
- Luck and the slots of a bag do not count in a fight and are not sent. Bosses and expeditions read the sums themselves.

The unit cases cover the way of the sums and their bits, the real skill, an empty hand and the refusals that stay. The sums
of each piece of the catalogue give the same fighter as its number, also those of a family reward. The gear trial fights
with a blade above the skill, a reward with bonuses and a piece that the catalogue doesn't know. It does so in practice,
rooms, a zone and an ambush, and the people trials do so in a friendly duel and in the Arena.
