# A spending or refund attempt and its retry decision, v1

Model the observed [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts). Preserve its behavior, including the current gameplay ambiguities. This is an offline model of conditional writes. It cannot prove a database accepted a condition, or that the policy is desirable.

## A single recorded attempt

The first total function takes unsigned integers in this order.

| Argument | Inclusive bounds |
|---|---|
| tier | 0 free, 1 Champion |
| refund | 0 spend, 1 refund |
| amount | 0 through 95,042. Zero represents invalid input. |
| present | 0 missing row, 1 present |
| stored | 0 through 95,041 |
| carry | 0 through 99 hundredths |
| elapsed | 0 through 31,536,000,999 milliseconds |
| matched | 0 failed comparison, 1 write accepted |

The caller rejects negative, fractional and other invalid amounts before projecting them as zero. Capture the tier once at the start of the operation. The caller supplies a fresh snapshot on each attempt, including elapsed time relative to the same instant. A failed comparison does not commit the proposal.

Use the verified reads and the original pure spend function. Status is the first applicable code. Invalid amount 1 precedes missing row 2, which precedes insufficient spend 3. An otherwise valid conditional update that failed has code 4. A matched valid update has code 0. An insufficient spend never issues a conditional write. Every failed attempt has an empty receipt, with zero numeric fields and absent wait.

On success, return the displayed pre-write balance, the new whole balance, the stored hundredths, the reported amount and the earliest post-write wait. Spending reduces the display by exactly the cost. Refunding adds to the display and clamps at the active cap. Both report the requested amount, even when the actual increase from refunding is smaller. Compute stored progress independently of the capped read from the old carry and elapsed whole seconds at the active rate. A refund reaching the cap clears that progress. Spending from a freshly full bank can preserve it. A successful write resets the timestamp to the supplied instant. The instant itself is outside the numeric proof.

## Up to three recorded attempts

The second total function takes the three status codes, each 0 through 4. Only a conflict consumes a retry. Select the first non-conflict code or the third code if both earlier comparisons failed. Invalid input makes zero reads. Otherwise perform one read plus one for each retry. Each failed comparison and a final success count as one update attempt. The last conflict returns the service's terminal conflict error. Input codes are modeled separately from I/O. Real calls keep a fixed operation and amount so invalid input can only occur before the first read.

The [predicates](specs/Lib.antt) fix both arithmetic and retry selection. Compare the composition to the unchanged TypeScript read, spend and refund services with synthetic rows and scripted conditional-update counts. Check read and update counts, the exact comparison keys, all attempted writes including lost comparisons, and final returned or thrown results. Repeat across a Champion lapse, restoration, over-cap balances, saved fractional progress, new reads after conflicts, exact depletion, clamped refunds and failure on the third attempt. Do not change application behavior or claim concurrency, clock or database correctness.
