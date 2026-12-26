# PostgreSQL schema fixture

The [loader](schema.py) reads the 107 original migration files in directory order
from [PocketRealm at the comparison revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/migrations).
It reuses the repository's [local Git object readers](../../evidence/sources.py).
An edited working copy cannot change the input. A missing commit, wrong file
count, empty migration or invalid UTF-8 stops the load.

The [lab](../lab.py) applies the result through `psql -X -qAt -v ON_ERROR_STOP=1`
in a new, isolated PostgreSQL 16 container. The [guard](bootstrap_guard.sql)
requires the database name `pocketrealm_parity` and rejects existing public
relations or enums. Each migration runs in a separate transaction. The lab
discards the entire container after any failure.

The [catalog check](validate.sql) verifies the full set of 87 expected table
names, two enum types and their ordered labels. It checks selected primary and
foreign keys, unique and ordinary indexes on their owning tables, including
validation and readiness flags. The test deliberately changes one index and
adds an enum in separate transactions and checks that both are rejected.

This fixture exercises the SQL exactly at the pinned revision. It supplies no
production connection, creates no Prisma migration history and imports no
player data. Only [two synthetic players](../fixtures.sql) are added for the
[turn service](../turns/CONTRACT.md). The [conditional update](turn_bank.sql)
binds the player ID, previous balance, fractional progress and timestamp before
it replaces any values.
