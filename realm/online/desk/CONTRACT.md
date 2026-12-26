# Scheduling and retries

The scheduler selects the first job disjoint from the busy keys and all older waiting keys.
The definitions in `specs/Lib.antt` and the clauses on `pick` cover both priority and exclusion.

`after` counts completed retries starting at zero. A fourth attempt cannot follow a third.
A lost commit asks about the receipt. Only a confirmed missing receipt permits another attempt at that point.
A timeout before commit returns busy. SQL state classification and connection disposal belong to the worker.
