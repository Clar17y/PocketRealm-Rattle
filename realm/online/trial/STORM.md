# Storm

Run in the disposable PostgreSQL lab with the matching online build. The trial reloads the recorded world and resets the
public tables. Use a fresh box for each seed. It only runs against `pocketrealm_parity`.

```
python3 storm.py ./online --players 40 --seconds 15 --seed 40
try storm.py ./online players=40 seconds=2 seed=51 mutations
try storm.py ./online players=200 seconds=2 seed=201
```

The service accepts the second spelling because it restricts the first character of each argument.
Defaults are 40 players, 15 seconds of mixed play and seed 1. Allow extra time for registration, the mandatory scenarios,
two restarts, and database checks. Zero seconds still runs one mixed wave per phase.
After 60 waves in a minute the trial pauses to leave address quota for the next audit. Each player has a separate random
stream derived from the seed and player number. The stream fixes choices, including the order of outdoor actions.
Scheduling, completed wave count, server draws, UUIDs and actual clock time can vary. For a timing failure repeat
the same seed and player count on the same build. The trial prints up to eight HTTP faults per method
with player index, wave and path. Status and duration checks also print status, code and elapsed time on failure.

## Workload

* Register over HTTP with a separate simulated address per player. Load equipment, ingredients, currency, pending loot and
  level 60 via fixture SQL. A pair per guild uses the original legacy spar convention of equal account and player IDs.
  Login again after the ID cascade. Found open guilds of up to eight, accept friendships and start War Room projects.
* Authenticate live WebSockets, including a second login for selected accounts. Read continuously, echo guild messages,
  check private achievement recipients against earned rows, and require logout revocation before signing back in.
  Ask every other player to travel to town. Require at least two occupied zones. In each zone, switch one
  device to that zone and send a probe. Check each recipient against the zone snapshot. Count public events.
  Delivery after a process dies is outside the contract.
* Race duplicate quest claims, loot claims, shop purchases and expedition signups. Drop the PostgreSQL reply to COMMIT
  during purchases with the existing proxy and require a recovery probe. A repeated boss signup updates the first signup
  for the same round. The 65th unique player can be refused. Advance boss and raid deadlines under competing page reads.
  Low boss and first-room monster HP get the real reward code into short runs. Drive two Mondays and a duplicate tick
  with the existing weekly trial binary. Trial mode disables periodic game jobs but keeps hourly receipt cleanup.
* Explore, mine, fight, travel, craft, equip, repair, sell, withdraw from the stash, exchange materials at Vex,
  ask for the town guard's reaction, play roulette, change settings, spar, scout and challenge.
  Fund the project from player and treasury balances. The gift attempt sends a normal letter with an extra gift field.
  The original charges 25 gold postage and ignores the gift.
* During mixed play abandon some mail connections after sending. Twice, hold one player row and start a mail wave.
  Once a database lock waiter exists, SIGKILL the process, release the lock, reap the requests and reconnect.
  Each subject identifies one logical attempt. A lost reply can mean zero or one delivery. Resending ordinary mail
  would be a new action. Each committed letter must have a matching debit in its transaction.

## Checks

Every observed HTTP 5xx fails, including `BUSY`. A cut skips the reply but still checks the send.
Only crash requests tolerate transport loss. Timeouts and attempts over 15 seconds always fail.
The trial prints successes and refusals by route, live counts and the longest HTTP attempt.
The SQL queries in `CHECKS` run at repeatable read between phases and after the final jobs. Each returns only violations.
The audit records transaction IDs for committed changes to public tables, `rattle.receipts` and `rattle.pending_loot`.
It skips fixture SQL, visit-only updates, system mail inserts and boss updates that leave rewards unchanged.
Timings include this audit work.

* Turn checks start at 60,000 per free player. Whole elapsed seconds between persisted regeneration timestamps earn
  turns up to the free cap. Charges come from accepted HTTP actions, fixed costs or the response's explicit spend and refund.
* Check nonnegative balances and loot session consumption. Check item ownership and slot uniqueness.
  Check skill and character thresholds.
  Check guild membership in SQL against the planned groups. Compare the counts with HTTP roster sizes.
  Check treasury balances against tax and withdrawals. Check project contributions and mutually exclusive activities.
* Reconcile boss XP and item increments by payout transaction, tier-one manual room payments by cleared rooms,
  weekly crown counts by job, quest currency by claims and the one limited purchase, and delivered mail by subject.
  Require one receipt per transaction in the audit. Match inserted receipt IDs to retained rows.
  Read-only visits do not need receipts. Saved refusals and private writes can leave receipts without public effects.
  Run below the one-hour receipt retention window.

## Deliberate SQL faults

Seed 51 with 40 players and two seconds of mixed play caught all ten faults. Use `--mutations` or the service spelling
`mutations`. Each case first requires a clean result from the ordinary query.
It changes the final SQL state in a separate transaction, requires at least one witness from the same query, then rolls
back. A constraint error or an already failing baseline cannot pass the test. The server binary stays unchanged.

| Check | Deliberate change |
| --- | --- |
| turns | Credit 100 extra turns to player zero |
| items | Mark equipped items as stashed too |
| guild | Demote all guild leaders |
| boss | Erase the reward detail after paying a defeated boss |
| expedition | Pay five extra tokens to rewarded players |
| letters | Delete a delivered gift letter while keeping postage |
| receipts | Remove a committed receipt |
| crowns | Delete a weekly winner while retaining the job count |
| quests | Grant ten extra tokens per player |
| levels | Erase a levelled character's experience |

## Recorded runs

The table uses two seconds of mixed play per run, plus all fixed scenarios. The server sources matched
`111b1aad`. Each run observed a lost COMMIT probe, killed and restarted the server twice, and checked five snapshots.
HTTP totals include abandoned requests. Each 40-player run abandoned 20 sends and each 200-player run abandoned 100.

| Players | Seeds | HTTP attempts | Longest HTTP attempt (s) | Failures |
| ---: | --- | ---: | ---: | --- |
| 40 | 51 through 60 | 21,320 | 5.491 | None |
| 200 | 201 | 8,848 | 8.504 | 54 exploration and 32 roulette bet requests returned 503 BUSY |
| 200 | 202 | 9,048 | 5.306 | None |

All 12 runs passed the SQL and live recipient checks. Seed 201 still failed the HTTP check.
On `111b1aad`, explorations shared the board key `events/spawn` and roulette bets shared `wheel/roulette`.
Neither request uses those keys now. Failures depend on scheduling. An earlier 200-player run with seed 200 saw three
503 responses on expedition detail reads when 25 guilds became due together.

Two additional checks used the same script. The default run (seed 1) passed with 7,700 requests.
Repeating seed 201 with 200 players passed with 9,048 requests. The seed alone does not reproduce queue timing.

### Follow-up on `e427410f`

The live opening limit now counts connections per address. Each WebSocket handshake uses the same
simulated address as that player's HTTP calls. With two seconds of mixed play, the following reruns
passed all five snapshots and the live checks, with no 5xx responses. Seed 51 also detected all ten SQL faults.

| Players | Seed | HTTP attempts | Longest HTTP attempt (s) |
| ---: | ---: | ---: | ---: |
| 40 | 51 | 2,340 | 2.230 |
| 200 | 201 | 9,248 | 5.576 |
| 200 | 202 | 9,048 | 5.914 |
