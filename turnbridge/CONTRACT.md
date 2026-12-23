# Execute PocketRealm's turn calculator behind its original imports

Keep the [calculator interface](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.ts) synchronous. In an isolated fixture, replace its six operations with a compiled Rattle executable. Do not change the [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts), entitlement check or either original test file. Store only synthetic state in memory. Never call the production application or import a database client.

## Domain

Use real Date arguments and integer elapsed milliseconds within ±31,536,000,999. A sign bit of one denotes a backward interval. A signed whole value is a pair of nonnegative magnitudes with at least one zero. The signed value is positive part minus negative part. Balances have magnitude through 4,294,967,295. Bank caps are positive unsigned 32-bit integers. Carry is 0 through 99. Use rate code 0 for 1 turn per second and 1 for 1.1. The rate and cap are independent. Signed elapsed values count ticks by flooring the signed interval divided by 1,000. A backward millisecond therefore costs one tick. For these bounds all scaled integer calculations are exact in binary64.

Compute the uncapped credit as carry plus signed ticks times 100 or 110. Divide by 100 with floor, keeping a nonnegative remainder below 100. Return the whole part for accrued turns and the remainder for progress. Current balance uses the same whole part plus the stored amount and clamps to the supplied cap. An already-full stored balance returns the cap even when the clock goes backwards. The caller asks for uncapped progress separately.

A balance at or above cap has no wait. Otherwise return the first whole tick at or after which the missing credit is filled, expressed in milliseconds. For spending, a nonpositive integer cost raises the original error. A positive integer cost through 4,294,967,295 returns null if insufficient, otherwise the exact remaining balance. For amount validation use finite binary64 inputs and the original inclusive integer test. Unsupported arguments and transport failures must be explicit. No fallback to the original calculator.

## Wire format

Use one request per LF-terminated line of unsigned canonical decimal words separated by single tabs. No leading zero on a multi-digit word. The request has nine words, first a positive u32 sequence, second an operation number, then exactly seven operands. Every unused trailing operand is zero. The response has four words, sequence, status, positive magnitude and negative magnitude, with the same delimiters and LF. Zero as a status means a number. One means null, two means a nonpositive spend error. Both magnitudes must be zero on a nonzero status. For a boolean, one means true and zero false.

| Operation | Function | Operands before padding |
|---|---|---|
| 1 | calculateAccruedTurns | backward, elapsed magnitude, rate code, carry |
| 2 | calculateTurnProgress | backward, elapsed magnitude, rate code, carry |
| 3 | calculateCurrentTurns | stored positive, stored negative, backward, elapsed magnitude, rate code, cap, carry |
| 4 | calculateTimeToCapMs | current positive, current negative, rate code, cap, carry |
| 5 | spendTurns | balance positive, balance negative, cost (zero encodes any nonpositive integer) |
| 6 | isValidTurnAmount | binary64 bit patterns of amount, low, high as unsigned 64-bit words |

The executable reads one or more requests from standard input and flushes each response before waiting for more. IDs are caller-supplied and must be echoed. The TypeScript adapter must preserve the original argument order, defaults, errors, dates, number and null results, and expose evidence of native calls. Treat an unexpected sequence, status, length, digit, range, timeout or exit as failure. Verify the numerical functions against the [formal rules](specs/Lib.antt). The decoder, process lifecycle, compatibility with the original JavaScript, service control flow and persistence remain separate integration tests.
