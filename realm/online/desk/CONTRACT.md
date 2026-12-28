# Scheduling and retries

The scheduler selects the first job disjoint from the busy keys and all older waiting keys.
The definitions in `specs/Lib.antt` and the clauses on `pick` cover both priority and exclusion.

The worker calls `after` with retry counts from zero to two.
After a lost commit, it checks the receipt. Only a confirmed missing receipt permits a retry.
Before commit, `Slow` means `Busy`. Driver timeouts count as `Lost` and can trigger retries.
Workers classify SQL states and discard connections.
