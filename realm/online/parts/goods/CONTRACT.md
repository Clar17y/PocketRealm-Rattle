# Goods

The 28 addresses in `handles` use the authenticated player's ID. The app checks the administrator against the account
row before dispatch. The two administrator actions list templates and grant items to that same player. A grant records
one audit entry, including when the grant adds to an existing stack.

## Inventory and trade

- A page reads carried items, slots, capacity and material totals from a single snapshot. Equipment initialization
  creates missing slots. Equipping checks recovery, ownership, type, slot, quantity and the relevant level in that order,
  and then the points of [gear that asks for an attribute](../../NUMBERS.md#gear-that-asks-for-an-attribute).
  A refused equip leaves missing slots absent. The original initializes them before checking the piece.
  When a piece replaces another, the update includes both pieces.
- With all twelve slots present, the equipment page reads a snapshot without locking the player or writing a receipt.
  If slots are missing it retries as a write, fills the gaps and saves one receipt.
- The equipment page and equipped repair order slots by `ctid`, the row's physical location at query time.
  The original specifies no order for either query.
  Updates can move a slot, so this is not a fixed display order.
- A partial stash transfer leaves the old identity on the remainder. A full transfer keeps the identity unless it merges.
  Batch withdrawal counts new stacks against free slots and can merge into a carried stack even when full.
  Withdrawal responses only expose items owned by the requesting player. This closes a gap in the original batch read,
  which looked up every supplied ID after skipping foreign items during the move.
- Sales check town access, ownership and eligibility. Equipment in use, soulbound pieces and stashed pieces earn no
  gold. A paid repair takes one draw per damaged piece and uses `kit::decay`. A new maximum of zero destroys the piece
  and clears its slot. The single repair applies the guild reduction. Both repairs debit the quoted price directly.
  Neither pays tax, changes guild contributions nor renews membership activity.
- Vex uses the six kernel offers, prices and listing rules. It matches targets against actual templates and resolves
  seasonal templates before permanent templates. Purchases check targets and duplicate augments where applicable,
  then gold and ingredients. Listings report shortages of gold or ingredients before target problems.
  Gold, consumption, creation or transformation, reinforcement and stones use the same transaction.
- A pending session is scoped to the player. A claim takes it once and creates the selected pieces in selection order
  up to capacity. As in the original, a successful claim ends the session even if some pieces were skipped.

## Workshop

The activity lockout runs first. Stale site cleanup survives subsequent domain refusals. Recovery blocks crafting and
forging. Over-encumbrance blocks crafting. All five actions check the current facility. Wrong fields are handled by the app.

- Craft checks skill, recipe level, discovery, materials and output space before spending. The capacity check precedes
  freeing any input slot. Stacked results merge in the backpack. Independent pieces roll in order against the template
  from the database. The `craft` kernel consumes the initial critical roll and any discarded pair, then rolls the stored
  bonus. Only reported draws advance the request stream. A crafting scroll loses one use per action.
- Equipment rolls and their XP use the guild bonuses from before tax. A stack first needs the bonuses
  for XP after tax. A returning member qualifies if the treasury has room for at least one turn
  of the craft's tax when the worker estimates the bonus. Another payment can fill it before settlement.
  This matches the original with an empty cache at the start and the same bonuses cached through the craft.
  Earlier actions can leave [cached bonuses](../../shared/tax/CONTRACT.md#bonuses-and-roles) in the original.
- The same write covers item changes, XP, quest and achievement counters, activity log and any announcements.
  The guild receives two XP per crafted unit. Contract counts retain the order of quest events.
- A forge sacrifice is distinct, owned, unequipped, unstacked and of equal rarity. Upgrades require the same type.
  Rerolls require the same template. An upgrade spends luck even on failure. Protection preserves the target and loses
  one charge only on failure. A success adds one roll to the old stats. A reroll replaces all bonus stats.
- Salvage skips ineligible pieces in a batch. A single request reports the first invalid condition. Refunds use 60%
  rounded down per ingredient, or one of the largest ingredient if all would round to zero. A batch aggregates the
  refunds by template and destination and spends once. Each refund returns to the storage location of its input.
  For two recipes with the same result template, batch salvage uses the first recipe for both materials and price.
  The original can mix the two. The original seed has 196 recipes with 196 distinct result templates.
- Crafting, forging and salvage use `onlinetax::spend`. Zero cost reads the bank without changing it. Each action
  calls `onlinesettle::settle` last. The board and receipt cover the player's whole write and any late guild credit.

## Checks and comparison boundaries

`src/rules.rt` bounds the ten crafting stats at one million each and specifies repair prices and decay bounds.
The cap applies only to the roll. Template reads, SQL ordering, messages and the contents of
transactional responses are checked with the database trials and the reference replay. The proofs do not establish
equivalence of SQL or JSON to the original server.

The database client refuses a query result over 16 MiB or 100,000 rows. An unbounded stash listing or
a list of individual items can exceed either limit. Such a request fails instead of returning a partial list.

Within one process, requests for one player run in sequence. In `baglimits` the later use,
repair or gathering request sees the first result. This also changes later HP and potion totals. In `craftlimits` a second attempt to spend the same sacrifice
finds it missing, and a second salvage finds no eligible piece. Either request may acquire the player first.
These races differ from the original's optimistic conflicts.

Zone fights list each potion's round and gain in `potionsConsumed`. Stamina and mana gains are rounded.
In encounter rooms these potions leave no healing entry. Battle calls `onlinebag::deduct_potions` to deduct
available doses from carried stacks by template ID.

The activity log rounds fractions, including forge rolls, to 16 significant digits. The forge applies the same
rounding to stored item bonuses. Its response retains full precision. Vex skips this rounding for boss stones.

The order of slots in `GET /player/equipment` matches the recorded responses.
Inventory updates read item rows before fetching templates so a template join cannot reverse the list.
A batch salvage lists its pieces in the order of the table, too. The original asks for no order there.
Item template searches treat percent and underscore literally, even when a pattern could match more names.
In recovery/repair-outfit-twice the second request waits for the first debit and sees repaired equipment.
It can succeed with no further repair where the original returns 409 ITEM_STATE_CHANGED.

In `closed`, `bad-loot` tries to claim a malformed Redis entry. The original restores it after validation fails.
`bad-loot-restored` retries the same claim. The private database has no matching session, so both attempts
report expired loot without granting an item.
