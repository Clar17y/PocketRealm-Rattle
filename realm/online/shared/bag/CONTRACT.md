# Inventory service

All operations use the caller's transaction. The caller holds the player for writes.

- Count one slot per distinct carried stackable template and one per carried non-stackable row, excluding equipped
  rows. Start with 24 slots. Add belt slots and eight for active premium. A backpack above
  tier zero adds eight per tier and two per rarity rank.
  The inventory kernel receives bounded inputs. Any excess tier or belt slots are added with checked arithmetic.
  Available space is the saturating difference specified in `src/rules.rt`. Equal usage and capacity is full.
  Only strictly greater usage is over-encumbered.
- Stack grants merge in the chosen storage location and check the new quantity before writing. Ingredient consumption
  locks all matching stacks across both locations in creation time and bytewise ID order. The inventory kernel plans
  whole deletions and the single partial remainder. A shortage writes nothing. Potion consumption uses the same order
  on carried stacks only and deducts up to the recorded number of doses.
- Material totals cover all owned rows. Joined reads share one column layout and decoder with the goods routes.
  Partial updates include only requested fields. Loot merges deduplicate IDs and prefer new IDs over updated IDs.
- Resolve missing loot names together. Keep every drop in its original position, including repeated templates,
  and preserve nonempty names. Missing templates give a null item name. A site material uses its template ID
  as the fallback instead.
- Overflow merges entries without bonus stats or maximum durability by template and rarity. An opaque session is
  scoped to its owner and expires after 600 seconds. Startup installs the private table before any claims.
  Reading leaves the session intact. Taking deletes and returns one unexpired session in the caller's transaction.
  A rollback restores it. Expired sessions are invisible. Physical removal is a maintenance concern.
- `bonus` rolls the [bonuses of a rarity](../../GEAR.md) for a piece that may already have some, and `add_stats` puts both together.
  Each bonus takes two draws. A piece whose slot has no bonuses takes none.
- `keep` turns a rolled drop into an item, right after the fight or from a session. It rounds fractional bonus
  values to 16 significant digits before saving the item. Pending loot keeps the full precision.

- A `Haul` holds new items and growing stacks until one write per row, in the order of the last changes.

The database trial in `parts/goods/trials` exercises these services. `trial/goods.py` checks persisted values,
competing requests and recovery when the connection is cut during commit.
