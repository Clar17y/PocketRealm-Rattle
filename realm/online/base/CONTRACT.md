# Database boundary

One worker owns each connection. The extended protocol binds text or null. PostgreSQL infers parameter types.
A refusal describes a known failure. A lost reply ends the connection and may hide a successful commit.
Only an open transaction ending with the COMMIT tag counts as confirmed.
Both read-write and repeatable read-only starts must leave the connection in a transaction.

Each new connection sets the session time zone to UTC and extra_float_digits to 3.
A deadline spans statements. Socket timeouts track the time left for each query.
A call is refused early if its full timeout no longer fits. A shortened recovery connection is discarded.
This layer trusts the database, driver and system clock. It never logs credentials or database error text.
`last` is the beginning of the last statement, without its values.
