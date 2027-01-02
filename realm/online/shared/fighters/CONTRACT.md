# Combat service

Call on the caller's transaction with the player and bank held. No nested request or immediate delivery.
A database or data error aborts settlement. The caller commits messages only with the action.

- The first active plan supplies slots in ascending order. Without one use a single light attack.
  `Template` also has the targets of the slots and the reactions. `wits` is `None` without [the two tables](../../ANNOUNCED.md#the-two-tables-are-the-switch)
  that hold them, and then a fight goes by the original's rules. `has_parts` looks for them until they are there. That is one more
  statement whenever a template is read, and after that none.
  A broken main hand still chooses the attack skill. Only working equipment contributes bonuses.
  Without a weapon, preparation reports the requested skill or melee. Missing levels are one.
  Unarmed attacks that scale with the weapon use the best skill in direct combat and melee in rooms.
- Preparation uses projected resources, the player's allocation and unlocked actions, and carried potions
  only when the plan can drink. It can create an allocation. The combatant carries the filtered definitions.
- Guild bonuses round both damage endpoints and both defences. The log keeps every original entry and
  adds actor-relative fields for resolved choices, preserving null enemy pools and zero costs.
- Victory rolls positive drop chances in `ctid` order. Only successes get a quantity roll.
  Equipment rolls all its [bonuses](../../GEAR.md) even for overflow.
  Existing stacks accept drops with a full bag. Create stacks before individual items. A stack can be both
  created and updated. The bag lists it only as new in the reply. Store overflow once before awarding XP.
  If a bag holds two stacks of one template, the drops of an action all go to one of them, and nobody says to which.
- `shares` splits XP among melee, ranged and magic. The weight is twice the damage plus the resource cost.
  At zero XP grant once to the fallback or sole contributor, never to several contributors.
  Apply the daily window to each grant. Then update the optional bestiary and `kill_count` quests.
  A prefix also counts for `kill_prefix`. Zone fights update sightings separately.
- Victory returns 1 guild XP and the `kill_count` and `kill_family` contract counts in `dues`.
  The action settles them last.
- A `Hunt` keeps the fights of one action in memory: worn pieces, stacks, free places, XP, scrolls, sightings and quests.
  It reads each row once, when a fight first needs it, and `save` writes each changed row once, in the order of the last
  changes. Draws, answers and rows are those of single fights. Lists that the original leaves without an order, such as the
  backpack, can still come in another one, because PostgreSQL chooses the place of each new version of a row.
  Nothing else may write these rows between the first fight and `save`. The caller saves `Hunt::quests`, because its own
  steps count for them too. Overflow is stored right away. `victory` is a hunt with a single fight.
- `Hunt::ahead`, `prepare_ahead` and `potions_ahead` only name questions, so that they
  [travel together](../../works/CONTRACT.md#packets-of-an-action). Leaving one out costs a wait and changes nothing else.
- Bosses and expeditions call `loot` with `limited` false. It skips the bag limit but still adds to carried stacks.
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

Battle, world and Arena share the slot, unlock and equipment adapter. `gear` passes equipment totals to `../hand`
even for items outside the catalogue. It preserves critical chance and damage. It truncates the other totals
and replaces negative values with zero. The original uses unrounded totals, as does this server's scouting power rating.
`prepare` takes the gear from the health that `../pools` read. Somebody can change the values of a worn item at any moment, and
the gear of a second reading might not fit this maximum health.
When `../pools` calculates HP, the gear health total must be an integer from 0 to 65,535 or the request returns 500.
Reading stored HP alone skips this check. `./online check` tests template and bonus values separately.
It accepts zero and allows fractions only for `critChance` and `critDamage`. It limits each `attack`, `rangedPower`,
`magicPower` and `accuracy` value to 1,000 and every other value, including `critDamage`, to 65,535. It also adds up
what a hero wears, broken pieces included, and reports over 1,000 of any of these four or over 65,535 health.
A challenge returns 500 if quest tracking receives over 2,147,483,647 damage from one fighter.
Spars skip this step.
A break leaves prepared combat bonuses intact. Room defeat uses maximum HP recalculated
after wear. A broken main hand supplies only the weapon type.
A weapon uses the hero's actual skill even below its requirement.
Wear requires a maximum durability on the template. It supplies the maximum if the item lacks one.
Missing current durability defaults to the item's maximum.

`equipped` packs a main hand and the equipment totals without loading the live pools.
Both ordinary preparation and read-only duels use this conversion.
