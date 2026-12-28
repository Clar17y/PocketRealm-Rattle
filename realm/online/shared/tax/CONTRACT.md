# Guild tax, debits, bonuses and membership (`onlinetax`)

All functions use the caller's transaction. Rates are percentages, bonuses are fractions. This service writes no guild,
member or contract row. It says what an action owes, and `onlinesettle` writes that as the last step of the action.

## Tax

- `rate` reads the rate and the ID of the player's guild. Without a guild, or at zero percent, there is neither.
- `inflated_cost` is the gross debit for a net cost, rounded up. `effective_turns` is the net part of an offer, rounded
  down. Both come from the proved crate `guildworks`.
- `assess(rate, turns)` calculates the tax on a gross debit, rounded down. It asks nothing and writes nothing.
- `spend(tx, player, base)` inflates the cost, debits the bank and returns the assessed tax with both balances. A cost of
  zero only reads the bank and owes nothing. A missing bank or too few turns are refusals without a change.
- `info` is the field `tax` of an answer, or null without a tax. It shows the whole tax, also if the treasury is full.

The caller puts the tax into `onlinesettle::Dues` and settles after the pools, the bank and the log. A tax that nobody
settles is lost, so every `spend` and every `assess` with a debit needs its `settle`.

```rust
pub fn rate(tx: &mut Tx<'_>, player: &str) -> Work<Rate>
pub fn assess(rate: Rate, turns: u32) -> Tax
pub fn spend(tx: &mut Tx<'_>, player: &str, base: u32) -> Work<Result<Spend, api::Refusal>>
```

## Order of the rows

`spend` changes the turn bank and nothing else. `add_log` adds one row to the guild log at once. All other functions only
read. The bank belongs to a player whom the worker has already locked. No function here locks a guild.

## Bonuses and roles

- `modifiers` gives nothing to a member who was inactive for 48 hours. Upgrades that run now count with 10 percent for
  each active member, up to 100 percent. Of the finished projects, the best perk for each effect is added. The highest
  open tier of the specialization comes on top.
- `modifiers_after` gives the bonuses that count once the tax of this action is paid. A member who returns is active from
  the moment at which the treasury takes something from him. A stack of crafted goods earns its experience with these.
- Both read the tables for every action. The original remembers the bonuses of a player for up to 90 seconds. There somebody
  who has left the guild, was removed or whose guild is gone still travels and fights with them for that time. A member who
  returns after 48 hours still goes without them, although the first tax has made him active again. And the fighters whom
  the administrator hires for an expedition don't raise the bonuses of the others yet.
- `require_role` returns the member and the guild, or the refusal of the original for a player without a guild or with a
  lower role.

A rate outside of 0 to 99, a missing number or a cost above 32 bits is `Fault::BadRow`.

Guild experience belongs to `onlinesettle`. A victory returns its point and contract counts in the reward's `dues`.

## Checks

The unit tests cover the rounding, the field of the answer, the assessment and the 48 hours. `bin/tax_trial`, started by
`trial/hall.py`, checks against real tables that `spend` debits, `assess` calculates, and neither changes the guild. The
proof covers the one condition of a kernel that this crate has to meet: `guildworks::gift` gets a tier of at most 3.
