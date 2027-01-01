# Progression and temporary bonuses

All operations use the caller's transaction. A write requires the player lock. Missing skills default
to level one for a level lookup. A grant needs an existing skill. The first skill-point lookup can
create the allocation. It looks before it writes, so a `View` can call it. The points carry the levels
they were counted from, and `points` counts again after a purchase without another read.
Buff lists use creation order. A charge decrements once and disappears at zero.
Premium requires both the account flag and an expiry strictly later than the transaction clock.
Build combat badges from the pre-consumption snapshot, including the last charge. The mutable
snapshot after consumption belongs to the next fight. Pass the loaded guild XP bonus to each
grant in a sequence so the guild is read just once.
A `Training` holds all grants of one action and saves each skill, the character and the scroll once. `grant_skill_xp` is a
training with one grant. `CombatBuffs::spend` counts the charges of a fight, and `save` writes all that are gone.

`Progression` has the level together with all nine attributes, because both make the maximum health. `Extra` are the three that
only the [later original](../../NUMBERS.md#what-attributes-give) knows. A reply always names the original's six, and one of the three
if players can put points into it or if it has some. Writing keeps to the same names.

Bootstrap and skill-point replies use the same four talent trees. Keep catalogue order within
each tree, put the first prerequisite before the second and omit absent gates, actions and
passives. Zone fights, exploration ambushes and crafting share the 15 ordered fields of `grant_json`.
Boss rewards store five XP fields and use `rawXp` for the amount before efficiency.

Pass stored skill and character levels along with their actual XP to progression. Reject levels outside
1 through 100 and XP, points, window or raw gains outside zero through one billion at the rule boundary.
The elapsed-time specification caps the age supplied to progression. The UTC hour comes from `tx.now`.
At twelve hours the daily count starts over and the saved reset time advances.

The daily count includes the gain after efficiency. Guild and shop boosts add at most half of that gain.
Recompute levels from actual totals, even for a seeded high level with zero XP. Only upward changes grant
points. Save the charge, skill and character together. A supplied guild bonus is a fraction. An absent
bonus for a guild member needs the guild modifiers service.

The pure adapter specifies elapsed time and guards the input domain. Queries, JSON conversion, binary64
conversion and persistence require integration tests.
