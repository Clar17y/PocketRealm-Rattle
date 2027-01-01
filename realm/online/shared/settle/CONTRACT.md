# What an action owes to a guild (`onlinesettle`)

An action collects its dues while it runs. Call `settle` after the pools, the turn bank, the activity log and the
player's own achievements. A direct join then reads the updated guild for the reply. No other service writes a guild
row for tax, experience or contracts.

```rust
let mut dues = Dues::default();
dues.tax = Some(spend.tax);                   // from onlinetax::spend or onlinetax::assess
dues.kill();                                  // each victory outside of a site: 1 point, kill_count 1, kill_family 1
dues.contracts.push(("gather_actions", 2));   // where the original calls trackProgress
settle(tx, player, &dues, &mut done.live)?;
// For two players, use this call instead.
// settle_all(tx, &[(attacker, &dues), (defender, &others)], &mut done.live)?;
```

## What the caller owes

- Settle once in an action. A second call may lock a guild with a lower ID and end in a deadlock.
- For the eight kinds in `book::title`, keep one entry in `contracts` per `trackProgress` call, in call order.
  A contract stops at the entry that finishes it. From 998 of 1,000, three separate kills
  stop at 1,000. One entry for three kills gives 1,001.
- An unknown kind in nonempty dues gives `Fault::BadRow`. Send all quest progress to `onlineprogress::track`.
- `xp` includes project awards and excludes contract rewards. Count 1 per monster killed outside a site, 2 per crafted
  item, 50 per direct join or accepted application and 10 per boss round.
- If the action chose the player as somebody of a certain guild, as in a boss round, name this guild in `guild`.
- Set `joined` for direct joins and accepted applications to check guild size for all members.
- A refusal earns no credit of its own. Still settle any boss round resolved before a signup fails.

For expeditions only, call `settle_expeditions(tx, &[(guild_id, amount)])` once at the end instead.
Room and completion awards add directly to the guild's XP. Repeated guild IDs sum, zero entries do
nothing and each guild is updated once in byte order. No levels, logs or achievements arise from
this increment. A missing guild or overflow fails the whole transaction. Bosses still use `settle_all`.

## Order

1. Skip dues with no positive amounts unless `joined` is set. If none remain, return without reading any rows.
   A player without a guild costs one query.
2. Find the remaining players' guilds. Without one, nothing is owed. Lock these guilds by rising ID (`COLLATE "C"`,
   `FOR NO KEY UPDATE`), and do not lock a player, a bank or a boss afterwards. Read them and their members again behind the
   lock, because another action can change them while this one waits.
3. Under the lock, read matching active contracts that start on or after this week's Monday and expire after `tx.now`.
   The lock and what is read behind it travel in one packet.
4. For each guild, calculate in memory all taxes, then the experience, then the contracts entry by entry. A finished
   contract pays its treasury turns, renown and experience before the next entry counts.
5. Write the guild if it changed. If its level has risen in a shared world, one more query finds the members whose bonuses
   (`guild:modifiers`) the other servers must read again, see `Tx::forget`. Update the member for each positive tax credit.
   Write changed contracts in order of their last change, then append the guild log entries.
6. Unlock with one statement what the new numbers earn for all members of all these guilds. The level and the
   contributed turns count after a rise, finished contracts after a finished contract, the size after a new member.
7. `onlineprogress::announce` writes all activity logs before queuing personal events and chat lines for each member.
   It follows the order of the returned rows. The insert sorts by guild ID, then member ID, then badge position.

## Rules

- The treasury takes a tax up to its limit of 200,000 turns plus 15,000 per level. The rest is lost, though the player
  has paid and the answer shows the whole tax. Only the credited part counts for the member. Rewards of contracts ignore
  the limit, as in the original.
- Experience counts once per guild and call, with the largest amount that one of its players owes. This is the round
  against a boss, where each guild gets its points once. Taxes and contracts count for every player in the given order.
- An XP award writes one guild log entry if the guild gains one or more levels. Otherwise it writes none.
- `Fault::Replan` starts the action over in three cases. The player of a positive tax is not in the guild whose rate was
  taken, or in none. The player is no longer in the guild that `guild` names. Or the guilds of all these players behind the
  lock are not exactly those that were locked, because an action may only write a guild that it has locked.
- Only who is a member behind the lock counts. A guild that the player has left, or that ended, gets nothing.
  See `removed` and `moved` in [the trial](../../trial/settle.py). If this player owed the points of a round against a boss,
  the next attempt finds another fighter of the guild for them. See `signup_kicked` in
  [the trial of the rounds](../../trial/rounds.py).
- This matters most in a [shared world](../../SHARED.md). PocketRealm's server takes only the guild when a member leaves
  or is removed. The Rattle server locks the member's row too, so there the removal waits for an action of this member.
  Both take no member when a guild ends.
- Missing required numbers, negative levels or XP and failed arithmetic checks give `Fault::BadRow`.
  SQL errors such as overflow in a member's totals give `Fault::Db`.

## Differences from the original

- The original writes contracts and rewards in transactions of their own and saves a count that it read earlier. Two
  members at the same moment can lose a count there. Here the guild lock protects the count.
  After a lost `COMMIT` reply, the worker checks the receipt. It retries only if the action did not commit.
  If the check times out, the server returns HTTP 500 with `RESULT_UNKNOWN`.
- The original adds the point for a victory and counts its contracts in parallel. Here all points of the action come
  first. The two servers can log a level rise and a finished contract in opposite orders. If both awards in the
  original read the same guild XP, the later write can erase either the victory point or the contract XP.
- The original checks members in parallel without waiting. The recordings establish no order across members.
  If a finished contract also raises the level, two checks can overlap. Their timing can decide which badge gets
  the player's chat line and whose line comes first.
- Whenever a guild project finishes, `parts/hall` settles its reward before logging
  completion, as the original does. That action has held its guild from the start.

## Checks

The unit tests cover the limit of the treasury, rises by several levels and above level 1,000, a contract that finishes
in the middle, and the badges behind each statistic. `trial/settle.py` runs a finished contract, a rising guild, a full
treasury, two members at the same moment, twelve members on eight connections, a lost COMMIT, players of two guilds in
opposite order, and over HTTP mining and a cleared site. The replay at `d5ff6c61` matched the rows and messages of
`contracts/finish-gathering`.
