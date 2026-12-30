# Turn projection

Read the bank and premium expiry in one statement. Only a premium account expiring strictly after
the projection time uses champion rules. Discord projects each bank at the time its preference row is
locked, never earlier than the start of the scan.
A future regeneration time adds no turns and takes none away. Negative balances or regeneration times
before 1970 fail the read, even for a full bank, leaving any Discord alert unchanged.
For a missing bank, `state` returns `None`, a positive `change`
returns `Change::Missing` and `checked_change` gives 404 NOT_FOUND. Reject malformed carry values.
The elapsed-time clauses on `known` preserve the fractional cycle and leave a full bank full.
The proved `regen` and `bank` rules compute the displayed balance, progress and time to cap.
A successful write updates exactly the locked bank. A refusal leaves it alone.
In a shared world a spend or refund stores the later of the bank's time and the transaction time.
The stored time can lead the transaction by at most one second, even after a clock correction.
Alone it stores the transaction time as before.

`checked_change` maps zero, a missing bank and insufficient funds to the standard turn refusals.
Callers that reject zero differently check it before the change. The caller still decides whether
earlier writes survive a refusal and whether the operation spends or credits turns.
