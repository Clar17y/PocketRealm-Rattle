# Guild tax, debits, bonuses and membership (`onlinetax`)

Database calls use the caller's transaction. Rates are percentages and bonuses are fractions. This service calculates
what an action owes. Only `onlinesettle` writes the tax to the guild and member rows.

## Tax

- `rate` reads the rate and the ID of the player's guild. Without a guild, or at zero percent, there is neither.
- `inflated_cost` is the gross debit for a net cost, rounded up. `effective_turns` is the net part of an offer, rounded
  down. Both come from the proved crate `guildworks`.
- `assess(rate, turns)` calculates the tax on a gross debit, rounded down. It asks nothing and writes nothing.
- `spend(tx, player, base)` inflates the cost, debits the bank and returns the assessed tax with both balances.
  At zero cost it reads the bank and premium status and owes nothing. A missing bank or too few turns cause a refusal
  without a change.
- `info` is the field `tax` of an answer, or null without a tax. It shows the whole tax, also if the treasury is full.

The caller puts the tax into `onlinesettle::Dues` and settles after the pools, the bank and the log. A tax that nobody
settles is lost, so every `spend` and every `assess` with a debit needs its `settle`.

```rust
pub fn rate(tx: &mut Tx<'_>, player: &str) -> Work<Rate>
pub fn assess(rate: Rate, turns: u32) -> Tax
pub fn spend(tx: &mut Tx<'_>, player: &str, base: u32) -> Work<Result<Spend, api::Refusal>>
```

## Order of the rows

`spend` changes only the turn bank. `add_log` inserts one guild log entry immediately. No other function writes.
The bank belongs to a player whom the worker has already locked. No function here locks a guild.

## Bonuses and roles

- `modifiers` gives nothing to a member who was inactive for 48 hours. Upgrades that run now count with 10 percent for
  each active member, up to 100 percent. Of the finished projects, the best perk for each effect is added. The highest
  open tier of the specialization comes on top.
- `modifiers_after` estimates bonuses from the tax and the space now in the treasury.
  Another payment can fill it before settlement. A member who returns is active from
  the moment at which the treasury takes something from him. A stack of crafted goods earns its experience with these.
- Both read the tables for every action. The original caches each player's bonuses for up to 90 seconds.
  Players who leave or get kicked can keep cached bonuses until expiry. Before deleting a guild, the original tries
  to clear them for everyone.
  After 48 hours away, a member can keep cached zero bonuses even after a tax credit restores activity.
  When an administrator adds expedition fighters, active members' upgrade bonuses can rise up to the
  cap. The original shows the change on a fresh read or once cached results expire or are cleared.
- `require_role` returns the member and the guild, or the refusal of the original for a player without a guild or with a
  lower role.

`rate` and `inflated_cost` accept 0 to 99 percent. `effective_turns` also accepts 100 and returns zero.
Values outside those ranges, missing required numbers and inflated costs above `u32::MAX` give `Fault::BadRow`.

Guild experience belongs to [`onlinesettle`](../settle/CONTRACT.md).

## Checks

The unit tests cover the rounding, the field of the answer, the assessment and the 48 hours. `bin/tax_trial`, started by
`trial/hall.py`, checks against real tables that `spend` debits, `assess` calculates, and neither changes the guild. The
proof covers the one condition of a kernel that this crate has to meet: `guildworks::gift` gets a tier of at most 3.
