# Combat service

Call on the caller's transaction with the player and bank held. No nested request or immediate delivery.
A database or data error aborts settlement. The caller commits messages only with the action.

- The first active plan supplies slots in ascending order. Without one use a single light attack.
  A broken main hand still chooses the attack skill. Only working equipment contributes bonuses.
  Without a weapon, take the requested skill or melee. Missing levels are one.
- Preparation uses projected resources, the player's allocation and unlocked actions, and carried potions
  only when the plan can drink. It can create an allocation. The combatant carries the filtered definitions.
- Guild bonuses round both damage endpoints and both defences. The log keeps every original entry and
  adds actor-relative fields for resolved choices, preserving null enemy pools and zero costs.
- Victory rolls each drop and quantity in database order. Equipment rolls all bonuses even for overflow.
  Existing stacks accept drops with a full bag. Create new stacks before individual items and return the
  distinct created and updated IDs separately. Store overflow once before awarding XP.
- The shares kernel apportions whole damage and resource costs in melee, ranged, magic order.
  At zero XP grant once to the fallback or sole contributor, never to several contributors.
  Apply the daily window separately to each grant. Then update the optional bestiary and the kill,
  family and optional prefix quests. Zone fights own their separate sighting update.
- Victory writes nothing to the guild. It returns the point and the contract counts as `dues`, and the action
  settles them as its last step.
- `loot` rolls the same drops alone. With `limited` false it never looks at the bag, as for bosses and expeditions.
- `defeat` draws once. It takes the gold and sets health and its clock, or starts the recovery. Stamina and mana
  stay as they are. Only with `home` does a knocked out player wake up in the home town, or in the starter zone
  without one. The caller counts the death, because a trip counts it together with its turns.
- `fresh` reads plan, allocation and potions again for the next round. Its actions also have those that the plan
  names without an unlock, unlike the combatant of a whole fight.
- Expanded consumable pools and single non-stackable drop quantities above 100,000 fail closed.
  The original allows unbounded allocation. Unsupported contribution values fail before any commit.

The unit cases cover XP, actor mapping, rounding and healing. The fighter trial exercises actual worker
transactions on the disposable tables. Its settle mode adds a victory with its dues, a changed plan, a full bag and
every end of a lost fight.

Battle, world and Arena use the same slot, unlock and equipment adapter. `gear` gives them the sums that the preparation
has read (`../hand`), also for a piece that the catalogue doesn't know. Critical chance and damage arrive exactly. All other
sums have to be whole numbers for the rules, so a fight cuts off a fraction and takes a sum below zero as zero. The original
fights with the exact sums, and the power rating of a scouted opponent uses them here too. Health is stricter: a sum with a
fraction, below zero or above 65,535 ends every action that reads the hero's health with 500 (`../pools`). The pieces of the
original have only whole and positive numbers for all of them, and `./online check` reports all others. Nothing limits the sum
of critical damage. With values near 65,535 on most pieces a hit can exceed the numbers that a duel stores, and the duel then
answers 500. A piece that breaks counts until the end of the action. A broken
main hand supplies only the kind of the weapon. A weapon can ask for more skill than the hero has. It then counts with the
real skill. Missing durability on both instance and template means the item does not wear out.
