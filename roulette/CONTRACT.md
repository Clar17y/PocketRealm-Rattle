# PocketRealm’s in-game wheel, v1

Study the pinned [game helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/casino/roulette.ts), [shared number sets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/types/casino.types.ts) and [virtual gold service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts). Everything runs offline with recorded inputs, in-memory balances and stubbed services. No live players, money or games are involved.

## Representation and validation

One draw in [0,1) gives floor of the rounded binary64 product with 37. Test the transitions on both sides of every slot boundary. Zero is green. Among 1–10 and 19–28 odd numbers are red. Among the remaining numbers through 36 even numbers are red. Other nonzero numbers on the wheel are black. Use color codes 0 green, 1 red and 2 black.

The caller identifies the bet type, integer amounts and the JavaScript interpretation of strings. Missing, fractional or nonfinite amounts take the minimum error first. Negative integers map to zero, amounts above 1,000 can be represented by 1,001. For a valid integer the amount range is 1–1,000 inclusive. Return reason 1 for noninteger or below the minimum and reason 2 above the maximum before any value-specific reason. Success is zero.

| Code | Type | Value after caller conversion | Error | Gross multiplier |
|---:|---|---|---|---:|
| 0 | Straight | Number from 0 through 36 | 3 | 36 |
| 1 | Split | Two distinct adjacent numbers on the layout below | 4 malformed, 5 nonadjacent | 18 |
| 2 | Red | Ignored | — | 2 |
| 3 | Black | Ignored | — | 2 |
| 4 | Odd | Ignored | — | 2 |
| 5 | Even | Ignored | — | 2 |
| 6 | Dozen | 1, 2 or 3 for the exact labels 1-12, 13-24 and 25-36 | 6 | 3 |
| 7 | Column | 1, 2 or 3 for the exact labels col1, col2 and col3 | 7 | 3 |
| 8 | Corner | Four numbers forming a square on the layout | 8 malformed, 9 wrong shape | 9 |
| 9 | Unknown | Ignored | 10 | 0 sentinel |

The numerical form supplies four positions a,b,c,d in [0,37]. Unused positions are zero. The caller uses decimal parseInt for a straight, and splits comma lists using JavaScript Number on every token for splits and corners. A shape flag reports the required list size and absence of NaN. A parsed noninteger, infinity or number outside 0–36 becomes sentinel 37. Invalid exact labels become zero. List order must not change the decision. Preserve the observed distinction between converting a string and checking its numerical shape. No proof of arbitrary JavaScript string conversion is claimed.

A split on 1–36 is horizontal within a three-number row or vertical at distance three. Zero can pair with 1, 2 or 3. A corner has sorted numbers n, n+1, n+3 and n+4, with n from 1 through 32 and not divisible by three. Check every canonical position and all permutations of valid splits and corners.

## Settlement

For a valid wager and result in 0–36, test membership in the selected set. Zero belongs only to suitable straight and split bets. A dozen has twelve consecutive numbers. Columns start at 1, 2 or 3 and advance by three. Pay the listed gross multiplier times the original stake on a win, otherwise zero. Invalid input returns zero win and payout in this composition and does not debit gold. The original payout helper is tested on admitted types and amounts. All spin, admission and settlement results are checked against [the frozen predicates](specs/Lib.antt).

For a synthetic player account with 0–1,000,000,000 gold, compare the service's ordered gates for validation, elapsed time in nonnegative milliseconds, balance and the number of existing wagers. Elapsed time at or above 50,000 closes the window. Require enough gold before checking the limit of 12 wagers per round. Accepted wagers deduct exactly the stake. Return admission reason 11 for closed, 12 for insufficient and 13 for the limit. No player lookup failure or active-round creation is in the proof. Test the actual service on synthetic placements and group settlement. Database locking, persistence, concurrency, retry safety, and the generator itself remain outside the numerical proof.
