# What survives a turn-bank write?

A full Champion bank holds 95,040 turns. Once the active tier is free, the same stored row displays 64,800. A read leaves the original row intact. An unaffordable spend also leaves it intact. A successful write persists the lower balance.

| Synthetic operation at a fixed instant | Displayed or reported | Stored whole turns |
|---|---|---:|
| Initial Champion read | 95,040 | 95,040 |
| Free read after lapse | 64,800 | 95,040 |
| Free spend of 64,801 | Insufficient turns | 95,040 |
| Restore Champion before any successful write | 95,040 | 95,040 |
| Lapse again and spend one | 64,799 remaining | 64,799 |
| Immediate restoration after that spend | 64,799 | 64,799 |
| Independent lapse from 95,040 followed by refund of one | One reported refund, 64,800 remaining | 64,800 |

The refund reports the amount requested. It adds nothing to an already full display and reduces the old stored quantity by 30,240. This is an observation from the [pinned service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts), using an in-memory row and scripted entitlement. Protecting a grant or a balance after entitlement lapse remains a product decision.

## Checked composition

The [contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were fixed at `1f19d6f`. A separate implementation agent worked with those rules and the existing verified modules, without the new reference outputs. The first candidate, `ea061d2`, and the simplified [kernel](src/lib.rt) both passed native verification, six [test groups](src/tests.rt) and the three replay comparisons. The simplified kernel uses 184 lines instead of 340. There are two total entry points.

- **project** uses the [verified tier reads](../regen/src/lib.rt) and [spend](../src/lib.rt). It proves the priority of invalid input, missing row, insufficient funds and failed conditional update, followed by the exact successful receipt. This includes the post-write fraction and earliest whole-tick wait. A failure has no receipt.
- **decide** takes three recorded status codes. It proves the first non-conflict choice or the terminal third result, and the read and update counts. Updates cannot exceed reads and reads cannot exceed three.

The functional proof covers these two pure functions under the [pinned trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). The [driver](replay/src/main.rt) selects snapshots, calls the functions and formats the result. Its wiring is checked by replay. Numeric status codes model the effects of recorded comparisons. There is no proof of a live database's concurrency, transaction isolation, entitlement lookup, clock source or retry scheduling.

## Service replay

The [fixture](game.mjs) executes the unmodified TypeScript spend and refund paths from the pinned Git blobs. Each operation has a fixed tier and instant and up to three fresh snapshots. It checks the update filter against the player ID, prior balance, fraction and timestamp. It checks writes reset the timestamp, the entitlement lookup happens once on valid input and every failed path leaves the fixture without an accepted write. Negative and fractional amounts are tested separately before mapping invalid inputs to zero for the numeric interface.

The [generator](reference.mjs) independently recomputes the result and every proposed payload. In 313,584 calls there were 313,560 distinct complete input tapes. The counts are deliberately selected, never incidence estimates.

| Outcome | Calls |
|---|---:|
| Success | 229,680 |
| Invalid amount | 864 |
| Missing row | 5,575 |
| Insufficient turns | 75,195 |
| Three failed comparisons | 2,270 |

After at least one conflict, 7,902 operations succeeded, 787 became unaffordable and 1,876 encountered a missing row. All **250,199** attempted updates were checked, including **20,519** lost comparisons. The proposal replay accepts each eligible snapshot in isolation to expose the exact balance and carry that the original service tried to write. The separate result replay retains the actual success or failure. All 125 triples of numeric status codes were also checked. Some triples cannot occur on a fixed real request.

The O3 executables used whole-program optimization with fallback disabled. The linked executable matched its verified verdict. All three output files matched byte for byte, including the separate [summary of tier changes](results/summary.json).

### Two different meanings of progress

A Champion with 95,039 turns and zero progress waits nine seconds. The display reaches 95,040 and effective read progress is zero. Spending two saves 90 hundredths from the uncapped calculation. The remaining wait is one second, versus two if the write cleared that progress. A refund that fills the bank clears the fraction. Of the synthetic calls, 49,940 successful spends from a full display saved nonzero progress. In 125,695 successful refunds the reported amount exceeded the displayed increase, and 42,784 refunds ended below the original stored whole balance. The groups overlap.

## Fault controls

All eight [isolated edits](controls.py) failed their targeted proof obligations. Five emitted a solver diagnostic saying the hypotheses held and the goal failed. That may expose only some of the input values. Each also has a separate concrete difference in an actual reference row. No invalid binary was run.

| Fault | Solver diagnostic | Reference example |
|---|---|---|
| Treat invalid amount as missing row | Yes | 80,401, code 1 becomes 2 |
| Retry instead of rejecting insufficient funds | Yes | 80,702, code 3 becomes 4 |
| Accept a failed comparison | Yes | 80,703, code 4 becomes 0 |
| Clear carry when the initial display is full | No | 111, progress 1 becomes 0 |
| Report zero when a refund does not raise the balance | Yes | 81,747, reported 1 becomes 0 |
| Stop after two conflicts | No | 80,701, three reads become two |
| Count a write on a missing row | No | 80,617, zero updates become one |
| Discard the free tier's initial carry | Yes | 86, progress 1 becomes 0 |

## Reproduce

Use the [pinned compiler and game setup](../README.md#reproduce-from-source). No live service or database is needed. The benchmark also uses Rust.

```bash
bash scripts/verify-bank.sh
bash scripts/benchmark-bank.sh
python3 bank/results/check.py ordered/bank --verify-sources
```

Run `python3 bank/results/check.py` for the saved [timing report](results/REPORT.md). The optional `--verify-sources` check applies at the measured revision.
