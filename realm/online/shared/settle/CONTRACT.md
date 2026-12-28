# What an action owes to a guild (`onlinesettle`)

An action collects its dues while it runs. `settle` writes them as the last call of `run`, after the pools, the turn
bank, the activity log and the player's own achievements. No other service writes a guild row for tax, experience or
contracts.

```rust
let mut dues = Dues::default();
dues.tax = Some(spend.tax);                   // from onlinetax::spend or onlinetax::assess
dues.kill();                                  // each victory outside of a site: 1 point, kill_count 1, kill_family 1
dues.contracts.push(("gather_actions", 2));   // where the original calls trackProgress
settle(tx, player, &dues, &mut done.live)?;
settle_all(tx, &[(attacker, &dues), (defender, &others)], &mut done.live)?;
```

## What the caller owes

- Settle once in an action. A second call may lock a guild with a lower ID and end in a deadlock.
- Keep one entry in `contracts` for every call of `trackProgress`, in its order. Never add entries up. A contract stops
  at the entry that finishes it, so three victories on 998 of 1,000 end at 1,000 and not at 1,001.
- Only the eight kinds in `book::title` are contracts. Another kind is a mistake and fails the action. Quests take all
  kinds through `onlineprogress::track`, which knows nothing about guilds.
- `xp` is the experience apart from contract rewards: 1 for a victory, 2 for each crafted item, 50 for a new member,
  10 for a round against a boss.
- `joined` is set by the action that adds the member. The size of the guild is checked for everybody.
- A refusal owes nothing. Don't call `settle` for it.

For expeditions only, call `settle_expeditions(tx, &[(guild_id, amount)])` once at the end instead.
Room and completion awards add directly to the guild's XP. Repeated guild IDs sum, zero entries do
nothing and each guild is updated once in byte order. No levels, logs or achievements arise from
this increment. A missing guild or overflow fails the whole transaction. Bosses still use `settle_all`.

## Order

1. Dues without an amount return at once. No row is read, and a player without a guild costs one query.
2. Lock the guilds of all players by rising ID (`COLLATE "C"`, `FOR NO KEY UPDATE`). Guilds are the last rows in the lock
   order, so the action must not lock a player, a bank or a boss afterwards.
3. Read the contracts of these kinds under that lock: active, of this week, not expired. Nobody else can count meanwhile.
4. For each guild, calculate in memory all taxes, then the experience, then the contracts entry by entry. A finished
   contract pays its treasury turns, renown and experience before the next entry counts.
5. Write each row once: the guild, the members whose tax was credited, the contracts in the order of their last change,
   the guild log. An unchanged row is not written.
6. Unlock with one statement what the new numbers earn for all members of all these guilds. The level and the
   contributed turns count after a rise, finished contracts after a finished contract, the size after a new member.
7. Announce the new achievements with `onlineprogress::announce`: first all activity logs, then for each member the
   personal events and lines in the chat. Members follow by rising ID.

## Rules

- The treasury takes a tax up to its limit of 200,000 turns plus 15,000 per level. The rest is lost, though the player
  has paid and the answer shows the whole tax. Only the credited part counts for the member. Rewards of contracts ignore
  the limit, as in the original.
- Experience counts once per guild and call, with the largest amount that one of its players owes. This is the round
  against a boss, where each guild gets its points once. Taxes and contracts count for every player in the given order.
- One award of experience writes one line in the guild log, however many levels it passes.
- `Fault::Replan` starts the action over if the player has left the taxed guild since the rate was read. No tax is lost
  without a word, and no other guild gets it.
- A member can be removed while an action of theirs waits for the guild. A taxed action then starts over and owes
  nothing. The points of an untaxed action still count, as if it had come first, but the removed member gets no badge
  for them. The case `removed` of [the trial](../../trial/settle.py) shows both, for a member who was removed and for a
  guild that ended.
- `Fault::BadRow` fails the action for a missing or negative number, a sum outside of its column, or an unknown kind.

## Differences from the original

- The original writes contracts and rewards in transactions of their own and saves a count that it read earlier. Two
  members at the same moment can lose a count there. Here none is lost, and a lost COMMIT repeats or keeps the whole
  action.
- The original adds the point for a victory and counts its contracts in parallel. Here all points of the action come
  first. The guild's two lines about a rise and a finished contract can stand in the other order. All numbers are equal,
  unless the original loses a point: it reads the experience of the guild and saves the sum later, so the reward of a
  contract that finishes at the same moment can overwrite the point of the victory.
- The original checks the members in parallel and doesn't wait for it. Its recordings show them by rising ID.
  If a finished contract also raises the level, two such checks run at once. Then chance decides there which badge gets the
  one line of the minute and whose line comes first.
- One project of a guild (`parts/hall`) settles before its last log line, because the original logs the finished project
  after its reward. That action has held its guild from the start.

## Checks

The unit tests cover the limit of the treasury, rises by several levels and above level 1,000, a contract that finishes
in the middle, and the badges behind each statistic. `trial/settle.py` runs a finished contract, a rising guild, a full
treasury, two members at the same moment, twelve members on eight connections, a lost COMMIT, players of two guilds in
opposite order, and over HTTP mining and a cleared site. The recording `contracts/finish-gathering` matches in rows and
messages.
