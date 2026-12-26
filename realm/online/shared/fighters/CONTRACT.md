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
  Apply the daily window separately to each grant. Then update optional bestiary, guild XP, and
  kill, family and optional prefix progress. Zone fights own their separate sighting update.
- Expanded consumable pools and single non-stackable drop quantities above 100,000 fail closed.
  The original allows unbounded allocation. Unsupported contribution values fail before any commit.

The unit cases cover XP, actor mapping, rounding and healing. The fighter trial exercises actual worker
transactions on the disposable tables. Its settle mode additionally requires inventory, guild and progress services.
