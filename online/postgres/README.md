# PostgreSQL schema fixture

The [loader](schema.py) reads the 107 original migration files in directory order
from [PocketRealm at the comparison revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/migrations).
It reuses the repository's [local Git object readers](../../evidence/sources.py).
An edited working copy cannot change the input. A missing commit, wrong file
count, empty migration or invalid UTF-8 stops the load.

The [lab](../reference/lab.py) applies the result in a new, isolated PostgreSQL 16
container. The [guard](bootstrap_guard.sql) requires the database name `pocketrealm_parity`.
It rejects ordinary, partitioned or foreign tables, views, materialized views, sequences
and enums in `public`. Each migration runs in its own transaction. On failure the lab
discards the container.

The [catalog check](validate.sql) verifies the full set of 87 expected table
names, two enum types and their ordered labels. It checks selected primary and
foreign keys, unique and ordinary indexes on their owning tables, including
validation and readiness flags.

This fixture exercises the SQL exactly at the pinned revision. It supplies no
production connection, creates no Prisma migration history and imports no
player data.
